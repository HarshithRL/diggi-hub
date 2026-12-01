"""DB_BACKEND selection in db.store: local by default on a laptop, fail closed on a Databricks App."""

import pytest

from db import store
from platform_database import DatabaseConfigError

ENV = ("DB_BACKEND", "DATABRICKS_APP_PORT", "LAKEBASE_ENDPOINT", "HUB_DB_SCHEMA", "PGHOST", "PGPORT", "PGDATABASE", "PGUSER", "PGPASSWORD", "PGSSLMODE")


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PGDATABASE", "etex_hub")
    monkeypatch.setenv("PGUSER", "etex")


def _on_app(monkeypatch):
    monkeypatch.setenv("DATABRICKS_APP_PORT", "8000")


def test_local_run_defaults_to_local(monkeypatch):
    assert store.resolve_backend() == "local"
    assert store._provider().connect_kwargs()["host"] == "localhost"


def test_app_without_db_backend_fails(monkeypatch):
    _on_app(monkeypatch)
    with pytest.raises(DatabaseConfigError, match="Set DB_BACKEND=lakebase"):
        store.check_db()


def test_app_refuses_local(monkeypatch):
    _on_app(monkeypatch)
    monkeypatch.setenv("DB_BACKEND", "local")
    with pytest.raises(DatabaseConfigError, match="not allowed on a Databricks App"):
        store.check_db()


@pytest.mark.parametrize("value", ["sqlite", "mysql"])
def test_unknown_backend_fails(monkeypatch, value):
    monkeypatch.setenv("DB_BACKEND", value)
    with pytest.raises(DatabaseConfigError):
        store.check_db()


def test_app_postgres_uses_pg_env_over_tls(monkeypatch):
    _on_app(monkeypatch)
    monkeypatch.setenv("DB_BACKEND", "postgres")
    monkeypatch.setenv("PGHOST", "hub.postgres.database.azure.com")
    monkeypatch.setenv("PGPASSWORD", "s3cret")
    monkeypatch.setenv("PGSSLMODE", "require")

    kwargs = store._provider().connect_kwargs()

    assert kwargs["host"] == "hub.postgres.database.azure.com"
    assert kwargs["sslmode"] == "require"


def test_postgres_needs_a_remote_host(monkeypatch):
    monkeypatch.setenv("DB_BACKEND", "postgres")
    monkeypatch.setenv("PGSSLMODE", "require")
    with pytest.raises(DatabaseConfigError, match="PGHOST"):
        store.check_db()


@pytest.mark.parametrize("sslmode", [None, "disable", "prefer"])
def test_postgres_needs_tls(monkeypatch, sslmode):
    monkeypatch.setenv("DB_BACKEND", "postgres")
    monkeypatch.setenv("PGHOST", "hub.postgres.database.azure.com")
    if sslmode:
        monkeypatch.setenv("PGSSLMODE", sslmode)
    with pytest.raises(DatabaseConfigError, match="PGSSLMODE"):
        store.check_db()


class _FakeLakebase:
    def __init__(self, auth, **overrides):
        self.auth = auth
        self.overrides = overrides

    def connect_kwargs(self):
        return {"host": "ep-x.database.azuredatabricks.net", "user": "sp-id", "password": "tok", "sslmode": "require"}


@pytest.fixture
def fake_lakebase(monkeypatch):
    built = []

    def factory(auth, **overrides):
        provider = _FakeLakebase(auth, **overrides)
        built.append(provider)
        return provider

    monkeypatch.setattr(store, "lakebase", factory)
    return built


def test_app_lakebase_connects_as_sp_in_hub_schema(monkeypatch, fake_lakebase):
    _on_app(monkeypatch)
    monkeypatch.setenv("DB_BACKEND", "lakebase")
    monkeypatch.setenv("LAKEBASE_ENDPOINT", "projects/p/branches/b/endpoints/primary")

    store.check_db()
    kwargs = store._provider().connect_kwargs()

    assert fake_lakebase[0].auth == {"app": "sp"}
    assert kwargs["options"] == "-c search_path=etex_hub"
    assert kwargs["host"] == "ep-x.database.azuredatabricks.net"
    assert "tok" not in repr(store._provider())


def test_lakebase_needs_endpoint(monkeypatch, fake_lakebase):
    _on_app(monkeypatch)
    monkeypatch.setenv("DB_BACKEND", "lakebase")
    with pytest.raises(DatabaseConfigError, match="LAKEBASE_ENDPOINT"):
        store.check_db()
    assert fake_lakebase == []


def test_lakebase_schema_from_env(monkeypatch, fake_lakebase):
    monkeypatch.setenv("DB_BACKEND", "lakebase")
    monkeypatch.setenv("LAKEBASE_ENDPOINT", "projects/p/branches/b/endpoints/primary")
    monkeypatch.setenv("HUB_DB_SCHEMA", "hub_dev")
    assert store._provider().connect_kwargs()["options"] == "-c search_path=hub_dev"


@pytest.mark.parametrize("schema", ["Etex", "etex-hub", "etex;drop", "1etex", "a b"])
def test_lakebase_schema_is_validated(monkeypatch, fake_lakebase, schema):
    monkeypatch.setenv("DB_BACKEND", "lakebase")
    monkeypatch.setenv("LAKEBASE_ENDPOINT", "projects/p/branches/b/endpoints/primary")
    monkeypatch.setenv("HUB_DB_SCHEMA", schema)
    with pytest.raises(DatabaseConfigError, match="HUB_DB_SCHEMA"):
        store.check_db()
