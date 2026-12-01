"""Copy the hub tables from the local Postgres to a hosted Postgres. One-off, run by hand.

Run from `backend/` with the same PYTHONPATH as start-dev.ps1, while local Postgres is up:

    $env:TARGET_PGHOST = "<server>.postgres.database.azure.com"
    $env:TARGET_PGUSER = "<admin user>"
    python -m db.copy_db            # prompts for the target password
    python -m db.copy_db --replace  # target already has rows: wipe and copy again

Lakebase target (the deployed App's database, tables owned by the App service principal):

    $env:TARGET_LAKEBASE_ENDPOINT = "projects/<p>/branches/<b>/endpoints/<e>"
    $env:TARGET_PGDATABASE = "<postgres database name>"
    python -m db.copy_db --lakebase --replace

    Signs in with the local DATABRICKS_CONFIG_PROFILE (your user and an OAuth token), into schema
    HUB_DB_SCHEMA (default ds_hub). The App creates the schema and tables at startup, so this
    skips schema.sql; your role needs write access there (see db.bootstrap HUB_DB_LOADER_ROLE).

Source: PG* variables (local, as start-dev.ps1 sets them). Only read from, never written.
Target: TARGET_PGHOST, TARGET_PGUSER, TARGET_PGDATABASE (default ds_hub), TARGET_PGPORT
(default 5432), TARGET_PGPASSWORD (prompted when unset), always over TLS.

Applies schema.sql on the target, copies modules, users (with avatars) and user_modules with
their ids, then moves the id sequences past the copied rows. All in one transaction: on any
error the target is left as it was. Prints counts only, never row contents or passwords.
"""

import argparse
import getpass
import os
import sys

import psycopg

from db.init_db import SCHEMA_PATH
from platform_database import database
from platform_databricks import client_for

TABLES = ("modules", "users", "user_modules")
LOOPBACK_HOSTS = {"", "localhost", "127.0.0.1", "::1"}


def _target_kwargs():
    host = (os.environ.get("TARGET_PGHOST") or "").strip()
    user = (os.environ.get("TARGET_PGUSER") or "").strip()
    if not host or not user:
        sys.exit("Set TARGET_PGHOST and TARGET_PGUSER to the hosted server.")
    if host.lower() in LOOPBACK_HOSTS:
        sys.exit("TARGET_PGHOST points at this machine. The target must be the hosted server.")
    password = os.environ.get("TARGET_PGPASSWORD")
    if password is None:
        password = getpass.getpass(f"Password for {user} on {host}: ")
    return database.local(
        host=host,
        port=os.environ.get("TARGET_PGPORT") or "5432",
        dbname=os.environ.get("TARGET_PGDATABASE") or "ds_hub",
        user=user,
        password=password,
        sslmode="require",
    ).connect_kwargs()


def _lakebase_target_kwargs():
    from db.store import lakebase_provider

    endpoint = (os.environ.get("TARGET_LAKEBASE_ENDPOINT") or "").strip()
    dbname = (os.environ.get("TARGET_PGDATABASE") or "").strip()
    if not endpoint or not dbname:
        sys.exit("Set TARGET_LAKEBASE_ENDPOINT and TARGET_PGDATABASE to the App's Lakebase database.")
    # Look the host up from the endpoint: PGHOST here points at the local source database.
    status = client_for("app", None).postgres.get_endpoint(name=endpoint).status
    host = getattr(getattr(status, "hosts", None), "host", None)
    if not host:
        sys.exit("The Lakebase endpoint has no host. Is it running?")
    provider = lakebase_provider(endpoint=endpoint, host=host, database=dbname, port=5432)
    return provider.connect_kwargs()


def _counts(conn):
    return {t: conn.execute(f"select count(*) from {t}").fetchone()[0] for t in TABLES}


def _read_source(conn):
    return {
        "modules": conn.execute(
            "select id, name, slug, icon, sort_order, is_active from modules order by id"
        ).fetchall(),
        "users": conn.execute(
            """
            select id, email, name, hub_access, default_module_id,
                   user_profile_pic, user_profile_pic_type
            from users order by id
            """
        ).fetchall(),
        "user_modules": conn.execute(
            "select user_id, module_id, permission from user_modules order by user_id, module_id"
        ).fetchall(),
    }


def _write_target(conn, rows):
    with conn.cursor() as cur:
        cur.executemany(
            """
            insert into modules (id, name, slug, icon, sort_order, is_active)
            values (%s, %s, %s, %s, %s, %s)
            """,
            rows["modules"],
        )
        # default_module_id must point at a user_modules row, so it is set after those exist.
        cur.executemany(
            """
            insert into users (id, email, name, hub_access, default_module_id,
                               user_profile_pic, user_profile_pic_type)
            values (%s, %s, %s, %s, null, %s, %s)
            """,
            [(r[0], r[1], r[2], r[3], r[5], r[6]) for r in rows["users"]],
        )
        cur.executemany(
            "insert into user_modules (user_id, module_id, permission) values (%s, %s, %s)",
            rows["user_modules"],
        )
        cur.executemany(
            "update users set default_module_id = %s where id = %s",
            [(r[4], r[0]) for r in rows["users"] if r[4] is not None],
        )
        for table in ("modules", "users"):
            cur.execute(
                f"""
                select setval(pg_get_serial_sequence('{table}', 'id'),
                              coalesce((select max(id) from {table}), 1),
                              exists (select 1 from {table}))
                """
            )


def main(argv=None):
    parser = argparse.ArgumentParser(description="Copy the hub tables from local Postgres to a hosted one.")
    parser.add_argument(
        "--lakebase",
        action="store_true",
        help="Target the App's Lakebase database (TARGET_LAKEBASE_ENDPOINT, TARGET_PGDATABASE).",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Delete every row in the target hub tables first (they must be backed up or disposable).",
    )
    args = parser.parse_args(argv)

    target_kwargs = _lakebase_target_kwargs() if args.lakebase else _target_kwargs()
    source_kwargs = database.local().connect_kwargs()

    with psycopg.connect(**source_kwargs, connect_timeout=10) as source:
        source.read_only = True
        rows = _read_source(source)
    source_counts = {t: len(rows[t]) for t in TABLES}
    print(f"Source (local): {source_counts}")

    with psycopg.connect(**target_kwargs, connect_timeout=15) as target:
        # One transaction: psycopg commits on clean exit and rolls back on any exception.
        if not args.lakebase:
            # On Lakebase the App's service principal owns the tables and has created them.
            target.execute(SCHEMA_PATH.read_text(encoding="utf-8"))
        existing = _counts(target)
        if any(existing.values()):
            if not args.replace:
                target.rollback()
                sys.exit(
                    f"Target already has rows {existing}. Nothing was changed. "
                    "Re-run with --replace to wipe and copy again."
                )
            # No `restart identity`: that needs sequence ownership. setval below resets them anyway.
            target.execute("truncate user_modules, users, modules")
        _write_target(target, rows)
        copied = _counts(target)
        if copied != source_counts:
            raise RuntimeError(f"Row counts differ after copy: target {copied}, source {source_counts}")

    print(f"Copied to {target_kwargs['host']}/{target_kwargs['dbname']}: {copied}")


if __name__ == "__main__":
    main()
