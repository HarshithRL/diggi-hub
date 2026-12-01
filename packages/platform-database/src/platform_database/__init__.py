"""Postgres connections for Etex apps.

Local Postgres is built in. Other providers (for example Lakebase from platform_databricks)
are passed in by the caller. This package never imports Databricks code.
"""

from platform_database import database
from platform_database.errors import DatabaseConfigError, DatabaseError
from platform_database.pool import Database
from platform_database.providers import ConnectionProvider, LocalProvider

__all__ = [
    "ConnectionProvider",
    "Database",
    "DatabaseConfigError",
    "DatabaseError",
    "LocalProvider",
    "database",
]
