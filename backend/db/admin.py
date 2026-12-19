"""Admin control-plane: users and permission grants (default-deny)."""

from __future__ import annotations

import re
from uuid import UUID

from psycopg.rows import dict_row

from db.connection import get_db, identity_issuer
from db.users import _role_for_email, admin_emails, is_admin_email

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_NAME_LENGTH = 200


class AdminError(Exception):
    """Rejected admin request. Message is safe to show."""

    status = 400


class UserNotFound(AdminError):
    status = 404


class UserExists(AdminError):
    status = 409


def _clean_email(email: str) -> str:
    email = (email or "").strip().lower()
    if not _EMAIL.match(email) or len(email) > 255:
        raise AdminError("Enter a valid email address.")
    return email


def _name_from_email(email: str) -> str:
    local = email.split("@", 1)[0]
    words = re.sub(r"[._-]+", " ", local).split()
    return " ".join(w.capitalize() for w in words) or email


def _clean_name(name, email=None) -> str:
    name = (name or "").strip()
    if not name:
        if email is None:
            raise AdminError("Name can't be empty.")
        name = _name_from_email(email)
    if len(name) > MAX_NAME_LENGTH:
        raise AdminError(f"Name must be {MAX_NAME_LENGTH} characters or fewer.")
    return name


def _as_uuid(value, label: str = "id"):
    try:
        return value if isinstance(value, UUID) else UUID(str(value))
    except (TypeError, ValueError) as exc:
        raise AdminError(f"Invalid {label}.") from exc


def list_modules() -> list[dict]:
    with get_db().connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                select id, name, type, description, is_active
                from modules
                order by id
                """
            )
            return [dict(r) for r in cur.fetchall()]


def list_models() -> list[dict]:
    with get_db().connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                select id, name, model_type, publisher, endpoint_name,
                       release_date, is_active
                from models
                order by
                    case when release_date is null then 1 else 0 end,
                    release_date desc nulls last,
                    id
                """
            )
            rows = []
            for r in cur.fetchall():
                row = dict(r)
                if row.get("release_date") is not None:
                    row["release_date"] = str(row["release_date"])
                rows.append(row)
            return rows


def list_connectors() -> list[dict]:
    with get_db().connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                select id, name, type, is_active
                from connectors
                order by id
                """
            )
            return [dict(r) for r in cur.fetchall()]


def _module_model_allowlist(cur) -> dict[str, set[str]]:
    cur.execute("select module_id, model_id from module_models")
    out: dict[str, set[str]] = {}
    for row in cur.fetchall():
        out.setdefault(row["module_id"], set()).add(row["model_id"])
    return out


def _fetch_access_bundle(cur, user_id=None) -> tuple[list[dict], dict, dict]:
    """Users plus module grants and user-module-model grants."""
    params = {"id": user_id}
    user_filter = "where u.id = %(id)s" if user_id is not None else ""
    cur.execute(
        f"""
        select u.id, u.email, u.name, u.role, u.is_active,
               u.identity_issuer, u.identity_subject,
               u.created_at, u.updated_at
        from users u
        {user_filter}
        order by lower(u.name), lower(u.email)
        """,
        params,
    )
    users = [dict(r) for r in cur.fetchall()]
    for u in users:
        u["id"] = str(u["id"])
        u["is_admin"] = is_admin_email(u["email"]) or u.get("role") == "admin"
        if u.get("created_at") is not None:
            u["created_at"] = u["created_at"].isoformat()
        if u.get("updated_at") is not None:
            u["updated_at"] = u["updated_at"].isoformat()

    grant_filter = "where um.user_id = %(id)s" if user_id is not None else ""
    cur.execute(
        f"""
        select um.user_id::text as user_id, um.module_id
        from user_modules um
        {grant_filter}
        """,
        params,
    )
    modules_by_user: dict[str, list[str]] = {}
    for row in cur.fetchall():
        modules_by_user.setdefault(row["user_id"], []).append(row["module_id"])

    model_filter = "where umm.user_id = %(id)s" if user_id is not None else ""
    cur.execute(
        f"""
        select umm.user_id::text as user_id, umm.module_id, umm.model_id
        from user_module_models umm
        {model_filter}
        """,
        params,
    )
    models_by_user: dict[str, dict[str, list[str]]] = {}
    for row in cur.fetchall():
        models_by_user.setdefault(row["user_id"], {}).setdefault(
            row["module_id"], []
        ).append(row["model_id"])

    for user in users:
        uid = user["id"]
        user["modules"] = sorted(modules_by_user.get(uid, []))
        user["module_models"] = {
            mid: sorted(mids)
            for mid, mids in sorted(models_by_user.get(uid, {}).items())
        }
    return users, modules_by_user, models_by_user


def access_snapshot() -> dict:
    """Full admin payload: users, modules, models, connectors, module model allowlist."""
    with get_db().connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            users, _, _ = _fetch_access_bundle(cur)
            allowlist = {
                mid: sorted(models)
                for mid, models in sorted(_module_model_allowlist(cur).items())
            }
    return {
        "users": users,
        "modules": list_modules(),
        "models": list_models(),
        "connectors": list_connectors(),
        "module_models": allowlist,
        "admin_emails": sorted(admin_emails()),
    }


def get_user_access(user_id) -> dict:
    user_id = _as_uuid(user_id, "user id")
    with get_db().connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            users, _, _ = _fetch_access_bundle(cur, user_id)
    if not users:
        raise UserNotFound("That user no longer exists.")
    return users[0]


def create_user(email, name=None, *, modules=None, module_models=None, granted_by=None):
    email = _clean_email(email)
    name = _clean_name(name, email)
    issuer = identity_issuer()
    role = _role_for_email(email)
    granted_by = _as_uuid(granted_by, "granted_by") if granted_by else None

    with get_db().connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                insert into users (
                    email, name, identity_issuer, identity_subject, role, is_active
                )
                values (%(email)s, %(name)s, %(issuer)s, %(subject)s, %(role)s, true)
                on conflict (identity_issuer, identity_subject) do nothing
                returning id
                """,
                {
                    "email": email,
                    "name": name,
                    "issuer": issuer,
                    "subject": email,
                    "role": role,
                },
            )
            row = cur.fetchone()
            if row is None:
                raise UserExists(f"{email} is already a user.")
            user_id = row["id"]
            if modules is not None or module_models is not None:
                _replace_user_access(
                    cur,
                    user_id,
                    modules=modules if modules is not None else [],
                    module_models=module_models if module_models is not None else {},
                    granted_by=granted_by,
                )
            users, _, _ = _fetch_access_bundle(cur, user_id)
            return users[0]


