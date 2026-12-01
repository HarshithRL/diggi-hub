"""Admin queries: list, add, change and remove users and their module access.

Grants are passed as {module_slug: permission}. A slug left out (or mapped to None / "")
means no access. Each call runs in one transaction.
"""

import re

from psycopg.rows import dict_row

from db.store import get_db

PERMISSIONS = ("view", "edit", "admin")
MAX_NAME_LENGTH = 200
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Hub-wide settings admins may change. Values are validated per key.
KNOWN_SETTINGS = {}


class AdminError(Exception):
    """A rejected admin request. The message is safe to show."""

    status = 400


class UserNotFound(AdminError):
    status = 404


class UserExists(AdminError):
    status = 409


def _clean_email(email):
    email = (email or "").strip().lower()
    if not _EMAIL.match(email) or len(email) > 320:
        raise AdminError("Enter a valid email address.")
    return email


def _name_from_email(email):
    local = email.split("@", 1)[0]
    words = re.sub(r"[._-]+", " ", local).split()
    return " ".join(w.capitalize() for w in words) or email


def _clean_name(name, email=None):
    name = (name or "").strip()
    if not name:
        if email is None:
            raise AdminError("Name can't be empty.")
        name = _name_from_email(email)
    if len(name) > MAX_NAME_LENGTH:
        raise AdminError(f"Name must be {MAX_NAME_LENGTH} characters or fewer.")
    return name


def _clean_hub_access(value):
    if not isinstance(value, bool):
        raise AdminError("hub_access must be true or false.")
    return value


def _grant_ids(cur, grants):
    """{slug: permission} -> {module_id: permission}, dropping empty permissions."""
    if not isinstance(grants, dict):
        raise AdminError("modules must be an object of module slug to permission.")
    cur.execute("select id, slug from modules")
    ids = {row["slug"]: row["id"] for row in cur.fetchall()}
    out = {}
    for slug, permission in grants.items():
        if slug not in ids:
            raise AdminError(f"Unknown module '{slug}'.")
        if permission in (None, ""):
            continue
        if permission not in PERMISSIONS:
            raise AdminError(f"Permission must be one of: {', '.join(PERMISSIONS)}.")
        out[ids[slug]] = permission
    return out


def _replace_grants(cur, user_id, grant_ids):
    keep = list(grant_ids)
    # The default module must stay one the user has, so clear it before removing that grant.
    cur.execute(
        """
        update users set default_module_id = null
        where id = %(id)s and default_module_id is not null
          and not (default_module_id = any(%(keep)s::int[]))
        """,
        {"id": user_id, "keep": keep},
    )
    cur.execute(
        "delete from user_modules where user_id = %(id)s and not (module_id = any(%(keep)s::int[]))",
        {"id": user_id, "keep": keep},
    )
    for module_id, permission in grant_ids.items():
        cur.execute(
            """
            insert into user_modules (user_id, module_id, permission)
            values (%(user_id)s, %(module_id)s, %(permission)s)
            on conflict (user_id, module_id) do update set permission = excluded.permission
            """,
            {"user_id": user_id, "module_id": module_id, "permission": permission},
        )


_USER_COLUMNS = """
    u.id, u.email, u.name, u.hub_access, u.default_module_id,
    u.user_profile_pic is not null as has_profile_image
"""


def _fetch_users(cur, user_id=None):
    one = user_id is not None
    user_filter = "where u.id = %(id)s" if one else ""
    grant_filter = "where um.user_id = %(id)s" if one else ""
    cur.execute(
        f"select {_USER_COLUMNS} from users u {user_filter} order by lower(u.name), u.email",
        {"id": user_id},
    )
    users = cur.fetchall()
    cur.execute(
        f"""
        select um.user_id, m.slug, m.is_active, um.permission
        from user_modules um join modules m on m.id = um.module_id
        {grant_filter}
        order by m.sort_order, m.id
        """,
        {"id": user_id},
    )
    grants = {}
    active = {}
    for row in cur.fetchall():
        grants.setdefault(row["user_id"], {})[row["slug"]] = row["permission"]
        if row["is_active"]:
            active.setdefault(row["user_id"], []).append(row["slug"])
    for user in users:
        user["modules"] = grants.get(user["id"], {})
        user["active_modules"] = active.get(user["id"], [])
    return users


