"""Lakebase provider tests with a fake SDK client. No network."""

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

import platform_databricks.client as cl
import platform_databricks.lakebase_provider as lp
from platform_databricks import AuthError, LakebaseConfigError, lakebase

ENDPOINT = "projects/p1/branches/b1/endpoints/e1"
SECRET = "eyJ-super-secret-token"


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for name in (
        "LAKEBASE_ENDPOINT",
        "PGHOST",
        "PGDATABASE",
        "PGPORT",
        "PGUSER",
        "DATABRICKS_APP_PORT",
        "DATABRICKS_HOST",
        "DATABRICKS_CONFIG_PROFILE",
    ):
        monkeypatch.delenv(name, raising=False)


class FakePostgres:
    def __init__(self, tokens=None, host="ep.lakebase.test"):
        self.calls = []
        self._tokens = list(tokens or [])
        self._host = host
        self.fail = False

    def generate_database_credential(self, endpoint):
        self.calls.append(endpoint)
        if self.fail:
            raise RuntimeError(f"request failed with {SECRET}")
        return self._tokens.pop(0) if self._tokens else SimpleNamespace(token=SECRET, expire_time=None)

    def get_endpoint(self, name):
        return SimpleNamespace(status=SimpleNamespace(hosts=SimpleNamespace(host=self._host)))


class FakeClient:
    def __init__(self, postgres=None, user_name="ana@example.com"):
        self.postgres = postgres or FakePostgres()
        self.current_user = SimpleNamespace(me=lambda: SimpleNamespace(user_name=user_name))


@pytest.fixture
def client(monkeypatch):
    fake = FakeClient()
    monkeypatch.setattr(lp, "_client_for", lambda kind, token: fake)
    return fake


# --- auth shapes ---------------------------------------------------------------


@pytest.mark.parametrize(
    "auth",
    [
        "sp",
        {},
        {"app": "other"},
        {"user": ""},
        {"user": "   "},
        {"user": None},
        {"app": "sp", "user": SECRET},
        {"role": "admin"},
    ],
)
def test_bad_auth_shapes_are_rejected_without_echoing_secret(auth, monkeypatch):
    monkeypatch.setenv("LAKEBASE_ENDPOINT", ENDPOINT)
    with pytest.raises(AuthError) as info:
        lakebase(auth)
    assert SECRET not in str(info.value)


def test_user_auth_builds_client_from_forwarded_token(monkeypatch):
    seen = {}

    def fake_workspace_client(*, mode, profile=None, token=None):
        seen.update(mode=mode, profile=profile, token=token)
        return FakeClient()

    monkeypatch.setattr(cl, "workspace_client", fake_workspace_client)
    monkeypatch.setenv("LAKEBASE_ENDPOINT", ENDPOINT)

    lakebase({"user": SECRET})

    assert seen == {"mode": "databricks_app", "profile": None, "token": SECRET}


def test_app_sp_on_app_uses_default_client_and_pguser(monkeypatch):
    built = []
    monkeypatch.setattr(lp, "execution_mode", lambda token: "databricks_app")
    monkeypatch.setattr(cl, "execution_mode", lambda token: "databricks_app")
    monkeypatch.setattr(cl, "WorkspaceClient", lambda: built.append(1) or FakeClient(user_name="ignored"))
    monkeypatch.setenv("LAKEBASE_ENDPOINT", ENDPOINT)
    monkeypatch.setenv("PGHOST", "h")
    monkeypatch.setenv("PGUSER", "sp-client-id")

    provider = lakebase({"app": "sp"})
    kwargs = provider.connect_kwargs()

    assert built == [1]
    assert kwargs["user"] == "sp-client-id"


def test_app_sp_locally_uses_cli_profile(monkeypatch):
    seen = {}

    def fake_workspace_client(*, mode, profile=None, token=None):
        seen.update(mode=mode, profile=profile)
        return FakeClient()

    monkeypatch.setattr(cl, "workspace_client", fake_workspace_client)
    monkeypatch.setattr(cl, "execution_mode", lambda token: "local")
    monkeypatch.setattr(lp, "execution_mode", lambda token: "local")
    monkeypatch.setenv("DATABRICKS_CONFIG_PROFILE", "dev")
    monkeypatch.setenv("LAKEBASE_ENDPOINT", ENDPOINT)

    lakebase({"app": "sp"})

    assert seen == {"mode": "local", "profile": "dev"}


# --- settings precedence ----------------------------------------------------------


def test_endpoint_is_required(client):
    with pytest.raises(LakebaseConfigError, match="LAKEBASE_ENDPOINT"):
        lakebase({"user": SECRET})


