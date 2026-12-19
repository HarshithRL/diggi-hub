"""Flask Databricks connector routes."""

import pytest

from config import reset_cache


@pytest.fixture()
def client(monkeypatch):
    reset_cache()
    monkeypatch.delenv("DATABRICKS_APP_PORT", raising=False)
    monkeypatch.setenv("DATABRICKS_CONFIG_PROFILE", "diggibyte")

    import app as flask_app

    def fake_identity(request):
        return {"display_name": "Harshith Raghunath", "email": "harshith.r@diggibyte.com"}

    def fake_auth(request):
        return {"app": "sp"}

    monkeypatch.setattr(flask_app, "identity_from_request", fake_identity)
    monkeypatch.setattr("routes.connectors.identity_from_request", fake_identity)
    monkeypatch.setattr("routes.connectors.auth_for_databricks", fake_auth)

    monkeypatch.setattr(
        "connectors.databricks.connector.get_workspace_details",
        lambda auth: {
            "status": "ok",
            "host": "https://example.cloud.databricks.com",
            "name": "example",
            "workspace_id": "1",
            "cloud_provider": "Azure",
            "authentication": "Databricks user identity",
            "signed_in_user": "harshith.r@diggibyte.com",
            "email": "harshith.r@diggibyte.com",
        },
    )

    from platform_databricks import Asset, AssetPage
    import connectors.databricks.connector as conn_mod

    monkeypatch.setitem(
        conn_mod.DISCOVERY,
        "catalogs",
        lambda auth, **kwargs: AssetPage(
            items=[Asset(id="main", name="main", type="catalog", metadata={"owner": "u"})],
        ),
    )

    flask_app.app.config["TESTING"] = True
    with flask_app.app.test_client() as test_client:
        yield test_client
    reset_cache()


@pytest.fixture()
def anon_client(monkeypatch):
    reset_cache()
    from auth import AuthError
    import app as flask_app

    def boom(request):
        raise AuthError("not signed in")

    monkeypatch.setattr("routes.connectors.identity_from_request", boom)
    flask_app.app.config["TESTING"] = True
    with flask_app.app.test_client() as test_client:
        yield test_client
    reset_cache()


def test_overview_requires_auth(anon_client):
    res = anon_client.get("/api/connectors/databricks")
    assert res.status_code == 401


def test_overview_ok(client):
    res = client.get("/api/connectors/databricks")
    assert res.status_code == 200
    body = res.get_json()
    assert body["connector"] == "databricks"
    assert body["workspace"]["status"] == "ok"
    assert body["assets"]["order"] == ["catalog", "ai_stack", "workforce"]
    assert body["assets"]["catalog"]["status"] == "not_loaded"
    assert body["assets"]["ai_stack"]["children"]["genie"]["status"] == "not_loaded"


def test_assets_ok(client):
    res = client.get("/api/connectors/databricks/assets/catalog")
    assert res.status_code == 200
    body = res.get_json()
    entry = body["assets"]["catalog"]
    assert entry["status"] == "ok"
    assert entry["items"][0]["name"] == "main"


def test_assets_unknown_category(client):
    res = client.get("/api/connectors/databricks/assets/does_not_exist")
    assert res.status_code == 404


def test_assets_missing_parent(client):
    res = client.get("/api/connectors/databricks/assets/schemas")
    assert res.status_code == 400
    res = client.get("/api/connectors/databricks/assets/functions?catalog_name=main")
    assert res.status_code == 400


def test_workspace_accepts_folder_path(client, monkeypatch):
    from platform_databricks import Asset, AssetPage
    import connectors.databricks.connector as conn_mod

    captured = {}

    def fake_workspace(auth, **kwargs):
        captured.update(kwargs)
        return AssetPage(
            items=[
                Asset(
                    id="/Users/u/proj/nb",
                    name="nb",
                    type="notebook",
                    metadata={"owner": "u", "user_scoped": True},
                )
            ]
        )

    monkeypatch.setitem(conn_mod.DISCOVERY, "workspace", fake_workspace)
    res = client.get(
        "/api/connectors/databricks/assets/workspace?folder_path=/Users/u/proj"
    )
    assert res.status_code == 200
    assert captured.get("folder_path") == "/Users/u/proj"
