import pytest

from platform_databricks.auth import (
    AuthError,
    execution_mode,
    read_forwarded_token,
    require_app_host,
    require_local_profile,
)


def test_read_forwarded_token_lowercase_header():
    headers = {"x-forwarded-access-token": "tok"}
    assert read_forwarded_token(headers) == "tok"


def test_read_forwarded_token_mixed_case_header():
    headers = {"X-Forwarded-Access-Token": "tok"}
    assert read_forwarded_token(headers) == "tok"


def test_read_forwarded_token_blank_value():
    assert read_forwarded_token({"x-forwarded-access-token": "  "}) is None
    assert read_forwarded_token({"x-forwarded-access-token": ""}) is None


def test_read_forwarded_token_none_headers():
    assert read_forwarded_token(None) is None


def test_execution_mode_with_token():
    assert execution_mode("tok") == "databricks_app"


def test_execution_mode_with_app_port(monkeypatch):
    monkeypatch.setenv("DATABRICKS_APP_PORT", "8000")
    assert execution_mode(None) == "databricks_app"


def test_execution_mode_local(monkeypatch):
    monkeypatch.delenv("DATABRICKS_APP_PORT", raising=False)
    assert execution_mode(None) == "local"
    assert execution_mode("") == "local"


def test_require_local_profile_empty(monkeypatch):
    monkeypatch.delenv("DATABRICKS_CONFIG_PROFILE", raising=False)
    with pytest.raises(AuthError):
        require_local_profile()


def test_require_app_host_empty(monkeypatch):
    monkeypatch.delenv("DATABRICKS_HOST", raising=False)
    with pytest.raises(AuthError):
        require_app_host()
