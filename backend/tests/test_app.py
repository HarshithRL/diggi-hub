"""Flask /api/me and /api/modules slice."""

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

    monkeypatch.setattr(flask_app, "identity_from_request", fake_identity)
    monkeypatch.setattr(
        flask_app,
        "_ensure_user",
        lambda identity: {
            "id": "00000000-0000-0000-0000-000000000001",
            "email": "harshith.r@diggibyte.com",
            "has_profile_image": False,
        },
    )
    flask_app._STATE["preferred_mode"] = "dark"
    flask_app._STATE["preferred_model"] = "haiku"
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

    monkeypatch.setattr(flask_app, "identity_from_request", boom)
    flask_app.app.config["TESTING"] = True
    with flask_app.app.test_client() as test_client:
        yield test_client
    reset_cache()


def test_me_requires_identity(anon_client):
    res = anon_client.get("/api/me")
    assert res.status_code == 401
    assert "error" in res.get_json()


def test_ensure_user_falls_back_when_database_is_unconfigured(monkeypatch):
    from platform_database import DatabaseConfigError
    import app as flask_app

    def boom(**kwargs):
        raise DatabaseConfigError("Set DB_BACKEND=lakebase (or postgres) on the Databricks App.")

    monkeypatch.setattr(flask_app, "get_or_create_user", boom)
    user = flask_app._ensure_user(
        {"email": "harshith.r@diggibyte.com", "display_name": "Harshith"}
    )
    assert user["email"] == "harshith.r@diggibyte.com"
    assert user["has_profile_image"] is False
    assert user["id"] == "harshith.r@diggibyte.com"


def test_me_returns_profile_fields(client):
    res = client.get("/api/me")
    assert res.status_code == 200
    body = res.get_json()
    assert body["email"] == "harshith.r@diggibyte.com"
    assert body["display_name"] == "Harshith Raghunath"
    assert body["hub"] is True
    assert body["is_admin"] is True
    assert body["preferred_mode"] == "dark"
    slugs = {m["slug"] for m in body["modules"]}
    assert "aladdin" in slugs
    assert "aladdin-v2" in slugs
    assert "retail-ai" in slugs


def test_modules_returns_yaml_catalog(client):
    res = client.get("/api/modules")
    assert res.status_code == 200
    body = res.get_json()
    assert body["greeting"].startswith("Hey")
    assert "All" in body["categories"]
    ids = {m["id"] for m in body["modules"]}
    assert ids == {"aladdin", "aladdin-v2", "retail-ai"}


def test_modules_search(client):
    res = client.get("/api/modules?q=scrap")
    assert res.status_code == 200
    body = res.get_json()
    assert [m["id"] for m in body["modules"]] == ["aladdin-v2"]


def test_preferences_update(client):
    res = client.put("/api/me/preferences", json={"preferred_mode": "light", "preferred_model": "haiku"})
    assert res.status_code == 200
    assert res.get_json()["preferred_mode"] == "light"
    me = client.get("/api/me").get_json()
    assert me["preferred_mode"] == "light"


def test_usage_and_memory(client):
    assert client.get("/api/me/usage").status_code == 200
    mem = client.get("/api/me/memory").get_json()
    assert "enabled" in mem
    assert isinstance(mem["items"], list)
