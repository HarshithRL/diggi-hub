"""backend.auth identity resolution."""

import pytest

from auth import AuthError, auth_for_databricks, identity_from_request, reset_identity_cache
from config import reset_cache
from platform_databricks.auth import PROFILE_ENV


class _Req:
    def __init__(self, headers=None):
        self.headers = headers or {}


@pytest.fixture(autouse=True)
def _reset(monkeypatch):
    reset_identity_cache()
    reset_cache()
    monkeypatch.delenv("DATABRICKS_APP_PORT", raising=False)
    yield
    reset_identity_cache()
    reset_cache()


def test_local_identity_uses_cli_profile(monkeypatch):
    monkeypatch.delenv(PROFILE_ENV, raising=False)
    monkeypatch.delenv("DATABRICKS_HOST", raising=False)
    monkeypatch.delenv("DIGGI_WORKSPACE", raising=False)
    calls = {}

    def fake_fetch(*, mode, profile=None, token=None):
        calls["mode"] = mode
        calls["profile"] = profile
        calls["token"] = token
        return {"display_name": "Local User", "email": "local@example.com"}

    monkeypatch.setattr("auth.fetch_identity", fake_fetch)
    identity = identity_from_request(_Req())
    assert identity == {"display_name": "Local User", "email": "local@example.com"}
    assert calls["mode"] == "local"
    assert calls["profile"] == "diggi-hak"
    assert calls["token"] is None


def test_app_identity_requires_token(monkeypatch):
    monkeypatch.setenv("DATABRICKS_APP_PORT", "8000")
    with pytest.raises(AuthError, match="forwarded user token"):
        identity_from_request(_Req())


def test_app_identity_uses_forwarded_token(monkeypatch):
    monkeypatch.setenv("DATABRICKS_APP_PORT", "8000")
    calls = {}

    def fake_fetch(*, mode, profile=None, token=None):
        calls["mode"] = mode
        calls["token"] = token
        return {"display_name": "App User", "email": "app@example.com"}

    monkeypatch.setattr("auth.fetch_identity", fake_fetch)
    identity = identity_from_request(_Req({"x-forwarded-access-token": "user-tok"}))
    assert identity["email"] == "app@example.com"
    assert calls["mode"] == "databricks_app"
    assert calls["token"] == "user-tok"


def test_local_identity_is_cached(monkeypatch):
    monkeypatch.setenv(PROFILE_ENV, "diggibyte")
    count = {"n": 0}

    def fake_fetch(*, mode, profile=None, token=None):
        count["n"] += 1
        return {"display_name": "Cached", "email": "cached@example.com"}

    monkeypatch.setattr("auth.fetch_identity", fake_fetch)
    identity_from_request(_Req())
    identity_from_request(_Req())
    assert count["n"] == 1


def test_auth_for_databricks_local(monkeypatch):
    monkeypatch.setenv(PROFILE_ENV, "diggibyte")
    auth = auth_for_databricks(_Req())
    assert auth == {"app": "sp"}


def test_auth_for_databricks_app_requires_token(monkeypatch):
    monkeypatch.setenv("DATABRICKS_APP_PORT", "8000")
    with pytest.raises(AuthError, match="forwarded user token"):
        auth_for_databricks(_Req())


def test_auth_for_databricks_app_user_token(monkeypatch):
    monkeypatch.setenv("DATABRICKS_APP_PORT", "8000")
    auth = auth_for_databricks(_Req({"x-forwarded-access-token": "user-tok"}))
    assert auth == {"user": "user-tok"}
