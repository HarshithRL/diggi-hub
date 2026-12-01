"""Database handle: a pooled or per-call connection that asks the provider for credentials.

Pooled: one psycopg pool per Database, created on first use. Every new physical connection
calls `provider.connect_kwargs()`, so rotated passwords and refreshed tokens take effect.

Unpooled: a fresh connection per `connection()` call, closed afterwards. Use this for
per-user providers so one user's connection is never reused by another.

Query errors (psycopg.Error) propagate unchanged. Connection errors are reported as
DatabaseError without the underlying message, which could contain host details.
"""

import threading
from contextlib import contextmanager

import psycopg
from psycopg_pool import ConnectionPool, PoolTimeout

from platform_database.errors import DatabaseError


class _ProviderConnection(psycopg.Connection):
    """psycopg connection whose credentials come from a provider on every connect."""

    @classmethod
    def connect(cls, conninfo="", *, _provider=None, **kwargs):
        if _provider is None:
            raise DatabaseError("internal error: connection has no provider")
        creds = _provider.connect_kwargs()
        return super().connect(conninfo, **{**kwargs, **creds})


class Database:
    def __init__(
        self,
        provider,
        *,
        pooled=True,
        min_size=1,
        max_size=5,
        max_lifetime=1800.0,
        connect_timeout=10.0,
    ):
        self._provider = provider
        self._pooled = pooled
        self._min_size = min_size
        self._max_size = max_size
        self._max_lifetime = max_lifetime
        self._connect_timeout = connect_timeout
        self._pool = None
        self._closed = False
        self._lock = threading.Lock()

    def __repr__(self):
        mode = "pooled" if self._pooled else "unpooled"
        return f"Database({mode}, provider={self._provider!r})"

    def _get_pool(self):
        with self._lock:
            if self._closed:
                raise DatabaseError("database is closed")
            if self._pool is None:
                pool = ConnectionPool(
                    conninfo="",
                    kwargs={"_provider": self._provider},
                    connection_class=_ProviderConnection,
                    min_size=self._min_size,
                    max_size=self._max_size,
                    max_lifetime=self._max_lifetime,
                    timeout=self._connect_timeout,
                    check=ConnectionPool.check_connection,
                    open=False,
                )
                try:
                    pool.open(wait=True, timeout=self._connect_timeout)
                except PoolTimeout:
                    pool.close()
                    raise DatabaseError(
                        "could not open database connections: the database may be unreachable "
                        "or credentials may be invalid"
                    ) from None
                self._pool = pool
            return self._pool

    @contextmanager
    def connection(self):
        """Yield a connection. Commits on clean exit, rolls back if the block raises."""
        if self._pooled:
            pool = self._get_pool()
            try:
                with pool.connection(timeout=self._connect_timeout) as conn:
                    yield conn
            except PoolTimeout:
                raise DatabaseError("timed out waiting for a database connection") from None
            return

        conn = _ProviderConnection.connect(_provider=self._provider)
        try:
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

    def check(self):
        """Run `select 1`. Raises DatabaseError when the database cannot be reached."""
        try:
            with self.connection() as conn:
                conn.execute("select 1").fetchone()
        except psycopg.OperationalError:
            raise DatabaseError("database health check failed") from None

    def close(self):
        """Close the pool. Safe to call more than once."""
        with self._lock:
            self._closed = True
            pool, self._pool = self._pool, None
        if pool is not None:
            pool.close()
