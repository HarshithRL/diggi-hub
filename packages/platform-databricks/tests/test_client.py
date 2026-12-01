"""Client builder tests. The SDK is replaced by a recorder. No network."""

import pytest

import platform_databricks.client as cl
from platform_databricks import AuthError

SECRET = "dapi-secret-token"


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for name in ("DATABRICKS_APP_PORT", "DATABRICKS_HOST", "DATABRICKS_CONFIG_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    cl.clear_client_cache()
    yield
    cl.clear_client_cache()


@pytest.fixture
def built(monkeypatch):
    calls = []

    def recorder(*args, **kwargs):
        calls.append((args, kwargs))
        return object()

    monkeypatch.setattr(cl, "WorkspaceClient", recorder)
    return calls


def test_app_token_client_uses_pat_auth(built, monkeypatch):
    monkeypatch.setenv("DATABRICKS_HOST", "https://ws.example.com")

    cl.workspace_client(mode="databricks_app", token=SECRET)

    # Apps also inject service principal credentials; pat stops the SDK refusing to choose.
    assert built == [((), {"host": "https://ws.example.com", "token": SECRET, "auth_type": "pat"})]


def test_app_token_client_requires_token(built, monkeypatch):
    monkeypatch.setenv("DATABRICKS_HOST", "https://ws.example.com")
    with pytest.raises(AuthError):
        cl.workspace_client(mode="databricks_app", token=None)
    assert built == []


def test_local_client_uses_profile(built):
    cl.workspace_client(mode="local", profile="dev")
    assert built == [((), {"profile": "dev"})]


def test_client_for_user_uses_forwarded_token_with_pat(built, monkeypatch):
    monkeypatch.setenv("DATABRICKS_HOST", "https://ws.example.com")

    cl.client_for("user", SECRET)

    assert built == [((), {"host": "https://ws.example.com", "token": SECRET, "auth_type": "pat"})]


def test_client_for_app_on_app_uses_injected_identity(built, monkeypatch):
    monkeypatch.setenv("DATABRICKS_APP_PORT", "8000")

    cl.client_for("app", None)

    assert built == [((), {})]


def test_client_for_app_locally_uses_cli_profile(built, monkeypatch):
    monkeypatch.setenv("DATABRICKS_CONFIG_PROFILE", "dev")

    cl.client_for("app", None)

    assert built == [((), {"profile": "dev"})]


# --- Reuse. Building a client costs about 2 s with a CLI profile (a token lookup) and a new
# HTTP session otherwise, so one client is kept per identity instead of one per query.


def test_client_for_reuses_the_client_for_the_same_identity(built, monkeypatch):
    monkeypatch.setenv("DATABRICKS_CONFIG_PROFILE", "dev")

    first = cl.client_for("app", None)
    second = cl.client_for("app", None)

    assert first is second
    assert len(built) == 1


def test_client_for_keeps_one_client_per_user_token(built, monkeypatch):
    monkeypatch.setenv("DATABRICKS_HOST", "https://ws.example.com")

    alice = cl.client_for("user", "token-alice")
    bob = cl.client_for("user", "token-bob")

    assert alice is not bob
    assert cl.client_for("user", "token-alice") is alice
    assert len(built) == 2


def test_client_for_rebuilds_after_the_ttl(built, monkeypatch):
    monkeypatch.setenv("DATABRICKS_CONFIG_PROFILE", "dev")
    clock = [1000.0]
    monkeypatch.setattr(cl, "_now", lambda: clock[0])

    first = cl.client_for("app", None)
    clock[0] += cl.CLIENT_TTL_SECONDS + 1
    second = cl.client_for("app", None)

    assert first is not second
    assert len(built) == 2


def test_client_cache_is_bounded(built, monkeypatch):
    monkeypatch.setenv("DATABRICKS_HOST", "https://ws.example.com")
    monkeypatch.setattr(cl, "MAX_CLIENTS", 2)

    oldest = cl.client_for("user", "t1")
    cl.client_for("user", "t2")
    cl.client_for("user", "t3")

    assert cl.client_for("user", "t1") is not oldest  # evicted, so rebuilt
    assert len(built) == 4


def test_client_cache_never_holds_the_raw_token(built, monkeypatch):
    monkeypatch.setenv("DATABRICKS_HOST", "https://ws.example.com")

    cl.client_for("user", SECRET)

    assert SECRET not in repr(list(cl._clients))


def test_client_for_does_not_cache_a_failed_build(built, monkeypatch):
    with pytest.raises(AuthError):
        cl.client_for("app", None)  # no profile set
    monkeypatch.setenv("DATABRICKS_CONFIG_PROFILE", "dev")

    cl.client_for("app", None)

    assert built == [((), {"profile": "dev"})]
