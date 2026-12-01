"""Who is asking: the forwarded user token resolved to an email, cached by a hash of the token.

Inside the Databricks App every request must carry the user's token (Flask forwards it). Locally,
with no token, the CLI profile in DATABRICKS_CONFIG_PROFILE is the identity, like the backend.
"""

from __future__ import annotations

import asyncio
import hashlib
import threading
import time

from platform_databricks import AuthError, execution_mode, fetch_identity, require_local_profile

_TTL_S = 900
_MAX = 256
_cache: dict[str, tuple[float, dict]] = {}
_lock = threading.Lock()


def _key(token: str | None) -> str:
    return hashlib.sha256(token.encode()).hexdigest() if token else "local"


def _lookup(token: str | None) -> dict:
    mode = execution_mode(token)
    if mode == "databricks_app" and not token:
        raise AuthError("The request carried no user token. Sign in again.")
    profile = None if token else require_local_profile()
    return fetch_identity(mode=mode, profile=profile, token=token)


async def identify(token: str | None) -> dict:
    """{"email", "display_name"} for the token. Raises platform_databricks.AuthError."""
    key, now = _key(token), time.monotonic()
    with _lock:
        hit = _cache.get(key)
        if hit and hit[0] > now:
            return hit[1]
    ident = await asyncio.to_thread(_lookup, token)
    with _lock:
        if len(_cache) >= _MAX:
            _cache.pop(next(iter(_cache)))
        _cache[key] = (now + _TTL_S, ident)
    return ident


def clear_cache() -> None:
    with _lock:
        _cache.clear()
