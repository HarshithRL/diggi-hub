"""Databricks connector unit tests (no network)."""

import pytest

from config import load_databricks_connector, reset_cache
from connectors.databricks.connector import (
    BadRequest,
    CategoryNotFound,
    DatabricksConnector,
)
from platform_databricks import Asset, AssetPage, AssetPermissionError


@pytest.fixture(autouse=True)
def _clear():
    reset_cache()
    yield
    reset_cache()


@pytest.fixture
def config():
    return load_databricks_connector()


def test_overview_tree_new_ia(monkeypatch, config):
    monkeypatch.setattr(
        "connectors.databricks.connector.get_workspace_details",
        lambda auth: {
            "status": "ok",
            "host": "https://example.cloud.databricks.com",
            "name": "example",
            "email": "u@x.com",
        },
    )
    conn = DatabricksConnector({"app": "sp"}, config=config)
    overview = conn.get_overview()
    assert overview["connector"] == "databricks"
    assets = overview["assets"]
    assert assets["order"] == ["catalog", "ai_stack", "workforce"]
    assert assets["catalog"]["discoverable"] is True
    assert assets["catalog"]["children"]["order"] == ["schemas"]
    assert assets["catalog"]["children"]["schemas"]["parent_fields"] == ["catalog_name"]
    schema_children = assets["catalog"]["children"]["schemas"]["children"]
    assert schema_children["order"] == [
        "functions",
        "tables",
        "volumes",
        "models",
        "metric_views",
    ]
    assert schema_children["tables"]["parent_fields"] == ["catalog_name", "schema_name"]
    assert schema_children["functions"]["parent_fields"] == ["catalog_name", "schema_name"]
    assert schema_children["metric_views"]["parent_fields"] == ["catalog_name", "schema_name"]
    assert assets["ai_stack"]["discoverable"] is False
    assert assets["ai_stack"]["children"]["genie"]["filter"] == "owner_or_can_use"
    assert assets["workforce"]["children"]["workspace"]["filter"] == "current_user"
    assert "pipelines_jobs" in assets["workforce"]["children"]


def test_get_assets_group_only_rejected(config):
    conn = DatabricksConnector({"app": "sp"}, config=config)
    with pytest.raises(BadRequest, match="not discoverable"):
        conn.get_assets("ai_stack")


def test_get_assets_unknown_category(config):
    conn = DatabricksConnector({"app": "sp"}, config=config)
    with pytest.raises(CategoryNotFound):
        conn.get_assets("dashboards")


def test_get_assets_requires_parent(config):
    conn = DatabricksConnector({"app": "sp"}, config=config)
    with pytest.raises(BadRequest, match="catalog_name"):
        conn.get_assets("schemas")
    with pytest.raises(BadRequest, match="schema_name"):
        conn.get_assets("tables", parent={"catalog_name": "main"})
    with pytest.raises(BadRequest, match="schema_name"):
        conn.get_assets("functions", parent={"catalog_name": "main"})


def test_get_assets_ok(monkeypatch, config):
    import connectors.databricks.connector as mod

    monkeypatch.setitem(
        mod.DISCOVERY,
        "catalogs",
        lambda auth, **kwargs: AssetPage(
            items=[Asset(id="main", name="main", type="catalog", metadata={"owner": "u@x.com"})],
        ),
    )
    monkeypatch.setattr(
        "connectors.databricks.connector.get_workspace_details",
        lambda auth: {"email": "u@x.com", "status": "ok"},
    )
    conn = DatabricksConnector({"app": "sp"}, config=config)
    out = conn.get_assets("catalog")
    entry = out["assets"]["catalog"]
    assert entry["status"] == "ok"
    assert entry["items"][0]["name"] == "main"


def test_get_assets_empty(monkeypatch, config):
    import connectors.databricks.connector as mod

    monkeypatch.setitem(
        mod.DISCOVERY,
        "workspace",
        lambda auth, **kwargs: AssetPage(items=[], next_page_token=None),
    )
    monkeypatch.setattr(
        "connectors.databricks.connector.get_workspace_details",
        lambda auth: {"email": "u@x.com", "status": "ok"},
    )
    conn = DatabricksConnector({"app": "sp"}, config=config)
    out = conn.get_assets("workspace")
    assert out["assets"]["workspace"]["status"] == "empty"


def test_workspace_forwards_optional_folder_path(monkeypatch, config):
    import connectors.databricks.connector as mod

    captured = {}

    def fake_workspace(auth, **kwargs):
        captured.update(kwargs)
        return AssetPage(
            items=[
                Asset(
                    id="/Users/u@x.com/proj",
                    name="proj",
                    type="folder",
                    metadata={"owner": "u@x.com", "user_scoped": True},
                )
            ]
        )

    monkeypatch.setitem(mod.DISCOVERY, "workspace", fake_workspace)
    monkeypatch.setattr(
        "connectors.databricks.connector.get_workspace_details",
        lambda auth: {"email": "u@x.com", "status": "ok"},
    )
    conn = DatabricksConnector({"app": "sp"}, config=config)
    out = conn.get_assets("workspace", parent={"folder_path": "/Users/u@x.com/proj"})
    assert captured.get("folder_path") == "/Users/u@x.com/proj"
    assert out["assets"]["workspace"]["status"] == "ok"


def test_get_assets_forbidden(monkeypatch, config):
    import connectors.databricks.connector as mod

    def boom(auth, **kwargs):
        raise AssetPermissionError("denied")

    monkeypatch.setitem(mod.DISCOVERY, "genie_spaces", boom)
    monkeypatch.setattr(
        "connectors.databricks.connector.get_workspace_details",
        lambda auth: {"email": "u@x.com", "status": "ok"},
    )
    conn = DatabricksConnector({"app": "sp"}, config=config)
    out = conn.get_assets("genie")
    assert out["assets"]["genie"]["status"] == "forbidden"


def test_pipelines_jobs_registered(monkeypatch, config):
    import connectors.databricks.connector as mod

    monkeypatch.setitem(
        mod.DISCOVERY,
        "pipelines_jobs",
        lambda auth, **kwargs: AssetPage(
            items=[
                Asset(id="j1", name="job", type="job", metadata={"owner": "u@x.com"}),
            ]
        ),
    )
    monkeypatch.setattr(
        "connectors.databricks.connector.get_workspace_details",
        lambda auth: {"email": "u@x.com", "status": "ok"},
    )
    conn = DatabricksConnector({"app": "sp"}, config=config)
    out = conn.get_assets("pipelines_jobs")
    assert out["assets"]["pipelines_jobs"]["status"] == "ok"
    assert out["assets"]["pipelines_jobs"]["items"][0]["metadata"]["permission"] == "owner"
