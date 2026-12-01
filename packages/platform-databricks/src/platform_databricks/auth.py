"""Choose local CLI auth or Databricks App user auth.

The access token is an input. This module does not log it or return it.
"""

import os


FORWARDED_ACCESS_TOKEN_HEADER = "x-forwarded-access-token"
APP_RUNTIME_ENV = "DATABRICKS_APP_PORT"
PROFILE_ENV = "DATABRICKS_CONFIG_PROFILE"
HOST_ENV = "DATABRICKS_HOST"


class AuthError(Exception):
    """Identity could not be resolved. The message is safe to show in the UI."""


class AccessDenied(AuthError):
    """Databricks refused the identity (no grant, or the token lacks a scope). Safe to show in the UI."""


def read_forwarded_token(headers):
    """Return the Apps on-behalf-of token, or None when the header is absent."""
    if headers is None:
        return None
    raw = headers.get(FORWARDED_ACCESS_TOKEN_HEADER)
    if not raw:
        raw = headers.get("X-Forwarded-Access-Token")
    token = str(raw).strip() if raw else ""
    return token or None


def execution_mode(forwarded_token):
    """`databricks_app` when a user token or the App runtime is present, else `local`."""
    if forwarded_token:
        return "databricks_app"
    if (os.environ.get(APP_RUNTIME_ENV) or "").strip():
        return "databricks_app"
    return "local"


def require_local_profile():
    """CLI profile name from DATABRICKS_CONFIG_PROFILE."""
    profile = (os.environ.get(PROFILE_ENV) or "").strip()
    if not profile:
        raise AuthError(
            "Local Databricks authentication is not configured. "
            "Set DATABRICKS_CONFIG_PROFILE to a CLI profile."
        )
    return profile


AUTH_HELP = 'auth must be {"user": <forwarded token>} or {"app": "sp"}.'


def parse_auth(auth):
    """Return ("user", token) or ("app", None). Any other shape raises AuthError without echoing it."""
    if not isinstance(auth, dict) or len(auth) != 1:
        raise AuthError(AUTH_HELP)
    ((kind, value),) = auth.items()
    if kind == "app" and value == "sp":
        return "app", None
    if kind == "user" and isinstance(value, str) and value.strip():
        return "user", value.strip()
    raise AuthError(AUTH_HELP)


def require_app_host():
    """Workspace URL injected into a Databricks App."""
    host = (os.environ.get(HOST_ENV) or "").strip()
    if not host:
        raise AuthError("Databricks App is missing DATABRICKS_HOST.")
    return host
