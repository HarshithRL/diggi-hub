"""Apply schema.sql and sync YAML registries. Safe to run repeatedly.

Run from `backend/` (start-dev.ps1 sets PYTHONPATH). Connection settings come
from PG* env vars / database.yml.
"""

from __future__ import annotations

from pathlib import Path

from config import load_profile, reset_cache
from db.connection import _provider, identity_issuer
from db.registry import sync_registries
from db.users import _role_for_email
from platform_database import database

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def _schema_applied(conn) -> bool:
    row = conn.execute(
        """
        select 1
        from information_schema.tables
        where table_schema = current_schema()
          and table_name = 'users'
        """
    ).fetchone()
    return row is not None


def apply_migrations(conn) -> None:
    """Idempotent alters for databases created before later columns existed."""
    conn.execute(
        """
        alter table users add column if not exists profile_pic bytea null;
        alter table users add column if not exists profile_pic_type varchar(100) null;
        """
    )


def apply_schema(conn) -> bool:
    """Apply schema.sql once, then always run migrations. Returns True when schema.sql ran."""
    created = False
    if not _schema_applied(conn):
        sql = SCHEMA_PATH.read_text(encoding="utf-8")
        conn.execute(sql)
        created = True
    apply_migrations(conn)
    return created


def seed_admin_users(conn) -> int:
    """Ensure profile.yml admin_emails exist as admin users (default-deny grants)."""
    emails = [
        str(e).strip().lower()
        for e in (load_profile().get("admin_emails") or [])
        if e
    ]
    issuer = identity_issuer()
    count = 0
    for email in emails:
        role = _role_for_email(email)
        local = email.split("@", 1)[0]
        name = (
            " ".join(
                p.capitalize()
                for p in local.replace(".", " ").replace("_", " ").split()
            )
            or email
        )
        conn.execute(
            """
            insert into users (
                email, name, identity_issuer, identity_subject, role, is_active
            )
            values (%(email)s, %(name)s, %(issuer)s, %(subject)s, %(role)s, true)
            on conflict (identity_issuer, identity_subject) do update set
                email = excluded.email,
                role = excluded.role,
                is_active = true,
                updated_at = now()
            """,
            {
                "email": email,
                "name": name,
                "issuer": issuer,
                "subject": email,
                "role": role,
            },
        )
        count += 1
    return count


def main() -> None:
    reset_cache()
    db = database.postgres(_provider(), pooled=False)
    with db.connection() as conn:
        created = apply_schema(conn)
        counts = sync_registries(conn)
        admins = seed_admin_users(conn)
    action = "Schema applied" if created else "Schema already present"
    print(
        f"{action}. "
        f"Synced modules={counts['modules']} models={counts['models']} "
        f"connectors={counts['connectors']}. Seeded {admins} admin user(s)."
    )


if __name__ == "__main__":
    main()
