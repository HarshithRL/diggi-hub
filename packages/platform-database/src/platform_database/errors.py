"""Errors raised by platform_database. Messages are safe to show: no passwords, tokens or DSNs."""


class DatabaseError(Exception):
    """A database operation failed."""


class DatabaseConfigError(DatabaseError):
    """Configuration is missing or invalid."""