def update_user(
    user_id,
    *,
    name=None,
    is_active=None,
    modules=None,
    module_models=None,
    granted_by=None,
):
    user_id = _as_uuid(user_id, "user id")
    granted_by = _as_uuid(granted_by, "granted_by") if granted_by else None
    with get_db().connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                "select id, email from users where id = %(id)s for update",
                {"id": user_id},
            )
            existing = cur.fetchone()
            if existing is None:
                raise UserNotFound("That user no longer exists.")
            if name is not None:
                cur.execute(
                    """
                    update users set name = %(name)s, updated_at = now()
                    where id = %(id)s
                    """,
                    {"name": _clean_name(name), "id": user_id},
                )
            if is_active is not None:
                if not isinstance(is_active, bool):
                    raise AdminError("is_active must be true or false.")
                cur.execute(
                    """
                    update users set is_active = %(active)s, updated_at = now()
                    where id = %(id)s
                    """,
                    {"active": is_active, "id": user_id},
                )
            # Keep role aligned with config admin_emails.
            cur.execute(
                """
                update users set role = %(role)s, updated_at = now()
                where id = %(id)s
                """,
                {"role": _role_for_email(existing["email"]), "id": user_id},
            )
            if modules is not None or module_models is not None:
                if modules is None:
                    cur.execute(
                        "select module_id from user_modules where user_id = %(id)s",
                        {"id": user_id},
                    )
                    modules = [r["module_id"] for r in cur.fetchall()]
                if module_models is None:
                    cur.execute(
                        """
                        select module_id, model_id from user_module_models
                        where user_id = %(id)s
                        """,
                        {"id": user_id},
                    )
                    module_models = {}
                    for r in cur.fetchall():
                        module_models.setdefault(r["module_id"], []).append(r["model_id"])
                _replace_user_access(
                    cur,
                    user_id,
                    modules=modules,
                    module_models=module_models,
                    granted_by=granted_by,
                )
            users, _, _ = _fetch_access_bundle(cur, user_id)
            return users[0]


def delete_user(user_id, acting_user_id):
    user_id = _as_uuid(user_id, "user id")
    acting_user_id = _as_uuid(acting_user_id, "acting user id")
    if user_id == acting_user_id:
        raise AdminError("You can't remove your own account.")
    with get_db().connection() as conn:
        with conn.cursor() as cur:
            cur.execute("delete from users where id = %(id)s", {"id": user_id})
            if cur.rowcount == 0:
                raise UserNotFound("That user no longer exists.")


