"""User, access and profile-picture queries for the hub. Uses platform_database.

Identity comes from the caller (forwarded header or local CLI profile). Rows are keyed by email.
"""

import os
import re
import threading

from psycopg.rows import dict_row

from platform_database import DatabaseConfigError, database
from platform_databricks import execution_mode, lakebase

MAX_PROFILE_PIC_BYTES = 5 * 1024 * 1024
ALLOWED_PROFILE_PIC_TYPES = {"image/png", "image/jpeg", "image/webp", "image/gif"}

BACKEND_ENV = "DB_BACKEND"
# `local`: Postgres on this machine (start-dev.ps1). Not allowed on a Databricks App.
# `postgres`: a hosted Postgres reached with fixed PG* credentials over TLS.
# `lakebase`: Databricks Lakebase as the App service principal (OAuth token per connection),
#             with the hub tables in their own schema (HUB_DB_SCHEMA).
BACKENDS = ("local", "postgres", "lakebase")
HOSTED_SSLMODES = {"require", "verify-ca", "verify-full"}
LOOPBACK_HOSTS = {"", "localhost", "127.0.0.1", "::1"}

LAKEBASE_ENDPOINT_ENV = "LAKEBASE_ENDPOINT"
SCHEMA_ENV = "HUB_DB_SCHEMA"
DEFAULT_SCHEMA = "ds_hub"
_SCHEMA_RE = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


class SchemaProvider:
    """Wraps a provider so every connection uses `schema` as its search_path."""

    def __init__(self, inner, schema):
        self._inner = inner
        self.schema = schema

    def connect_kwargs(self):
        return {**self._inner.connect_kwargs(), "options": f"-c search_path={self.schema}"}

    def __repr__(self):
        return f"SchemaProvider({self._inner!r}, schema={self.schema!r})"


def hub_schema():
    """The Postgres schema for the hub tables on Lakebase. Validated, because it is put into SQL."""
    schema = (os.environ.get(SCHEMA_ENV) or DEFAULT_SCHEMA).strip()
    if not _SCHEMA_RE.match(schema):
        raise DatabaseConfigError(f"{SCHEMA_ENV} must be lowercase letters, digits and underscores.")
    return schema


def lakebase_provider(**overrides):
    """Lakebase provider for the hub, as the app service principal (locally: the CLI profile user)."""
    if not (overrides.get("endpoint") or (os.environ.get(LAKEBASE_ENDPOINT_ENV) or "").strip()):
        raise DatabaseConfigError(
            "DB_BACKEND=lakebase needs LAKEBASE_ENDPOINT (app.yaml: valueFrom the postgres resource)."
        )
    return SchemaProvider(lakebase({"app": "sp"}, **overrides), hub_schema())

_db = None
_db_lock = threading.Lock()


class ProfilePicError(Exception):
    """The uploaded picture was rejected. The message is safe to show."""


def resolve_backend():
    """Pick the database backend from DB_BACKEND and where the process runs. Fails closed.

    Local runs default to `local`. A Databricks App must set DB_BACKEND explicitly, and
    `local` is refused there: the App container's disk is wiped on every restart.
    """
    on_app = execution_mode(None) == "databricks_app"
    backend = (os.environ.get(BACKEND_ENV) or "").strip().lower()
    if not backend:
        if on_app:
            raise DatabaseConfigError("Set DB_BACKEND=lakebase (or postgres) on the Databricks App.")
        backend = "local"
    if backend not in BACKENDS:
        raise DatabaseConfigError(f"DB_BACKEND must be one of: {', '.join(BACKENDS)}.")
    if backend == "local" and on_app:
        raise DatabaseConfigError("DB_BACKEND=local is not allowed on a Databricks App.")
    return backend


def _provider():
    backend = resolve_backend()
    if backend == "lakebase":
        return lakebase_provider()
    provider = database.local()  # PG* environment variables
    if backend == "postgres":
        kwargs = provider.connect_kwargs()
        if kwargs["host"].strip().lower() in LOOPBACK_HOSTS:
            raise DatabaseConfigError("DB_BACKEND=postgres needs PGHOST set to the hosted server.")
        if kwargs["sslmode"] not in HOSTED_SSLMODES:
            raise DatabaseConfigError("DB_BACKEND=postgres needs PGSSLMODE=require (or verify-*).")
    return provider


def check_db():
    """Fail at startup on bad database settings, before any request needs them."""
    _provider()


def get_db():
    """One Database per process, built on first use. See resolve_backend()."""
    global _db
    with _db_lock:
        if _db is None:
            _db = database.postgres(_provider())
        return _db


def close_db():
    global _db
    with _db_lock:
        db, _db = _db, None
    if db is not None:
        db.close()


def _user_dict(row):
    return {
        "id": row["id"],
        "email": row["email"],
        "name": row["name"],
        "hub_access": row["hub_access"],
        "default_module_id": row["default_module_id"],
        "has_profile_image": row["has_profile_image"],
    }


def get_or_create_user(email, name):
    """Return the user row for `email`, inserting it with no access if it is new.

    Name is written only on insert. An admin edits it in the database afterwards.
    """
    email = (email or "").strip().lower()
    if not email:
        raise ValueError("email is required")
    name = (name or "").strip() or email
    with get_db().connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                insert into users (email, name) values (%(email)s, %(name)s)
                on conflict (email) do nothing
                """,
                {"email": email, "name": name},
            )
            cur.execute(
                """
                select id, email, name, hub_access, default_module_id,
                       user_profile_pic is not null as has_profile_image
                from users where email = %(email)s
                """,
                {"email": email},
            )
            return _user_dict(cur.fetchone())


def granted_modules(user_id):
    """Active modules the user has, with their permission."""
    with get_db().connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                select m.id, m.slug, m.name, m.icon, m.sort_order, um.permission
                from user_modules um
                join modules m on m.id = um.module_id
                where um.user_id = %(user_id)s and m.is_active
                order by m.sort_order, m.id
                """,
                {"user_id": user_id},
            )
            return cur.fetchall()


def get_profile_picture(user_id):
    """(bytes, content_type) or None."""
    with get_db().connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "select user_profile_pic, user_profile_pic_type from users where id = %(id)s",
                {"id": user_id},
            )
            row = cur.fetchone()
    if not row or row[0] is None:
        return None
    return bytes(row[0]), row[1] or "image/png"


def set_profile_picture(user_id, data, content_type):
    if not data:
        raise ProfilePicError("The file is empty.")
    if len(data) > MAX_PROFILE_PIC_BYTES:
        raise ProfilePicError("The picture must be 5 MB or smaller.")
    if content_type not in ALLOWED_PROFILE_PIC_TYPES:
        raise ProfilePicError("Use a PNG, JPEG, WebP or GIF picture.")
    with get_db().connection() as conn:
        conn.execute(
            "update users set user_profile_pic = %(data)s, user_profile_pic_type = %(type)s where id = %(id)s",
            {"data": data, "type": content_type, "id": user_id},
        )


def clear_profile_picture(user_id):
    with get_db().connection() as conn:
        conn.execute(
            "update users set user_profile_pic = null, user_profile_pic_type = null where id = %(id)s",
            {"id": user_id},
        )
