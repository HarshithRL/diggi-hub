"""Runs only when PGHOST, PGDATABASE and PGUSER point at a reachable Postgres."""

import os

import pytest

from platform_database import database

pytestmark = pytest.mark.integration

_NEEDED = ("PGHOST", "PGDATABASE", "PGUSER")


@pytest.mark.skipif(not all(os.environ.get(n) for n in _NEEDED), reason="PGHOST/PGDATABASE/PGUSER not set")
def test_pooled_connection_runs_select_one():
    db = database.postgres(database.local())
    try:
        db.check()
        with db.connection() as conn:
            assert conn.execute("select 2").fetchone() == (2,)
    finally:
        db.close()


@pytest.mark.skipif(not all(os.environ.get(n) for n in _NEEDED), reason="PGHOST/PGDATABASE/PGUSER not set")
def test_unpooled_connection_runs_select_one():
    db = database.postgres(database.local(), pooled=False)
    db.check()
    with db.connection() as conn:
        assert conn.execute("select 3").fetchone() == (3,)
