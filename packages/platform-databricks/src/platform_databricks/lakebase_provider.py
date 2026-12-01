"""Lakebase (Postgres Autoscaling) connection provider.

`lakebase(auth)` returns a provider with `connect_kwargs()`. platform_database calls it for
every new connection, so the OAuth token is re-minted before it expires.

`auth` is one of:
  {"user": <forwarded token>}   the signed-in user (primary; Postgres sees their identity)
  {"app": "sp"}                 the App's service principal (no user; startup and background work)

No token, password or header value is ever logged, returned by repr, or put in an error message.
"""

import os
import threading
import time
from datetime import datetime

from platform_databricks.auth import AuthError, execution_mode, parse_auth
from platform_databricks.client import client_for as _client_for

ENDPOINT_ENV = "LAKEBASE_ENDPOINT"
HOST_ENV = "PGHOST"
DATABASE_ENV = "PGDATABASE"
PORT_ENV = "PGPORT"
USER_ENV = "PGUSER"
DEFAULT_DATABASE = "databricks_postgres"
DEFAULT_PORT = 5432

# Lakebase tokens last one hour. Re-mint this long before expiry.
REFRESH_MARGIN_SECONDS = 120
# Used only when the SDK returns no expiry time.
ASSUMED_LIFETIME_SECONDS = 55 * 60

# Module-level clock so tests can control expiry.
_clock = time.time


class LakebaseConfigError(Exception):
    """Lakebase settings are missing or invalid. Safe to show."""


def _expiry_epoch(expire_time, now):
    if isinstance(expire_time, datetime):
        return expire_time.timestamp()
    if isinstance(expire_time, (int, float)):
        return float(expire_time)
    if isinstance(expire_time, str):
        try:
            return datetime.fromisoformat(expire_time.replace("Z", "+00:00")).timestamp()
        except ValueError:
            pass
    return now + ASSUMED_LIFETIME_SECONDS


class _Credentials:
    """Caches one OAuth token per endpoint and re-mints it near expiry."""

    def __init__(self, client, endpoint):
        self._client = client
        self._endpoint = endpoint
        self._lock = threading.Lock()
        self._token = None
        self._expires_at = 0.0

    def token(self):
        with self._lock:
            now = _clock()
            if self._token is None or now >= self._expires_at - REFRESH_MARGIN_SECONDS:
                try:
                    cred = self._client.postgres.generate_database_credential(endpoint=self._endpoint)
                except Exception:
                    # Do not chain the SDK error: it may echo request details.
                    raise AuthError(
                        "Could not get a Lakebase credential for this identity. "
                        "Check the endpoint and that a Postgres role exists for it."
                    ) from None
                if not cred.token:
                    raise AuthError("Lakebase returned no credential for this identity.")
                self._token = cred.token
                self._expires_at = _expiry_epoch(getattr(cred, "expire_time", None), now)
            return self._token


class LakebaseProvider:
    def __init__(self, *, kind, client, endpoint, host, dbname, port):
        self._kind = kind
        self._client = client
        self._endpoint = endpoint
        self._host = host
        self._dbname = dbname
        self._port = port
        self._creds = _Credentials(client, endpoint)
        self._username = None
        self._lock = threading.Lock()

    def __repr__(self):
        return (
            f"LakebaseProvider(auth={self._kind!r}, endpoint={self._endpoint!r}, "
            f"dbname={self._dbname!r}, port={self._port!r})"
        )

    def _resolve_host(self):
        if self._host:
            return self._host
        with self._lock:
            if not self._host:
                endpoint = self._client.postgres.get_endpoint(name=self._endpoint)
                host = getattr(getattr(endpoint.status, "hosts", None), "host", None)
                if not host:
                    raise LakebaseConfigError("The Lakebase endpoint has no host yet. Is it running?")
                self._host = host
            return self._host

    def _resolve_username(self):
        with self._lock:
            if self._username is None:
                if self._kind == "app" and execution_mode(None) == "databricks_app":
                    user = (os.environ.get(USER_ENV) or "").strip()
                    if not user:
                        raise LakebaseConfigError("PGUSER is not set on the Databricks App.")
                else:
                    user = self._client.current_user.me().user_name
                self._username = user
            return self._username

    def connect_kwargs(self):
        return {
            "host": self._resolve_host(),
            "port": self._port,
            "dbname": self._dbname,
            "user": self._resolve_username(),
            "password": self._creds.token(),
            "sslmode": "require",
        }


def lakebase(auth, *, endpoint=None, host=None, database=None, port=None):
    """Return a Lakebase connection provider for `auth`.

    endpoint: projects/<p>/branches/<b>/endpoints/<e>. Defaults to LAKEBASE_ENDPOINT.
    host:     defaults to PGHOST, else looked up from the endpoint on first connect.
    database: defaults to PGDATABASE, else `databricks_postgres`.
    port:     defaults to PGPORT, else 5432.
    """
    kind, token = parse_auth(auth)

    endpoint = (endpoint or os.environ.get(ENDPOINT_ENV) or "").strip()
    if not endpoint:
        raise LakebaseConfigError(
            "Set LAKEBASE_ENDPOINT or pass endpoint=projects/<p>/branches/<b>/endpoints/<e>."
        )

    raw_port = port if port is not None else (os.environ.get(PORT_ENV) or DEFAULT_PORT)
    try:
        port = int(raw_port)
    except (TypeError, ValueError):
        raise LakebaseConfigError("PGPORT must be an integer.") from None

    return LakebaseProvider(
        kind=kind,
        client=_client_for(kind, token),
        endpoint=endpoint,
        host=(host or os.environ.get(HOST_ENV) or "").strip() or None,
        dbname=database or os.environ.get(DATABASE_ENV) or DEFAULT_DATABASE,
        port=port,
    )
