"""Load and cache backend/config/*.yml. Fail fast on missing keys."""

from __future__ import annotations

import os
from pathlib import Path

import yaml

from platform_databricks.auth import HOST_ENV, PROFILE_ENV

CONFIG_DIR = Path(__file__).resolve().parent

# Active workspace key: DIGGI_WORKSPACE=dev|hak (overrides workspace.yml `active`).
WORKSPACE_ENV = "DIGGI_WORKSPACE"

_CACHE: dict[str, dict] = {}


class ConfigError(Exception):
    """YAML config is missing or incomplete. Safe to show in logs / 500 messages."""


def reset_cache() -> None:
    """Clear loaded configs (tests)."""
    _CACHE.clear()


def _read_yaml(name: str) -> dict:
    path = CONFIG_DIR / name
    if not path.is_file():
        raise ConfigError(f"Missing config file: {path}")
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ConfigError(f"Invalid YAML in {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError(f"{path} must be a mapping at the top level.")
    return raw


def _require(data: dict, *keys: str, file: str) -> None:
    cur: object = data
    path = []
    for key in keys:
        path.append(key)
        if not isinstance(cur, dict) or key not in cur:
            raise ConfigError(f"{file}: missing required key '{'.'.join(path)}'")
        cur = cur[key]


def load_app() -> dict:
    if "app" in _CACHE:
        return _CACHE["app"]
    data = _read_yaml("app.yml")
    _require(data, "host", file="app.yml")
    _require(data, "port", file="app.yml")
    _require(data, "environment", file="app.yml")
    port = data["port"]
    if not isinstance(port, int) or port < 1:
        raise ConfigError("app.yml: port must be a positive integer.")
    _CACHE["app"] = data
    return data


def load_auth() -> dict:
    if "auth" in _CACHE:
        return _CACHE["auth"]
    data = _read_yaml("auth.yml")
    _require(data, "app", "forwarded_token_header", file="auth.yml")
    header = str(data["app"]["forwarded_token_header"] or "").strip()
    if not header:
        raise ConfigError("auth.yml: app.forwarded_token_header must be a non-empty string.")
    _CACHE["auth"] = data
    return data


def load_workspace() -> dict:
    """Load workspace.yml: active key + workspaces map (host, cli_profile, enabled)."""
    if "workspace" in _CACHE:
        return _CACHE["workspace"]
    data = _read_yaml("workspace.yml")
    _require(data, "active", file="workspace.yml")
    _require(data, "workspaces", file="workspace.yml")
    active = str(data["active"] or "").strip().lower()
    if not active:
        raise ConfigError("workspace.yml: active must be a non-empty string.")
    workspaces = data["workspaces"]
    if not isinstance(workspaces, dict) or not workspaces:
        raise ConfigError("workspace.yml: workspaces must be a non-empty mapping.")
    for key, entry in workspaces.items():
        if not isinstance(entry, dict):
            raise ConfigError(f"workspace.yml: workspaces.{key} must be a mapping.")
        for field in ("host", "cli_profile", "enabled"):
            if field not in entry:
                raise ConfigError(f"workspace.yml: workspaces.{key} missing '{field}'.")
        host = str(entry["host"] or "").strip()
        profile = str(entry["cli_profile"] or "").strip()
        if not host:
            raise ConfigError(f"workspace.yml: workspaces.{key}.host must be non-empty.")
        if not profile:
            raise ConfigError(
                f"workspace.yml: workspaces.{key}.cli_profile must be non-empty."
            )
        if not isinstance(entry["enabled"], bool):
            raise ConfigError(f"workspace.yml: workspaces.{key}.enabled must be a boolean.")
    if active not in workspaces:
        choices = ", ".join(sorted(workspaces))
        raise ConfigError(
            f"workspace.yml: active '{active}' is not defined (choices: {choices})."
        )
    data["active"] = active
    _CACHE["workspace"] = data
    return data


def resolve_active_workspace() -> tuple[str, dict]:
    """Return (key, entry) for the active workspace.

    ``DIGGI_WORKSPACE`` overrides workspace.yml ``active``. The chosen entry
    must exist and have ``enabled: true``.
    """
    cfg = load_workspace()
    workspaces = cfg["workspaces"]
    key = (os.environ.get(WORKSPACE_ENV) or "").strip().lower() or cfg["active"]
    if key not in workspaces:
        choices = ", ".join(sorted(workspaces))
        raise ConfigError(
            f"Unknown workspace '{key}' (set {WORKSPACE_ENV} or workspace.yml "
            f"active; choices: {choices})."
        )
    entry = workspaces[key]
    if not entry["enabled"]:
        raise ConfigError(f"Workspace '{key}' is disabled in workspace.yml.")
    return key, entry


def load_profile() -> dict:
    if "profile" in _CACHE:
        return _CACHE["profile"]
    data = _read_yaml("profile.yml")
    for key in (
        "account",
        "admin_emails",
        "preferences",
        "modules_grant",
        "modules_catalog",
        "connectors",
        "memory",
        "usage",
        "avatar",
    ):
        _require(data, key, file="profile.yml")
    _require(data, "preferences", "theme", file="profile.yml")
    _require(data, "preferences", "default_model", file="profile.yml")
    _require(data, "preferences", "models", file="profile.yml")
    _require(data, "avatar", "max_bytes", file="profile.yml")
    _require(data, "avatar", "allowed_types", file="profile.yml")
    max_bytes = data["avatar"]["max_bytes"]
    if not isinstance(max_bytes, int) or max_bytes < 1:
        raise ConfigError("profile.yml: avatar.max_bytes must be a positive integer.")
    types = data["avatar"]["allowed_types"]
    if not isinstance(types, list) or not types:
        raise ConfigError("profile.yml: avatar.allowed_types must be a non-empty list.")
    _CACHE["profile"] = data
    return data


def load_database() -> dict:
    if "database" in _CACHE:
        return _CACHE["database"]
    data = _read_yaml("database.yml")
    _require(data, "default_backend", file="database.yml")
    _require(data, "schema", file="database.yml")
    _require(data, "identity_issuer", file="database.yml")
    backend = str(data["default_backend"]).strip().lower()
    if backend not in ("local", "postgres", "lakebase"):
        raise ConfigError("database.yml: default_backend must be local, postgres, or lakebase.")
    schema = str(data["schema"]).strip()
    if not schema:
        raise ConfigError("database.yml: schema must be a non-empty string.")
    issuer = str(data["identity_issuer"]).strip()
    if not issuer:
        raise ConfigError("database.yml: identity_issuer must be a non-empty string.")
    _CACHE["database"] = data
    return data


def _load_registry(name: str, key: str, required_fields: tuple[str, ...]) -> dict:
    cache_key = name
    if cache_key in _CACHE:
        return _CACHE[cache_key]
    file = f"{name}.yml"
    data = _read_yaml(file)
    if data.get("schema_version") != 1:
        raise ConfigError(f"{file}: schema_version must be 1.")
    rows = data.get(key)
    if not isinstance(rows, list) or not rows:
        raise ConfigError(f"{file}: '{key}' must be a non-empty list.")
    seen: set[str] = set()
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ConfigError(f"{file}: {key}[{i}] must be a mapping.")
        for field in required_fields:
            if field not in row:
                raise ConfigError(f"{file}: {key}[{i}] missing '{field}'.")
        row_id = str(row["id"]).strip()
        if not row_id:
            raise ConfigError(f"{file}: {key}[{i}] id must be non-empty.")
        if row_id in seen:
            raise ConfigError(f"{file}: duplicate id '{row_id}'.")
        seen.add(row_id)
    _CACHE[cache_key] = data
    return data


def load_modules() -> dict:
    return _load_registry("modules", "modules", ("id", "name", "type", "is_active"))


def load_models() -> dict:
    return _load_registry(
        "models",
        "models",
        ("id", "name", "model_type", "publisher", "is_active"),
    )


def load_connectors_registry() -> dict:
    return _load_registry("connectors", "connectors", ("id", "name", "type", "is_active"))


KNOWN_DISCOVERY_KEYS = frozenset(
    {
        "catalogs",
        "schemas",
        "tables",
        "functions",
        "volumes",
        "models",
        "metric_views",
        "genie_spaces",
        "ai_search",
        "agents",
        "workspace",
        "pipelines_jobs",
    }
)
ALLOWED_PARENT_FIELDS = frozenset({"catalog_name", "schema_name", "folder_path"})
ALLOWED_FILTERS = frozenset(
    {
        "owner_or_can_use",
        "owner_or_can_run",
        "current_user",
    }
)


def _validate_connector_node(node: dict, *, file: str, seen: set[str], path: str) -> None:
    if not isinstance(node, dict):
        raise ConfigError(f"{file}: category at '{path}' must be a mapping.")
    key = node.get("key")
    if not isinstance(key, str) or not key.strip():
        raise ConfigError(f"{file}: category at '{path}' requires a non-empty 'key'.")
    key = key.strip()
    if key in seen:
        raise ConfigError(f"{file}: duplicate category key '{key}'.")
    seen.add(key)
    label = node.get("label")
    if not isinstance(label, str) or not label.strip():
        raise ConfigError(f"{file}: category '{key}' requires a non-empty 'label'.")
    enabled = node.get("enabled", True)
    if not isinstance(enabled, bool):
        raise ConfigError(f"{file}: category '{key}' enabled must be a boolean.")
    discovery = node.get("discovery")
    if discovery is not None:
        if not isinstance(discovery, str) or discovery not in KNOWN_DISCOVERY_KEYS:
            raise ConfigError(
                f"{file}: category '{key}' has unknown discovery '{discovery}'."
            )
    filt = node.get("filter")
    if filt is not None:
        if not isinstance(filt, str) or filt not in ALLOWED_FILTERS:
            raise ConfigError(f"{file}: category '{key}' has unknown filter '{filt}'.")
    parent_fields = node.get("parent_fields")
    if parent_fields is not None:
        if not isinstance(parent_fields, list) or not parent_fields:
            raise ConfigError(f"{file}: category '{key}' parent_fields must be a non-empty list.")
        for field in parent_fields:
            if field not in ALLOWED_PARENT_FIELDS:
                raise ConfigError(
                    f"{file}: category '{key}' has invalid parent_field '{field}'."
                )
    children = node.get("children")
    if children is not None:
        if not isinstance(children, list):
            raise ConfigError(f"{file}: category '{key}' children must be a list.")
        for i, child in enumerate(children):
            _validate_connector_node(child, file=file, seen=seen, path=f"{path}/{key}[{i}]")


def load_databricks_connector() -> dict:
    """Load and validate connectors/databricks_connector.yml (cached, immutable reuse)."""
    cache_key = "databricks_connector"
    if cache_key in _CACHE:
        return _CACHE[cache_key]
    file = "connectors/databricks_connector.yml"
    data = _read_yaml(file)
    if data.get("connector") != "databricks":
        raise ConfigError(f"{file}: connector must be 'databricks'.")
    if not isinstance(data.get("label"), str) or not str(data["label"]).strip():
        raise ConfigError(f"{file}: label must be a non-empty string.")
    if not isinstance(data.get("workspace_details"), bool):
        raise ConfigError(f"{file}: workspace_details must be a boolean.")
    categories = data.get("categories")
    if not isinstance(categories, list) or not categories:
        raise ConfigError(f"{file}: categories must be a non-empty list.")
    seen: set[str] = set()
    for i, node in enumerate(categories):
        _validate_connector_node(node, file=file, seen=seen, path=f"categories[{i}]")
    _CACHE[cache_key] = data
    return data


def apply_local_auth_defaults() -> str | None:
    """Fill DATABRICKS_CONFIG_PROFILE / DATABRICKS_HOST from workspace.yml if unset.

    Resolves the active workspace (``DIGGI_WORKSPACE`` or ``active``). Each env
    var is set only when missing — never overwritten. Skipped under Databricks
    Apps (``DATABRICKS_APP_PORT``), where the platform injects host and tokens.
    """
    from platform_databricks.auth import APP_RUNTIME_ENV

    if (os.environ.get(APP_RUNTIME_ENV) or "").strip():
        return (os.environ.get(PROFILE_ENV) or "").strip() or None

    # Typo from older sessions / docs; ~/.databrickscfg uses diggi-hak (hyphen).
    if (os.environ.get(PROFILE_ENV) or "").strip() == "diggi_hak":
        os.environ[PROFILE_ENV] = "diggi-hak"

    existing_profile = (os.environ.get(PROFILE_ENV) or "").strip()
    existing_host = (os.environ.get(HOST_ENV) or "").strip()
    if existing_profile and existing_host:
        return existing_profile

    _key, entry = resolve_active_workspace()
    profile = str(entry["cli_profile"]).strip()
    host = str(entry["host"]).strip().rstrip("/")
    if not existing_profile:
        os.environ[PROFILE_ENV] = profile
    if not existing_host:
        os.environ[HOST_ENV] = host
    return (os.environ.get(PROFILE_ENV) or "").strip() or profile
