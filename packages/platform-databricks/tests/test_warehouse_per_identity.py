"""Warehouse per identity: the signed-in user's warehouse for user auth, the app's warehouse for app auth."""

import pytest

import platform_databricks.metric_query as mv
from platform_databricks import AuthError

APP_WAREHOUSE = "69ada62b2fb9b9e2"
USER_WAREHOUSE = "2563df2508c84430"


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    monkeypatch.delenv(mv.WAREHOUSE_ENV, raising=False)
    monkeypatch.delenv(mv.USER_WAREHOUSE_ENV, raising=False)


def test_user_auth_uses_the_user_warehouse(monkeypatch):
    monkeypatch.setenv(mv.WAREHOUSE_ENV, APP_WAREHOUSE)
    monkeypatch.setenv(mv.USER_WAREHOUSE_ENV, USER_WAREHOUSE)
    assert mv.warehouse_id_for({"user": "tok"}) == USER_WAREHOUSE


def test_app_auth_always_uses_the_app_warehouse(monkeypatch):
    monkeypatch.setenv(mv.WAREHOUSE_ENV, APP_WAREHOUSE)
    monkeypatch.setenv(mv.USER_WAREHOUSE_ENV, USER_WAREHOUSE)
    assert mv.warehouse_id_for({"app": "sp"}) == APP_WAREHOUSE


def test_user_auth_falls_back_to_the_app_warehouse_when_no_user_warehouse(monkeypatch):
    monkeypatch.setenv(mv.WAREHOUSE_ENV, APP_WAREHOUSE)
    assert mv.warehouse_id_for({"user": "tok"}) == APP_WAREHOUSE


def test_blank_user_warehouse_counts_as_unset(monkeypatch):
    monkeypatch.setenv(mv.WAREHOUSE_ENV, APP_WAREHOUSE)
    monkeypatch.setenv(mv.USER_WAREHOUSE_ENV, "   ")
    assert mv.warehouse_id_for({"user": "tok"}) == APP_WAREHOUSE


def test_no_warehouse_configured_gives_empty_string():
    assert mv.warehouse_id_for({"app": "sp"}) == ""


def test_bad_auth_shape_raises_auth_error(monkeypatch):
    monkeypatch.setenv(mv.WAREHOUSE_ENV, APP_WAREHOUSE)
    with pytest.raises(AuthError):
        mv.warehouse_id_for({"bogus": 1})
