"""Sanity: platform_models imports cleanly and works with platform_databricks auth.

platform_models owns the model factory and its request-scoped user token.
platform_databricks owns reading the forwarded header and deciding the mode.
These tests check that the two packages fit together without a backend import.
"""

import platform_models
from platform_models.auth import (
    FORWARDED_TOKEN_HEADER,
    current_user_token,
    forwarded_user_token,
)

import platform_databricks
from platform_databricks import (
    FORWARDED_ACCESS_TOKEN_HEADER,
    execution_mode,
    read_forwarded_token,
)


def test_platform_models_imports_and_exports():
    assert "ModelFactory" in platform_models.__all__
    assert "ForwardedTokenMiddleware" in platform_models.__all__


def test_platform_databricks_auth_is_importable():
    assert "read_forwarded_token" in platform_databricks.__all__
    assert "execution_mode" in platform_databricks.__all__


def test_forwarded_header_names_agree():
    # Both packages must read the same Databricks Apps header.
    assert FORWARDED_TOKEN_HEADER == FORWARDED_ACCESS_TOKEN_HEADER


def test_read_forwarded_token_from_header_dict():
    headers = {FORWARDED_ACCESS_TOKEN_HEADER: "  tok-123  "}
    assert read_forwarded_token(headers) == "tok-123"


def test_read_forwarded_token_missing_is_none():
    assert read_forwarded_token({}) is None


def test_databricks_token_feeds_models_request_context():
    # Token read by platform_databricks, then placed in platform_models'
    # request-scoped context. It must be visible inside and cleared after.
    token = read_forwarded_token({FORWARDED_ACCESS_TOKEN_HEADER: "user-token"})
    assert current_user_token() is None
    with forwarded_user_token(token):
        assert current_user_token() == "user-token"
    assert current_user_token() is None


def test_execution_mode_with_user_token_is_databricks_app():
    assert execution_mode("user-token") == "databricks_app"
