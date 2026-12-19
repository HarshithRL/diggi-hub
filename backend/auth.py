"""Request-scoped Databricks identity for Hub and Profile.

Callers receive display_name and email. The access token is not returned.
Use ``auth_for_databricks`` when a product helper needs an OBO / CLI auth dict.
"""

from __future__ import annotations

import hashlib
import threading

from config import apply_local_auth_defaults
from platform_databricks import (
    AuthError,
    execution_mode,
    fetch_identity,
    read_forwarded_token,
    require_local_profile,
)

_lock = threading.Lock()
_local_identity = None
_app_identities: dict[str, dict] = {}


def identity_from_request(request):
    """Resolve the current user from the App header or the local CLI profile."""
    global _local_identity
    token = read_forwarded_token(request.headers)
    mode = execution_mode(token)
    if mode == "databricks_app":
        if not token:
            raise AuthError("Databricks App request is missing the forwarded user token.")
        key = hashlib.sha256(token.encode("utf-8")).hexdigest()
        with _lock:
            cached = _app_identities.get(key)
        if cached is None:
            cached = fetch_identity(mode=mode, token=token)
            with _lock:
                _app_identities[key] = cached
        return dict(cached)

    apply_local_auth_defaults()
    with _lock:
        cached = _local_identity
    if cached is None:
        cached = fetch_identity(mode="local", profile=require_local_profile())
        with _lock:
            _local_identity = cached
    return dict(cached)


def reset_identity_cache() -> None:
    """Clear cached identities (tests)."""
    global _local_identity
    with _lock:
        _local_identity = None
        _app_identities.clear()


def auth_for_databricks(request) -> dict:
    """Build a platform_databricks auth dict for this request.

    App mode requires the forwarded user token (OBO). Local mode uses the CLI
    profile via ``{"app": "sp"}`` — same pattern as jobs/volumes. Never returns
    the token to callers outside this dict for package use.
    """
    token = read_forwarded_token(request.headers)
    mode = execution_mode(token)
    if mode == "databricks_app":
        if not token:
            raise AuthError("Databricks App request is missing the forwarded user token.")
        return {"user": token}
    apply_local_auth_defaults()
    require_local_profile()
    return {"app": "sp"}


__all__ = [
    "AuthError",
    "auth_for_databricks",
    "identity_from_request",
    "reset_identity_cache",
]
