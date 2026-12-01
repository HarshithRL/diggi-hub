"""Create the hub schema, tables and seed on Lakebase. Run once at App startup, as the App SP.

The service principal creates and so owns the schema and its tables. Safe to run on every start:
schema.sql and the seed are idempotent.

HUB_DB_LOADER_ROLE (optional): a Postgres role (e.g. your email) that gets read/write access to
the hub tables, for the one-off `python -m db.copy_db --lakebase`. HUB_DB_LOADER_REVOKE=1 takes
that access away again. Remove both variables once done.
"""

import os

from psycopg import sql

from db.init_db import apply_schema, seed
from db.store import lakebase_provider
from platform_database import database

LOADER_ROLE_ENV = "HUB_DB_LOADER_ROLE"
LOADER_REVOKE_ENV = "HUB_DB_LOADER_REVOKE"


def loader_statements(schema, role, revoke=False):
    """GRANT (or REVOKE) statements for the copy role on `schema`."""
    s, r = sql.Identifier(schema), sql.Identifier(role)
    if revoke:
        return [
            sql.SQL("revoke all on all tables in schema {} from {}").format(s, r),
            sql.SQL("revoke all on all sequences in schema {} from {}").format(s, r),
            sql.SQL("revoke usage on schema {} from {}").format(s, r),
        ]
    return [
        sql.SQL("grant usage on schema {} to {}").format(s, r),
        sql.SQL("grant select, insert, update, delete, truncate on all tables in schema {} to {}").format(s, r),
        sql.SQL("grant usage, select, update on all sequences in schema {} to {}").format(s, r),
    ]


def bootstrap(conn, schema):
    """Schema, then tables, then seed, then the optional loader grant. One transaction."""
    conn.execute(sql.SQL("create schema if not exists {}").format(sql.Identifier(schema)))
    conn.execute("select set_config('search_path', %s, true)", (schema,))
    apply_schema(conn)
    seed(conn)
    role = (os.environ.get(LOADER_ROLE_ENV) or "").strip()
    if role:
        revoke = (os.environ.get(LOADER_REVOKE_ENV) or "").strip() in ("1", "true", "yes")
        for statement in loader_statements(schema, role, revoke=revoke):
            conn.execute(statement)
        return "revoked" if revoke else "granted"
    return None


def bootstrap_lakebase():
    """Run `bootstrap` on the configured Lakebase database (see db.store.lakebase_provider)."""
    provider = lakebase_provider()
    db = database.postgres(provider, pooled=False)
    with db.connection() as conn:
        loader = bootstrap(conn, provider.schema)
    note = f" Loader access {loader}." if loader else ""
    # stdout ends up in the App logs.
    print(f"Hub database ready in schema {provider.schema}.{note}", flush=True)
