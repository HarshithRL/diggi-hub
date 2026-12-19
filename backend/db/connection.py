"""Postgres / Lakebase connection for the DiggiHub control plane.

Backend selection is config-driven (`database.yml`) with env overrides
(`DB_BACKEND`, `HUB_DB_SCHEMA`, `LAKEBASE_ENDPOINT`, `PG*`).
"""

from __future__ import annotations

import os
import re
import threading

from config import load_database
from platform_database import DatabaseConfigError, database
from platform_databricks import execution_mode, lakebase

BACKEND_ENV = "DB_BACKEND"
LAKEBASE_ENDPOINT_ENV = "LAKEBASE_ENDPOINT"
SCHEMA_ENV = "HUB_DB_SCHEMA"
BACKENDS = ("local", "postgres", "lakebase")
HOSTED_SSLMODES = {"require", "verify-ca", "verify-full"}
LOOPBACK_HOSTS = {"", "localhost", "127.0.0.1", "::1"}
_SCHEMA_RE = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")

_db = None
_db_lock = threading.Lock()


class SchemaProvider:
    """Wraps a provider so every connection uses `schema` as its search_path."""

    def __init__(self, inner, schema: str):
        self._inner = inner
        self.schema = schema

    def connect_kwargs(self):
        return {**self._inner.connect_kwargs(), "options": f"-c search_path={self.schema}"}

    def __repr__(self):
        return f"SchemaProvider({self._inner!r}, schema={self.schema!r})"


def hub_schema() -> str:
    """Postgres schema for hub tables (Lakebase). Validated for SQL interpolation safety."""
    cfg = load_database()
    schema = (os.environ.get(SCHEMA_ENV) or cfg.get("schema") or "ds_hub").strip()
    if not _SCHEMA_RE.match(schema):
        raise DatabaseConfigError(
            f"{SCHEMA_ENV} must be lowercase letters, digits and underscores."
        )
    return schema


def identity_issuer() -> str:
    return str(load_database().get("identity_issuer") or "databricks").strip()


def lakebase_provider(**overrides):
    if not (overrides.get("endpoint") or (os.environ.get(LAKEBASE_ENDPOINT_ENV) or "").strip()):
        raise DatabaseConfigError(
            "DB_BACKEND=lakebase needs LAKEBASE_ENDPOINT "
            "(app.yaml: valueFrom the postgres resource)."
        )
    return SchemaProvider(lakebase({"app": "sp"}, **overrides), hub_schema())


def resolve_backend() -> str:
    """Pick the database backend from env / database.yml. Fails closed on Apps."""
    on_app = execution_mode(None) == "databricks_app"
    backend = (os.environ.get(BACKEND_ENV) or "").strip().lower()
    if not backend:
        if on_app:
            raise DatabaseConfigError(
                "Set DB_BACKEND=lakebase (or postgres) on the Databricks App."
            )
        backend = str(load_database().get("default_backend") or "local").strip().lower()
    if backend not in BACKENDS:
        raise DatabaseConfigError(f"DB_BACKEND must be one of: {', '.join(BACKENDS)}.")
    if backend == "local" and on_app:
        raise DatabaseConfigError("DB_BACKEND=local is not allowed on a Databricks App.")
    return backend


def _provider():
    backend = resolve_backend()
    if backend == "lakebase":
        return lakebase_provider()
    provider = database.local()
    if backend == "postgres":
        kwargs = provider.connect_kwargs()
        if kwargs["host"].strip().lower() in LOOPBACK_HOSTS:
            raise DatabaseConfigError(
                "DB_BACKEND=postgres needs PGHOST set to the hosted server."
            )
        if kwargs["sslmode"] not in HOSTED_SSLMODES:
            raise DatabaseConfigError(
                "DB_BACKEND=postgres needs PGSSLMODE=require (or verify-*)."
            )
    return provider


def check_db() -> None:
    """Fail at startup on bad database settings, before any request needs them."""
    _provider()


def get_db():
    """One Database per process, built on first use."""
    global _db
    with _db_lock:
        if _db is None:
            _db = database.postgres(_provider())
        return _db


def close_db() -> None:
    global _db
    with _db_lock:
        db, _db = _db, None
    if db is not None:
        db.close()
