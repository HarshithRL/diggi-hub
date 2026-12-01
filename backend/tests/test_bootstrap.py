"""db.bootstrap: schema, tables, seed and the optional copy-role grant, in that order."""

import pytest
from psycopg import sql

from db import bootstrap


class _Conn:
    def __init__(self):
        self.statements = []

    def execute(self, statement, params=None):
        self.statements.append((statement, params))

        class _Result:
            def fetchone(self):
                return (1,)

        return _Result()


def _text(statement):
    if isinstance(statement, sql.Composable):
        return statement.as_string(None)
    return statement


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    monkeypatch.delenv(bootstrap.LOADER_ROLE_ENV, raising=False)
    monkeypatch.delenv(bootstrap.LOADER_REVOKE_ENV, raising=False)


def test_order_schema_then_tables_then_seed():
    conn = _Conn()
    assert bootstrap.bootstrap(conn, "etex_hub") is None
    texts = [_text(s) for s, _ in conn.statements]

    assert texts[0] == 'create schema if not exists "etex_hub"'
    assert "search_path" in texts[1] and conn.statements[1][1] == ("etex_hub",)
    assert "create table if not exists modules" in texts[2]
    assert any("insert into users" in t for t in texts[3:])
    assert not any(t.startswith("grant") for t in texts)


def test_loader_role_grant(monkeypatch):
    monkeypatch.setenv(bootstrap.LOADER_ROLE_ENV, "someone@etexgroup.com")
    conn = _Conn()
    assert bootstrap.bootstrap(conn, "etex_hub") == "granted"
    grants = [_text(s) for s, _ in conn.statements if _text(s).startswith("grant")]

    assert grants == [
        'grant usage on schema "etex_hub" to "someone@etexgroup.com"',
        'grant select, insert, update, delete, truncate on all tables in schema "etex_hub" to "someone@etexgroup.com"',
        'grant usage, select, update on all sequences in schema "etex_hub" to "someone@etexgroup.com"',
    ]


def test_loader_role_revoke(monkeypatch):
    monkeypatch.setenv(bootstrap.LOADER_ROLE_ENV, "someone@etexgroup.com")
    monkeypatch.setenv(bootstrap.LOADER_REVOKE_ENV, "1")
    conn = _Conn()
    assert bootstrap.bootstrap(conn, "etex_hub") == "revoked"
    texts = [_text(s) for s, _ in conn.statements]
    assert not any(t.startswith("grant") for t in texts)
    assert sum(t.startswith("revoke") for t in texts) == 3


def test_role_name_is_quoted_not_spliced():
    statements = bootstrap.loader_statements("etex_hub", 'x"; drop table users; --')
    assert all('"x""; drop table users; --"' in _text(s) for s in statements)
