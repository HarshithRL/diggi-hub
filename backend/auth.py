"""Request-scoped Databricks identity for Hub and Profile.

Callers receive display_name and email. The access token is not returned.
"""

import hashlib
import threading

from platform_databricks import (
    AuthError,
    execution_mode,
    fetch_identity,
    read_forwarded_token,
    require_local_profile,
)

_lock = threading.Lock()
_local_identity = None
_app_identities = {}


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

    with _lock:
        cached = _local_identity
    if cached is None:
        cached = fetch_identity(mode="local", profile=require_local_profile())
        with _lock:
            _local_identity = cached
    return dict(cached)
