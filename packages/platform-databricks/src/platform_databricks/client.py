"""Build a WorkspaceClient for the selected auth mode.

`client_for` keeps one client per identity and reuses it. Building a client is not free: with a
CLI profile it runs a token lookup (about 2 s), and every new client opens a new HTTP session.
Pages fire many statements per request, so building one per statement was the main source of
dashboard latency. Cache keys hold a hash of a user token, never the token itself.
"""

import hashlib
import os
import threading
import time
from collections import OrderedDict

from databricks.sdk import WorkspaceClient

from platform_databricks.auth import (
    HOST_ENV,
    PROFILE_ENV,
    AuthError,
    execution_mode,
    require_app_host,
    require_local_profile,
)

# Forwarded user tokens are short-lived, so a client is rebuilt at least this often. A refreshed
# token is a new key, so it gets its own client; old ones age out of the bounded cache.
CLIENT_TTL_SECONDS = 15 * 60
MAX_CLIENTS = 64

_lock = threading.Lock()
_clients: "OrderedDict[tuple, tuple[float, WorkspaceClient]]" = OrderedDict()


def _now():
    return time.monotonic()


def clear_client_cache():
    """Drop every cached client (tests, or after a config change)."""
    with _lock:
        _clients.clear()


def workspace_client(*, mode, profile=None, token=None):
    """Local CLI profile, or the App user token plus DATABRICKS_HOST."""
    if mode == "databricks_app":
        if not token:
            raise AuthError("Databricks App request is missing the forwarded user token.")
        # Apps also inject service principal credentials. pat tells the SDK to use the token alone.
        return WorkspaceClient(host=require_app_host(), token=token, auth_type="pat")
    if not profile:
        raise AuthError(
            "Local Databricks authentication is not configured. "
            "Set DATABRICKS_CONFIG_PROFILE to a CLI profile."
        )
    return WorkspaceClient(profile=profile)


def _build(kind, token):
    if kind == "user":
        return workspace_client(mode="databricks_app", token=token)
    if execution_mode(None) == "databricks_app":
        return WorkspaceClient()  # App service principal, injected by the platform
    return workspace_client(mode="local", profile=require_local_profile())


def _key(kind, token):
    host = (os.environ.get(HOST_ENV) or "").strip()
    if kind == "user":
        digest = hashlib.sha256((token or "").encode("utf-8")).hexdigest()
        return ("user", host, digest)
    profile = (os.environ.get(PROFILE_ENV) or "").strip()
    return ("app", execution_mode(None), host, profile)


def client_for(kind, token):
    """Client for a parse_auth() result: the signed-in user's token, or the app's service principal.

    The same identity gets the same client for CLIENT_TTL_SECONDS. A failed build is not cached.
    """
    key = _key(kind, token)
    now = _now()
    with _lock:
        hit = _clients.get(key)
        if hit and now - hit[0] < CLIENT_TTL_SECONDS:
            _clients.move_to_end(key)
            return hit[1]
    client = _build(kind, token)
    with _lock:
        _clients[key] = (now, client)
        _clients.move_to_end(key)
        while len(_clients) > MAX_CLIENTS:
            _clients.popitem(last=False)
    return client
