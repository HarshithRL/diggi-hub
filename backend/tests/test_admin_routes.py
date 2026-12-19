"""Admin API routes — gated by profile.yml admin_emails."""

import pytest

from config import reset_cache


@pytest.fixture()
def admin_client(monkeypatch):
    reset_cache()
    monkeypatch.delenv("DATABRICKS_APP_PORT", raising=False)
    monkeypatch.setenv("DATABRICKS_CONFIG_PROFILE", "diggibyte")

    import app as flask_app

    def fake_identity(request):
        return {"display_name": "Harshith Raghunath", "email": "harshith.r@diggibyte.com"}

    monkeypatch.setattr(flask_app, "identity_from_request", fake_identity)

    import routes.admin as admin_routes

    monkeypatch.setattr(admin_routes, "identity_from_request", fake_identity)

    # Avoid real DB for the gate test: stub require path pieces after auth.
    fake_user = {
        "id": "00000000-0000-0000-0000-000000000001",
        "email": "harshith.r@diggibyte.com",
        "name": "Harshith Raghunath",
        "role": "admin",
        "is_active": True,
    }
    monkeypatch.setattr(admin_routes, "get_or_create_user", lambda **kwargs: fake_user)

    snap = {
        "users": [{
            "id": fake_user["id"],
            "email": fake_user["email"],
            "name": fake_user["name"],
            "role": "admin",
            "is_active": True,
            "is_admin": True,
            "modules": ["M01"],
            "module_models": {"M01": ["claude-sonnet-5.5"]},
        }],
        "modules": [{"id": "M01", "name": "Aladdin", "type": "chat_agent", "is_active": True}],
        "models": [{"id": "claude-sonnet-5.5", "name": "Claude Sonnet 5.5", "model_type": "llm", "is_active": True}],
        "connectors": [{"id": "C01", "name": "Databricks", "type": "default", "is_active": True}],
        "module_models": {"M01": ["claude-sonnet-5.5"]},
        "admin_emails": ["harshith.r@diggibyte.com"],
    }

    import db.admin as admin_store

    monkeypatch.setattr(admin_store, "access_snapshot", lambda: snap)

    flask_app.app.config["TESTING"] = True
    with flask_app.app.test_client() as test_client:
        yield test_client
    reset_cache()


@pytest.fixture()
def member_client(monkeypatch):
    reset_cache()
    monkeypatch.delenv("DATABRICKS_APP_PORT", raising=False)

    import app as flask_app
    import routes.admin as admin_routes

    def fake_identity(request):
        return {"display_name": "Member", "email": "member@example.com"}

    monkeypatch.setattr(flask_app, "identity_from_request", fake_identity)
    monkeypatch.setattr(admin_routes, "identity_from_request", fake_identity)

    flask_app.app.config["TESTING"] = True
    with flask_app.app.test_client() as test_client:
        yield test_client
    reset_cache()


def test_admin_users_ok_for_admin_email(admin_client):
    res = admin_client.get("/api/admin/users")
    assert res.status_code == 200
    body = res.get_json()
    assert body["me"] == "00000000-0000-0000-0000-000000000001"
    assert body["modules"][0]["id"] == "M01"
    assert "claude-sonnet-5.5" in body["module_models"]["M01"]


def test_admin_users_hidden_for_non_admin(member_client):
    res = member_client.get("/api/admin/users")
    assert res.status_code == 404
