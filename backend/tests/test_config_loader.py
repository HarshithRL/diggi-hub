"""YAML config loader."""

import os

import pytest

from config import (
    WORKSPACE_ENV,
    ConfigError,
    apply_local_auth_defaults,
    load_app,
    load_auth,
    load_databricks_connector,
    load_profile,
    load_workspace,
    resolve_active_workspace,
    reset_cache,
)
from platform_databricks.auth import HOST_ENV, PROFILE_ENV

DEV_HOST = "https://adb-7488500312027058.18.azuredatabricks.net"
HAK_HOST = "https://diggibyte.databricks.com"


@pytest.fixture(autouse=True)
def _clear_config_cache():
    reset_cache()
    yield
    reset_cache()


def test_load_app_has_port_5000():
    app = load_app()
    assert app["port"] == 5000
    assert app["host"]
    assert app["environment"]


def test_load_auth_app_header():
    auth = load_auth()
    assert auth["app"]["forwarded_token_header"] == "x-forwarded-access-token"


def test_load_workspace_has_dev_and_hak():
    cfg = load_workspace()
    assert cfg["active"] == "hak"
    assert set(cfg["workspaces"]) >= {"dev", "hak"}
    assert cfg["workspaces"]["dev"]["cli_profile"] == "diggi-dev"
    assert cfg["workspaces"]["dev"]["host"] == DEV_HOST
    assert cfg["workspaces"]["dev"]["enabled"] is True
    assert cfg["workspaces"]["hak"]["cli_profile"] == "diggi-hak"
    assert cfg["workspaces"]["hak"]["host"] == HAK_HOST
    assert cfg["workspaces"]["hak"]["enabled"] is True


def test_resolve_active_workspace_default(monkeypatch):
    monkeypatch.delenv(WORKSPACE_ENV, raising=False)
    key, entry = resolve_active_workspace()
    assert key == "hak"
    assert entry["cli_profile"] == "diggi-hak"


def test_resolve_active_workspace_hak_env(monkeypatch):
    monkeypatch.setenv(WORKSPACE_ENV, "hak")
    key, entry = resolve_active_workspace()
    assert key == "hak"
    assert entry["cli_profile"] == "diggi-hak"
    assert entry["host"] == HAK_HOST


def test_resolve_active_workspace_unknown(monkeypatch):
    monkeypatch.setenv(WORKSPACE_ENV, "prod")
    with pytest.raises(ConfigError, match="Unknown workspace"):
        resolve_active_workspace()


def test_resolve_active_workspace_disabled(monkeypatch, tmp_path):
    import config.loader as loader

    (tmp_path / "workspace.yml").write_text(
        """
active: offline
workspaces:
  offline:
    host: https://example.databricks.com
    cli_profile: offline
    enabled: false
""",
        encoding="utf-8",
    )
    monkeypatch.setattr(loader, "CONFIG_DIR", tmp_path)
    monkeypatch.delenv(WORKSPACE_ENV, raising=False)
    reset_cache()
    with pytest.raises(ConfigError, match="disabled"):
        resolve_active_workspace()


def test_load_profile_has_modules():
    profile = load_profile()
    assert profile["preferences"]["default_model"]
    assert profile["modules_grant"]
    assert profile["modules_catalog"]
    grant_slugs = {m["slug"] for m in profile["modules_grant"]}
    catalog_ids = {m["id"] for m in profile["modules_catalog"]}
    assert grant_slugs <= catalog_ids


def test_apply_local_auth_defaults_sets_profile_and_host(monkeypatch):
    monkeypatch.delenv(PROFILE_ENV, raising=False)
    monkeypatch.delenv(HOST_ENV, raising=False)
    monkeypatch.delenv(WORKSPACE_ENV, raising=False)
    profile = apply_local_auth_defaults()
    assert profile == "diggi-hak"
    assert os.environ[PROFILE_ENV] == "diggi-hak"
    assert os.environ[HOST_ENV] == HAK_HOST


def test_apply_local_auth_defaults_dev(monkeypatch):
    monkeypatch.delenv(PROFILE_ENV, raising=False)
    monkeypatch.delenv(HOST_ENV, raising=False)
    monkeypatch.setenv(WORKSPACE_ENV, "dev")
    profile = apply_local_auth_defaults()
    assert profile == "diggi-dev"
    assert os.environ[PROFILE_ENV] == "diggi-dev"
    assert os.environ[HOST_ENV] == DEV_HOST


