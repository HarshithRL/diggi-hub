"""Unit tests with psycopg.Connection.connect faked. No database needed."""

import psycopg
import pytest

from platform_database import DatabaseError, database


class _FakeCursor:
    def __init__(self, log):
        self._log = log

    def fetchone(self):
        return (1,)


class _FakeConn:
    def __init__(self, kwargs, log):
        self.kwargs = kwargs
        self._log = log
        self.events = []

    def execute(self, sql):
        self.events.append(("execute", sql))
        return _FakeCursor(self._log)

    def commit(self):
        self.events.append("commit")

    def rollback(self):
        self.events.append("rollback")

    def close(self):
        self.events.append("close")


class _RotatingProvider:
    """Hands out a new password on every call, like a refreshed token."""

    def __init__(self):
        self.calls = 0

    def connect_kwargs(self):
        self.calls += 1
        return {"host": "h", "port": 5432, "dbname": "d", "user": "u", "password": f"tok-{self.calls}"}


@pytest.fixture
def fake_connect(monkeypatch):
    made = []

    def _connect(cls, conninfo="", **kwargs):
        conn = _FakeConn(kwargs, log=None)
        made.append(conn)
        return conn

    monkeypatch.setattr(psycopg.Connection, "connect", classmethod(_connect))
    return made


def test_each_unpooled_connection_asks_provider_again(fake_connect):
    provider = _RotatingProvider()
    db = database.postgres(provider, pooled=False)

    with db.connection():
        pass
    with db.connection():
        pass

    assert [c.kwargs["password"] for c in fake_connect] == ["tok-1", "tok-2"]


def test_commit_on_success_then_close(fake_connect):
    db = database.postgres(_RotatingProvider(), pooled=False)
    with db.connection() as conn:
        conn.execute("select 1")
    assert fake_connect[0].events == [("execute", "select 1"), "commit", "close"]


def test_rollback_on_error_then_close(fake_connect):
    db = database.postgres(_RotatingProvider(), pooled=False)
    with pytest.raises(ValueError):
        with db.connection() as conn:
            raise ValueError("boom")
    assert fake_connect[0].events == ["rollback", "close"]


def test_check_runs_select_one(fake_connect):
    db = database.postgres(_RotatingProvider(), pooled=False)
    db.check()
    assert ("execute", "select 1") in fake_connect[0].events


def test_check_wraps_operational_error_without_message(monkeypatch):
    def _fail(cls, conninfo="", **kwargs):
        raise psycopg.OperationalError("password authentication failed for user secret-user")

    monkeypatch.setattr(psycopg.Connection, "connect", classmethod(_fail))
    db = database.postgres(_RotatingProvider(), pooled=False)
    with pytest.raises(DatabaseError) as info:
        db.check()
    assert "secret-user" not in str(info.value)


def test_closed_database_refuses_pooled_use():
    db = database.postgres(_RotatingProvider())
    db.close()
    db.close()  # idempotent
    with pytest.raises(DatabaseError, match="closed"):
        with db.connection():
            pass