def list_modules():
    with get_db().connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                "select id, slug, name, icon, sort_order, is_active from modules order by sort_order, id"
            )
            return cur.fetchall()


def list_users():
    """Every user with `modules` ({slug: permission}) and `active_modules` (slugs, in order)."""
    with get_db().connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            return _fetch_users(cur)


def get_user(user_id):
    with get_db().connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            users = _fetch_users(cur, user_id)
    if not users:
        raise UserNotFound("That user no longer exists.")
    return users[0]


def create_user(email, name=None, hub_access=False, grants=None):
    email = _clean_email(email)
    name = _clean_name(name, email)
    hub_access = _clean_hub_access(hub_access)
    with get_db().connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            grant_ids = _grant_ids(cur, grants or {})
            cur.execute(
                """
                insert into users (email, name, hub_access) values (%(email)s, %(name)s, %(hub)s)
                on conflict (email) do nothing
                returning id
                """,
                {"email": email, "name": name, "hub": hub_access},
            )
            row = cur.fetchone()
            if row is None:
                raise UserExists(f"{email} is already a user.")
            _replace_grants(cur, row["id"], grant_ids)
            return _fetch_users(cur, row["id"])[0]


def update_user(user_id, *, name=None, hub_access=None, grants=None):
    """Change any of name, hub access and grants. `grants` replaces all of the user's grants."""
    with get_db().connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("select id from users where id = %(id)s for update", {"id": user_id})
            if cur.fetchone() is None:
                raise UserNotFound("That user no longer exists.")
            if name is not None:
                cur.execute(
                    "update users set name = %(name)s where id = %(id)s",
                    {"name": _clean_name(name), "id": user_id},
                )
            if hub_access is not None:
                cur.execute(
                    "update users set hub_access = %(hub)s where id = %(id)s",
                    {"hub": _clean_hub_access(hub_access), "id": user_id},
                )
            if grants is not None:
                _replace_grants(cur, user_id, _grant_ids(cur, grants))
            return _fetch_users(cur, user_id)[0]


def delete_user(user_id, acting_user_id):
    if user_id == acting_user_id:
        raise AdminError("You can't remove your own account.")
    with get_db().connection() as conn:
        with conn.cursor() as cur:
            cur.execute("update users set default_module_id = null where id = %(id)s", {"id": user_id})
            cur.execute("delete from users where id = %(id)s", {"id": user_id})
            if cur.rowcount == 0:
                raise UserNotFound("That user no longer exists.")


def get_setting(key: str) -> str:
    """Return a setting value for a known key."""
    if key not in KNOWN_SETTINGS:
        raise AdminError(f"Unknown setting '{key}'.")
    with get_db().connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("select value from app_settings where key = %(key)s", {"key": key})
            row = cur.fetchone()
    if row is None:
        raise AdminError(f"Setting '{key}' is not set.")
    return row["value"]


def set_settings(updates: dict) -> dict:
    """Persist allowlisted settings. Returns the full known-settings snapshot after write."""
    if not isinstance(updates, dict) or not updates:
        raise AdminError("Send at least one setting to update.")
    unknown = [k for k in updates if k not in KNOWN_SETTINGS]
    if unknown:
        raise AdminError(f"Unknown setting '{unknown[0]}'.")
    cleaned = {}
    for key, raw in updates.items():
        value = (raw if isinstance(raw, str) else str(raw or "")).strip().lower()
        allowed = KNOWN_SETTINGS[key]
        if value not in allowed:
            raise AdminError(f"{key} must be one of: {', '.join(allowed)}.")
        cleaned[key] = value
    with get_db().connection() as conn:
        with conn.cursor() as cur:
            for key, value in cleaned.items():
                cur.execute(
                    """
                    insert into app_settings (key, value) values (%(key)s, %(value)s)
                    on conflict (key) do update set value = excluded.value
                    """,
                    {"key": key, "value": value},
                )
    return list_settings()


def list_settings() -> dict:
    """All known hub settings with current values."""
    return {key: get_setting(key) for key in KNOWN_SETTINGS}
