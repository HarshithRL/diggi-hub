"""agent_server settings, read from the environment once at startup."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass

_SCHEMA_RE = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


class ConfigError(Exception):
    """A setting is missing or malformed. The message is safe to log."""


@dataclass(frozen=True)
class Settings:
    backend_url: str  # Flask backend, reached over loopback by the tools
    db_schema: str  # Postgres schema for conversations and checkpoints
    max_turns: int = 3  # live chat turns at once; each holds one Flask proxy thread
    tool_timeout_s: float = 45.0
    slow_tool_timeout_s: float = 110.0  # tools that wait on a model call (scrap AI projects)
    turn_budget_s: float = 150.0
    keepalive_s: float = 15.0
    recursion_limit: int = 40


def _number(name: str, default, cast):
    raw = (os.environ.get(name) or "").strip()
    if not raw:
        return default
    try:
        return cast(raw)
    except ValueError:
        raise ConfigError(f"{name} must be a number.") from None


def load_settings() -> Settings:
    port = (os.environ.get("DATABRICKS_APP_PORT") or "").strip() or "5000"
    backend_url = (os.environ.get("AGENT_BACKEND_URL") or f"http://127.0.0.1:{port}").strip().rstrip("/")
    schema = (os.environ.get("AGENT_DB_SCHEMA") or "ds_agent").strip()
    if not _SCHEMA_RE.match(schema):
        raise ConfigError("AGENT_DB_SCHEMA must be a lower-case Postgres identifier.")
    return Settings(
        backend_url=backend_url,
        db_schema=schema,
        max_turns=_number("AGENT_MAX_TURNS", 3, int),
        tool_timeout_s=_number("AGENT_TOOL_TIMEOUT_S", 45.0, float),
        slow_tool_timeout_s=_number("AGENT_SLOW_TOOL_TIMEOUT_S", 110.0, float),
        turn_budget_s=_number("AGENT_TURN_BUDGET_S", 150.0, float),
        keepalive_s=_number("AGENT_KEEPALIVE_S", 15.0, float),
    )
