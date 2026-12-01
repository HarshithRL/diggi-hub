"""Public factory functions. Use as:

    from platform_database import database
    db = database.postgres(database.local())
"""

from platform_database.errors import DatabaseConfigError
from platform_database.pool import Database
from platform_database.providers import local_provider


def local(*, host=None, port=None, dbname=None, user=None, password=None, sslmode=None):
    """Fixed-credential provider (local or hosted Postgres). Arguments win over PG* env vars."""
    return local_provider(
        host=host, port=port, dbname=dbname, user=user, password=password, sslmode=sslmode
    )


def postgres(
    provider,
    *,
    pooled=True,
    min_size=1,
    max_size=5,
    max_lifetime=1800.0,
    connect_timeout=10.0,
):
    """Return a Database that uses `provider` for credentials.

    `max_lifetime` defaults to 30 minutes, below the 1-hour life of Lakebase tokens.
    Use `pooled=False` for per-user providers.
    """
    if not callable(getattr(provider, "connect_kwargs", None)):
        raise DatabaseConfigError("provider must have a connect_kwargs() method")
    if min_size < 0 or max_size < 1 or max_size < min_size:
        raise DatabaseConfigError("pool sizes must satisfy 0 <= min_size <= max_size and max_size >= 1")
    if max_lifetime <= 0 or connect_timeout <= 0:
        raise DatabaseConfigError("max_lifetime and connect_timeout must be positive")
    return Database(
        provider,
        pooled=pooled,
        min_size=min_size,
        max_size=max_size,
        max_lifetime=max_lifetime,
        connect_timeout=connect_timeout,
    )
