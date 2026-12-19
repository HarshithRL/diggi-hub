"""Load agent YAML configs and resolve paths relative to ``agent_server/``."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

AGENT_SERVER_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = AGENT_SERVER_ROOT / "core" / "config" / "aladdin_agent.yml"
RETAIL_CONFIG_PATH = AGENT_SERVER_ROOT / "core" / "config" / "retail_agent.yml"

_CONFIG_CACHE: dict[str, dict[str, Any]] = {}


def _load_yaml(config_path: Path) -> dict[str, Any]:
    key = str(config_path.resolve())
    cached = _CONFIG_CACHE.get(key)
    if cached is not None:
        return cached
    with config_path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    if not isinstance(data, dict):
        raise ValueError(f"expected mapping in {config_path}, got {type(data).__name__}")
    _CONFIG_CACHE[key] = data
    return data


def load_aladdin_config(path: str | Path | None = None) -> dict[str, Any]:
    return _load_yaml(Path(path) if path else DEFAULT_CONFIG_PATH)


def load_retail_config(path: str | Path | None = None) -> dict[str, Any]:
    return _load_yaml(Path(path) if path else RETAIL_CONFIG_PATH)


def clear_config_cache() -> None:
    """Drop cached YAML (tests / hot-reload)."""
    _CONFIG_CACHE.clear()


def resolve_under_agent_server(relative: str | Path) -> Path:
    """Resolve a config-relative path against ``agent_server/``."""
    p = Path(relative)
    if p.is_absolute():
        return p
    return (AGENT_SERVER_ROOT / p).resolve()


def load_prompt_text(cfg: dict[str, Any] | None = None) -> str:
    cfg = cfg or load_aladdin_config()
    prompt_rel = cfg.get("agent", {}).get("system_prompt")
    if not prompt_rel:
        raise ValueError("agent.system_prompt missing from agent config")
    path = resolve_under_agent_server(prompt_rel)
    return path.read_text(encoding="utf-8").strip()
