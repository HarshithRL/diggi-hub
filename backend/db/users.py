"""User identity upsert, lookups, and profile pictures."""

from __future__ import annotations

from psycopg.rows import dict_row

from config import load_profile
from db.connection import get_db, identity_issuer

_USER_COLUMNS = """
    id, email, name, identity_issuer, identity_subject,
    role, is_active, created_at, updated_at,
    profile_pic is not null as has_profile_image
"""


class ProfilePicError(Exception):
    """Uploaded picture rejected. Message is safe to show."""


def admin_emails() -> set[str]:
    emails = load_profile().get("admin_emails") or []
    return {str(e).strip().lower() for e in emails if e}


def is_admin_email(email: str) -> bool:
    return (email or "").strip().lower() in admin_emails()


def _role_for_email(email: str) -> str:
    return "admin" if is_admin_email(email) else "user"


def _avatar_limits() -> tuple[int, set[str]]:
    pic = load_profile().get("avatar") or {}
    max_bytes = int(pic.get("max_bytes") or 2 * 1024 * 1024)
    allowed = {
        str(t).strip().lower()
        for t in (pic.get("allowed_types") or [])
        if t
    } or {"image/png", "image/jpeg", "image/webp", "image/gif"}
    return max_bytes, allowed


def _row_dict(row) -> dict:
    out = dict(row)
    if out.get("id") is not None:
        out["id"] = str(out["id"])
    if out.get("created_at") is not None:
        out["created_at"] = out["created_at"].isoformat()
    if out.get("updated_at") is not None:
        out["updated_at"] = out["updated_at"].isoformat()
    out["has_profile_image"] = bool(out.get("has_profile_image"))
    return out


def get_or_create_user(*, email: str, name: str, subject: str | None = None) -> dict:
    """Return the user row for this Databricks identity, inserting with default-deny access."""
    email = (email or "").strip().lower()
    if not email:
        raise ValueError("email is required")
    name = (name or "").strip() or email
    issuer = identity_issuer()
    subject = (subject or email).strip()
    role = _role_for_email(email)

    with get_db().connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                insert into users (
                    email, name, identity_issuer, identity_subject, role, is_active
                )
                values (
                    %(email)s, %(name)s, %(issuer)s, %(subject)s, %(role)s, true
                )
                on conflict (identity_issuer, identity_subject) do update set
                    email = excluded.email,
                    name = excluded.name,
                    role = excluded.role,
                    updated_at = now()
                returning id
                """,
                {
                    "email": email,
                    "name": name,
                    "issuer": issuer,
                    "subject": subject,
                    "role": role,
                },
            )
            user_id = cur.fetchone()["id"]
            cur.execute(
                f"select {_USER_COLUMNS} from users where id = %(id)s",
                {"id": user_id},
            )
            return _row_dict(cur.fetchone())


def get_user_by_id(user_id) -> dict | None:
    with get_db().connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                f"select {_USER_COLUMNS} from users where id = %(id)s",
                {"id": user_id},
            )
            row = cur.fetchone()
            return _row_dict(row) if row else None


def get_user_by_email(email: str) -> dict | None:
    email = (email or "").strip().lower()
    with get_db().connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                f"""
                select {_USER_COLUMNS}
                from users where lower(email) = %(email)s
                order by created_at
                limit 1
                """,
                {"email": email},
            )
            row = cur.fetchone()
            return _row_dict(row) if row else None


def list_users() -> list[dict]:
    with get_db().connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                f"""
                select {_USER_COLUMNS}
                from users
                order by lower(name), lower(email)
                """
            )
            return [_row_dict(r) for r in cur.fetchall()]


def get_profile_picture(user_id) -> tuple[bytes, str] | None:
    """(bytes, content_type) or None."""
    with get_db().connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                select profile_pic, profile_pic_type
                from users where id = %(id)s
                """,
                {"id": user_id},
            )
            row = cur.fetchone()
    if not row or row[0] is None:
        return None
    return bytes(row[0]), row[1] or "image/png"


def set_profile_picture(user_id, data: bytes, content_type: str) -> None:
    max_bytes, allowed = _avatar_limits()
    if not data:
        raise ProfilePicError("The file is empty.")
    if len(data) > max_bytes:
        mb = max(1, max_bytes // (1024 * 1024))
        raise ProfilePicError(f"Image is too large (max {mb} MB).")
    content_type = (content_type or "").strip().lower()
    if content_type not in allowed:
        raise ProfilePicError("Use a PNG, JPEG, WebP or GIF picture.")
    with get_db().connection() as conn:
        conn.execute(
            """
            update users
            set profile_pic = %(data)s,
                profile_pic_type = %(type)s,
                updated_at = now()
            where id = %(id)s
            """,
            {"data": data, "type": content_type, "id": user_id},
        )


def clear_profile_picture(user_id) -> None:
    with get_db().connection() as conn:
        conn.execute(
            """
            update users
            set profile_pic = null,
                profile_pic_type = null,
                updated_at = now()
            where id = %(id)s
            """,
            {"id": user_id},
        )
