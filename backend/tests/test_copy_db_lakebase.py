"""copy_db --lakebase: settings are checked before anything connects."""

import pytest

from db import copy_db


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in ("TARGET_LAKEBASE_ENDPOINT", "TARGET_PGDATABASE"):
        monkeypatch.delenv(name, raising=False)


def test_lakebase_target_needs_endpoint_and_database(monkeypatch):
    def no_client(*_args):
        raise AssertionError("must not build a Databricks client before the settings are checked")

    monkeypatch.setattr(copy_db, "client_for", no_client)
    with pytest.raises(SystemExit, match="TARGET_LAKEBASE_ENDPOINT"):
        copy_db._lakebase_target_kwargs()


def test_lakebase_target_uses_endpoint_host_not_local_pghost(monkeypatch):
    monkeypatch.setenv("PGHOST", "127.0.0.1")  # the local source database
    monkeypatch.setenv("TARGET_LAKEBASE_ENDPOINT", "projects/p/branches/b/endpoints/primary")
    monkeypatch.setenv("TARGET_PGDATABASE", "hub_db")

    class _Hosts:
        host = "ep-x.database.azuredatabricks.net"

    class _Status:
        hosts = _Hosts()

    class _Endpoint:
        status = _Status()

    class _Postgres:
        def get_endpoint(self, name):
            assert name == "projects/p/branches/b/endpoints/primary"
            return _Endpoint()

    class _Client:
        postgres = _Postgres()

    monkeypatch.setattr(copy_db, "client_for", lambda *_a: _Client())
    seen = {}

    class _Provider:
        schema = "etex_hub"

        def connect_kwargs(self):
            return {"host": seen["host"], "dbname": seen["database"], "options": "-c search_path=etex_hub"}

    def fake_provider(**overrides):
        seen.update(overrides)
        return _Provider()

    import db.store

    monkeypatch.setattr(db.store, "lakebase_provider", fake_provider)
    kwargs = copy_db._lakebase_target_kwargs()

    assert kwargs["host"] == "ep-x.database.azuredatabricks.net"
    assert kwargs["dbname"] == "hub_db"
    assert seen["port"] == 5432