def test_argument_beats_environment(client, monkeypatch):
    monkeypatch.setenv("LAKEBASE_ENDPOINT", "projects/x/branches/y/endpoints/z")
    monkeypatch.setenv("PGHOST", "env-host")
    monkeypatch.setenv("PGDATABASE", "env_db")
    monkeypatch.setenv("PGPORT", "6000")

    kwargs = lakebase({"user": SECRET}, endpoint=ENDPOINT, host="arg-host", database="arg_db", port=7000).connect_kwargs()

    assert kwargs["host"] == "arg-host"
    assert kwargs["dbname"] == "arg_db"
    assert kwargs["port"] == 7000
    assert client.postgres.calls == [ENDPOINT]


def test_defaults_and_host_lookup(client, monkeypatch):
    monkeypatch.setenv("LAKEBASE_ENDPOINT", ENDPOINT)

    kwargs = lakebase({"user": SECRET}).connect_kwargs()

    assert kwargs["host"] == "ep.lakebase.test"
    assert kwargs["dbname"] == "databricks_postgres"
    assert kwargs["port"] == 5432
    assert kwargs["user"] == "ana@example.com"


def test_bad_pgport_is_config_error(client, monkeypatch):
    monkeypatch.setenv("LAKEBASE_ENDPOINT", ENDPOINT)
    monkeypatch.setenv("PGPORT", "abc")
    with pytest.raises(LakebaseConfigError, match="PGPORT"):
        lakebase({"user": SECRET})


# --- connection kwargs and token lifecycle -------------------------------------------


def test_sslmode_is_always_require(client, monkeypatch):
    monkeypatch.setenv("LAKEBASE_ENDPOINT", ENDPOINT)
    assert lakebase({"user": SECRET}).connect_kwargs()["sslmode"] == "require"


def test_token_is_cached_until_near_expiry(client, monkeypatch):
    now = {"t": 1_000_000.0}
    monkeypatch.setattr(lp, "_clock", lambda: now["t"])
    expiry = datetime.fromtimestamp(now["t"] + 3600, tz=timezone.utc)
    client.postgres._tokens = [SimpleNamespace(token="t1", expire_time=expiry)] * 3
    monkeypatch.setenv("LAKEBASE_ENDPOINT", ENDPOINT)

    provider = lakebase({"user": SECRET})
    assert provider.connect_kwargs()["password"] == "t1"
    now["t"] += 1000
    assert provider.connect_kwargs()["password"] == "t1"
    assert len(client.postgres.calls) == 1


def test_token_is_reminted_inside_refresh_margin(client, monkeypatch):
    now = {"t": 1_000_000.0}
    monkeypatch.setattr(lp, "_clock", lambda: now["t"])
    client.postgres._tokens = [
        SimpleNamespace(token="t1", expire_time=datetime.fromtimestamp(now["t"] + 3600, tz=timezone.utc)),
        SimpleNamespace(token="t2", expire_time=datetime.fromtimestamp(now["t"] + 7200, tz=timezone.utc)),
    ]
    monkeypatch.setenv("LAKEBASE_ENDPOINT", ENDPOINT)

    provider = lakebase({"user": SECRET})
    provider.connect_kwargs()
    now["t"] += 3600 - lp.REFRESH_MARGIN_SECONDS + 1
    assert provider.connect_kwargs()["password"] == "t2"


def test_missing_expiry_assumes_fifty_five_minutes(client, monkeypatch):
    now = {"t": 500.0}
    monkeypatch.setattr(lp, "_clock", lambda: now["t"])
    client.postgres._tokens = [SimpleNamespace(token="t1", expire_time=None)]
    monkeypatch.setenv("LAKEBASE_ENDPOINT", ENDPOINT)

    provider = lakebase({"user": SECRET})
    provider.connect_kwargs()
    now["t"] += lp.ASSUMED_LIFETIME_SECONDS - lp.REFRESH_MARGIN_SECONDS + 1
    client.postgres._tokens = [SimpleNamespace(token="t2", expire_time=None)]
    assert provider.connect_kwargs()["password"] == "t2"


def test_sdk_failure_does_not_leak_token_text(client, monkeypatch):
    client.postgres.fail = True
    monkeypatch.setenv("LAKEBASE_ENDPOINT", ENDPOINT)
    provider = lakebase({"user": SECRET})
    with pytest.raises(AuthError) as info:
        provider.connect_kwargs()
    assert SECRET not in str(info.value)
    assert info.value.__cause__ is None


def test_repr_never_contains_token(client, monkeypatch):
    monkeypatch.setenv("LAKEBASE_ENDPOINT", ENDPOINT)
    provider = lakebase({"user": SECRET})
    provider.connect_kwargs()
    text = repr(provider)
    assert SECRET not in text
    assert "auth='user'" in text
    assert ENDPOINT in text
