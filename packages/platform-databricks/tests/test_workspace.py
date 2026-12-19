"""Workspace details tests with a fake WorkspaceClient. No network."""

from types import SimpleNamespace

import platform_databricks.workspace as workspace
from platform_databricks import get_workspace_details


class FakeCurrentUser:
    def me(self):
        return SimpleNamespace(
            user_name="harshith.r@diggibyte.com",
            display_name="Harshith Raghunath",
            emails=[SimpleNamespace(value="harshith.r@diggibyte.com", primary=True)],
            groups=[
                SimpleNamespace(display="admins", value="1"),
                SimpleNamespace(display="users", value="2"),
                {"display": "Data Science group", "value": "3"},
            ],
        )


class FakeClient:
    def __init__(self):
        self.current_user = FakeCurrentUser()
        self.config = SimpleNamespace(host="https://dbc-abc.cloud.databricks.com")

    def get_workspace_id(self):
        return 1234567890


def test_get_workspace_details(monkeypatch):
    monkeypatch.setattr(workspace, "client_for", lambda kind, token: FakeClient())
    monkeypatch.setenv("DATABRICKS_HOST", "https://dbc-abc.cloud.databricks.com")
    out = get_workspace_details({"app": "sp"})
    assert out["status"] == "ok"
    assert out["host"] == "https://dbc-abc.cloud.databricks.com"
    assert out["workspace_id"] == "1234567890"
    assert out["email"] == "harshith.r@diggibyte.com"
    assert out["cloud_provider"] == "AWS"
    assert [g["name"] for g in out["groups"]] == [
        "admins",
        "Data Science group",
        "users",
    ]