def test_apply_local_auth_defaults_keeps_existing(monkeypatch):
    monkeypatch.setenv(PROFILE_ENV, "custom-profile")
    monkeypatch.setenv(HOST_ENV, "https://custom.databricks.com")
    profile = apply_local_auth_defaults()
    assert profile == "custom-profile"
    assert os.environ[PROFILE_ENV] == "custom-profile"
    assert os.environ[HOST_ENV] == "https://custom.databricks.com"


def test_apply_local_auth_defaults_rewrites_diggi_hak_typo(monkeypatch):
    monkeypatch.setenv(PROFILE_ENV, "diggi_hak")
    monkeypatch.setenv(HOST_ENV, HAK_HOST)
    profile = apply_local_auth_defaults()
    assert profile == "diggi-hak"
    assert os.environ[PROFILE_ENV] == "diggi-hak"


def test_apply_local_auth_defaults_fills_host_without_overwriting_profile(monkeypatch):
    # Fill-if-unset: keep an explicit profile; only set missing HOST.
    monkeypatch.setenv(PROFILE_ENV, "stale-profile")
    monkeypatch.delenv(HOST_ENV, raising=False)
    monkeypatch.delenv(WORKSPACE_ENV, raising=False)
    profile = apply_local_auth_defaults()
    assert profile == "stale-profile"
    assert os.environ[PROFILE_ENV] == "stale-profile"
    assert os.environ[HOST_ENV] == HAK_HOST


def test_missing_key_raises(monkeypatch, tmp_path):
    import config.loader as loader

    bad = tmp_path / "app.yml"
    bad.write_text("environment: local\n", encoding="utf-8")
    monkeypatch.setattr(loader, "CONFIG_DIR", tmp_path)
    reset_cache()
    with pytest.raises(ConfigError, match="missing required key"):
        load_app()


def test_load_databricks_connector_valid():
    cfg = load_databricks_connector()
    assert cfg["connector"] == "databricks"
    assert cfg["workspace_details"] is True
    keys = [c["key"] for c in cfg["categories"]]
    assert keys == ["catalog", "ai_stack", "workforce"]
    ai = next(c for c in cfg["categories"] if c["key"] == "ai_stack")
    assert ai["children"][0]["filter"] == "owner_or_can_use"
    wf = next(c for c in cfg["categories"] if c["key"] == "workforce")
    assert {c["key"] for c in wf["children"]} == {"workspace", "pipelines_jobs"}
    catalog = next(c for c in cfg["categories"] if c["key"] == "catalog")
    schemas = catalog["children"][0]
    assert [c["key"] for c in schemas["children"]] == [
        "functions",
        "tables",
        "volumes",
        "models",
        "metric_views",
    ]


def test_databricks_connector_rejects_duplicate_keys(monkeypatch, tmp_path):
    import config.loader as loader

    connectors = tmp_path / "connectors"
    connectors.mkdir()
    (connectors / "databricks_connector.yml").write_text(
        """
connector: databricks
label: Databricks
workspace_details: true
categories:
  - key: genie
    label: A
    enabled: true
    discovery: genie_spaces
  - key: genie
    label: B
    enabled: true
    discovery: dashboards
""",
        encoding="utf-8",
    )
    monkeypatch.setattr(loader, "CONFIG_DIR", tmp_path)
    reset_cache()
    with pytest.raises(ConfigError, match="duplicate category key"):
        load_databricks_connector()


def test_databricks_connector_rejects_unknown_discovery(monkeypatch, tmp_path):
    import config.loader as loader

    connectors = tmp_path / "connectors"
    connectors.mkdir()
    (connectors / "databricks_connector.yml").write_text(
        """
connector: databricks
label: Databricks
workspace_details: true
categories:
  - key: weird
    label: Weird
    enabled: true
    discovery: not_a_real_discovery
""",
        encoding="utf-8",
    )
    monkeypatch.setattr(loader, "CONFIG_DIR", tmp_path)
    reset_cache()
    with pytest.raises(ConfigError, match="unknown discovery"):
        load_databricks_connector()


def test_databricks_connector_rejects_unknown_filter(monkeypatch, tmp_path):
    import config.loader as loader

    connectors = tmp_path / "connectors"
    connectors.mkdir()
    (connectors / "databricks_connector.yml").write_text(
        """
connector: databricks
label: Databricks
workspace_details: true
categories:
  - key: genie
    label: Genie
    enabled: true
    discovery: genie_spaces
    filter: not_a_filter
""",
        encoding="utf-8",
    )
    monkeypatch.setattr(loader, "CONFIG_DIR", tmp_path)
    reset_cache()
    with pytest.raises(ConfigError, match="unknown filter"):
        load_databricks_connector()