def set_module_models(module_id: str, model_ids: list[str], *, granted_by=None) -> list[str]:
    """Replace the module-level model allowlist. Cascades remove invalid user grants."""
    module_id = (module_id or "").strip()
    if not module_id:
        raise AdminError("module_id is required.")
    if not isinstance(model_ids, list):
        raise AdminError("model_ids must be a list.")
    granted_by = _as_uuid(granted_by, "granted_by") if granted_by else None
    cleaned = []
    seen = set()
    for mid in model_ids:
        mid = str(mid or "").strip()
        if not mid or mid in seen:
            continue
        seen.add(mid)
        cleaned.append(mid)

    with get_db().connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("select id from modules where id = %(id)s", {"id": module_id})
            if cur.fetchone() is None:
                raise AdminError(f"Unknown module '{module_id}'.")
            if cleaned:
                cur.execute(
                    "select id from models where id = any(%(ids)s::text[])",
                    {"ids": cleaned},
                )
                known = {r["id"] for r in cur.fetchall()}
                unknown = [m for m in cleaned if m not in known]
                if unknown:
                    raise AdminError(f"Unknown model '{unknown[0]}'.")
            cur.execute(
                """
                delete from module_models
                where module_id = %(module_id)s
                  and not (model_id = any(%(keep)s::text[]))
                """,
                {"module_id": module_id, "keep": cleaned},
            )
            for model_id in cleaned:
                cur.execute(
                    """
                    insert into module_models (module_id, model_id, granted_by)
                    values (%(module_id)s, %(model_id)s, %(granted_by)s)
                    on conflict (module_id, model_id) do nothing
                    """,
                    {
                        "module_id": module_id,
                        "model_id": model_id,
                        "granted_by": granted_by,
                    },
                )
            cur.execute(
                """
                select model_id from module_models
                where module_id = %(module_id)s
                order by model_id
                """,
                {"module_id": module_id},
            )
            return [r["model_id"] for r in cur.fetchall()]


def _replace_user_access(cur, user_id, *, modules, module_models, granted_by):
    if not isinstance(modules, list):
        raise AdminError("modules must be a list of module ids.")
    if not isinstance(module_models, dict):
        raise AdminError("module_models must be an object of module_id → model id list.")

    module_ids = []
    seen_mod = set()
    for mid in modules:
        mid = str(mid or "").strip()
        if not mid or mid in seen_mod:
            continue
        seen_mod.add(mid)
        module_ids.append(mid)

    if module_ids:
        cur.execute(
            "select id from modules where id = any(%(ids)s::text[])",
            {"ids": module_ids},
        )
        known = {r["id"] for r in cur.fetchall()}
        unknown = [m for m in module_ids if m not in known]
        if unknown:
            raise AdminError(f"Unknown module '{unknown[0]}'.")

    allowlist = _module_model_allowlist(cur)
    cleaned_models: dict[str, list[str]] = {}
    for mid, model_list in module_models.items():
        mid = str(mid or "").strip()
        if not mid:
            continue
        if mid not in seen_mod:
            # Models for modules the user does not have are dropped (default-deny).
            continue
        if not isinstance(model_list, list):
            raise AdminError(f"module_models['{mid}'] must be a list.")
        allowed = allowlist.get(mid, set())
        keep = []
        seen_m = set()
        for model_id in model_list:
            model_id = str(model_id or "").strip()
            if not model_id or model_id in seen_m:
                continue
            if model_id not in allowed:
                raise AdminError(
                    f"Model '{model_id}' is not allowed for module '{mid}'."
                )
            seen_m.add(model_id)
            keep.append(model_id)
        cleaned_models[mid] = keep

    # Drop module grants first (cascades user_module_models via FK).
    cur.execute(
        """
        delete from user_modules
        where user_id = %(user_id)s
          and not (module_id = any(%(keep)s::text[]))
        """,
        {"user_id": user_id, "keep": module_ids},
    )
    for mid in module_ids:
        cur.execute(
            """
            insert into user_modules (user_id, module_id, granted_by)
            values (%(user_id)s, %(module_id)s, %(granted_by)s)
            on conflict (user_id, module_id) do nothing
            """,
            {"user_id": user_id, "module_id": mid, "granted_by": granted_by},
        )

    cur.execute(
        "delete from user_module_models where user_id = %(user_id)s",
        {"user_id": user_id},
    )
    for mid, model_ids in cleaned_models.items():
        for model_id in model_ids:
            cur.execute(
                """
                insert into user_module_models (
                    user_id, module_id, model_id, granted_by
                )
                values (%(user_id)s, %(module_id)s, %(model_id)s, %(granted_by)s)
                on conflict (user_id, module_id, model_id) do nothing
                """,
                {
                    "user_id": user_id,
                    "module_id": mid,
                    "model_id": model_id,
                    "granted_by": granted_by,
                },
            )
