"""Connection providers.

A provider is any object with `connect_kwargs() -> dict`. The pool calls it for every new
connection, so providers may return rotating credentials. `LocalProvider` is the built-in one.
This module never imports other platform packages.
"""

import os
from typing import Protocol, runtime_checkable

from platform_database.errors import DatabaseConfigError


@runtime_checkable
class ConnectionProvider(Protocol):
    def connect_kwargs(self) -> dict: ...


class LocalProvider:
    """Fixed connection values, typically from PG* environment variables."""

    def __init__(self, *, host, port, dbname, user, password, sslmode="prefer"):
        self._kwargs = {
            "host": host,
            "port": port,
            "dbname": dbname,
            "user": user,
            "password": password,
            "sslmode": sslmode,
        }

    def connect_kwargs(self):
        return dict(self._kwargs)

    def __repr__(self):
        # Never include the password.
        return (
            f"LocalProvider(host={self._kwargs['host']!r}, port={self._kwargs['port']!r}, "
            f"dbname={self._kwargs['dbname']!r}, user={self._kwargs['user']!r})"
        )


def local_provider(*, host=None, port=None, dbname=None, user=None, password=None, sslmode=None):
    """Build a LocalProvider. Arguments win over PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD
    and PGSSLMODE.

    Defaults: host `localhost`, port 5432, sslmode `prefer`. `dbname` and `user` are required.
    Use sslmode `require` (or stricter) for a hosted server.
    An empty password is allowed (for local trust authentication).
    """
    host = host or os.environ.get("PGHOST") or "localhost"
    raw_port = port if port is not None else (os.environ.get("PGPORT") or "5432")
    try:
        port = int(raw_port)
    except (TypeError, ValueError):
        raise DatabaseConfigError("PGPORT must be an integer.") from None

    dbname = dbname or os.environ.get("PGDATABASE") or ""
    user = user or os.environ.get("PGUSER") or ""
    if not dbname:
        raise DatabaseConfigError("Set PGDATABASE or pass dbname.")
    if not user:
        raise DatabaseConfigError("Set PGUSER or pass user.")
    if password is None:
        password = os.environ.get("PGPASSWORD") or ""
    sslmode = sslmode or os.environ.get("PGSSLMODE") or "prefer"

    return LocalProvider(
        host=host, port=port, dbname=dbname, user=user, password=password, sslmode=sslmode
    )
