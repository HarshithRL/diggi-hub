"""Admin page: who may use it, the landing rule, and the user/grant queries.

The store tests run against a throwaway schema in the local Postgres (PG* env vars, or the
start-dev.ps1 defaults) and are skipped when it isn't reachable.
"""

import os
import uuid

import psycopg
import pytest

import access
from db.init_db import POWER_USER

ADMIN_EMAIL = POWER_USER["email"]


# --- landing rule -----------------------------------------------------------

@pytest.mark.parametrize(
    "hub_access, slugs, expected, path",
    [
        (True, [], "hub", "/"),
        (True, ["aladdin"], "hub", "/"),
        (False, ["aladdin"], "aladdin", "/aladdin"),
        (False, ["aladdin", "aladdin-v2"], "hub", "/"),
        (False, [], "contact_admin", "/"),
    ],
)
def test_landing_rule(hub_access, slugs, expected, path):
    assert access.landing(hub_access, slugs) == expected
    assert access.landing_path(hub_access, slugs) == path


def test_only_the_power_user_is_admin():
    assert access.is_admin(ADMIN_EMAIL)
    assert access.is_admin(f"  {ADMIN_EMAIL.upper()} ")
    assert not access.is_admin("someone.else@etexgroup.com")
    assert not access.is_admin("")
    assert not access.is_admin(None)


# --- route guard ------------------------------------------------------------

@pytest.fixture
def app_module():
    import app as app_module
    return app_module


def _signed_in_as(monkeypatch, app_module, email, user_id=7):
    user = {"id": user_id, "email": email, "name": "Test", "hub_access": True,
            "default_module_id": None, "has_profile_image": False}
    monkeypatch.setattr(app_module, "_current_user", lambda: ({"email": email}, user, []))


@pytest.mark.parametrize(
    "method, path",
    [("get", "/api/admin/users"), ("post", "/api/admin/users"),
     ("put", "/api/admin/users/1"), ("delete", "/api/admin/users/1")],
)
def test_non_admin_gets_404_and_store_is_not_touched(monkeypatch, app_module, method, path):
    _signed_in_as(monkeypatch, app_module, "someone.else@etexgroup.com")

    def boom(*args, **kwargs):
        raise AssertionError("store must not be called for a non-admin")

    for name in ("list_users", "list_modules", "create_user", "update_user", "delete_user"):
        monkeypatch.setattr(app_module.admin_store, name, boom)

    response = getattr(app_module.app.test_client(), method)(path, json={})
    assert response.status_code == 404


def test_admin_store_errors_become_json_with_their_status(monkeypatch, app_module):
    _signed_in_as(monkeypatch, app_module, ADMIN_EMAIL)

    def exists(*args, **kwargs):
        raise app_module.admin_store.UserExists("a@b.co is already a user.")

    monkeypatch.setattr(app_module.admin_store, "create_user", exists)
    response = app_module.app.test_client().post("/api/admin/users", json={"email": "a@b.co"})
    assert response.status_code == 409
    assert response.get_json() == {"error": "a@b.co is already a user."}


def test_me_reports_admin_and_landing(monkeypatch, app_module):
    rows = [{"slug": "aladdin", "name": "Aladdin", "icon": "shopping-cart", "permission": "view"}]
    user = {"id": 3, "email": "one.module@etexgroup.com", "name": "One Module", "hub_access": False,
            "default_module_id": None, "has_profile_image": False}
    monkeypatch.setattr(app_module, "_current_user", lambda: ({"email": user["email"]}, user, rows))
    monkeypatch.setattr(app_module, "profile_payload", lambda identity: {})

    body = app_module.app.test_client().get("/api/me").get_json()
    assert body["is_admin"] is False
    assert body["landing"] == "aladdin"
    assert body["landing_path"] == "/aladdin"


# --- store against Postgres -------------------------------------------------

def _pg_settings():
    return {
        "host": os.environ.get("PGHOST", "127.0.0.1"),
        "port": int(os.environ.get("PGPORT", "5432")),
        "dbname": os.environ.get("PGDATABASE", "etex_hub"),
        "user": os.environ.get("PGUSER", "etex"),
        "password": os.environ.get("PGPASSWORD", "etex_local_dev"),
    }


@pytest.fixture
def admin_store(monkeypatch):
    settings = _pg_settings()
    try:
        admin_conn = psycopg.connect(**settings, connect_timeout=3, autocommit=True)
    except psycopg.OperationalError:
        pytest.skip("local Postgres is not reachable")

    schema = f"test_admin_{uuid.uuid4().hex[:10]}"
    admin_conn.execute(f'create schema "{schema}"')
    try:
        from platform_database import database
        from db import admin as admin_module, init_db, store

        # Every connection the store opens uses the throwaway schema.
        monkeypatch.setenv("PGOPTIONS", f"-c search_path={schema}")
        db = database.postgres(database.local(**settings), pooled=False)
        with db.connection() as conn:
            init_db.apply_schema(conn)
            init_db.seed(conn)
        monkeypatch.setattr(store, "_db", db)
        yield admin_module
    finally:
        admin_conn.execute(f'drop schema "{schema}" cascade')
        admin_conn.close()


def _by_email(store_module, email):
    return next(u for u in store_module.list_users() if u["email"] == email)


def test_create_user_with_one_module_lands_in_that_module(admin_store):
    created = admin_store.create_user("  New.Person@EtexGroup.com ", "", False, {"aladdin": "view"})

    assert created["email"] == "new.person@etexgroup.com"
    assert created["name"] == "New Person"
    assert created["hub_access"] is False
    assert created["modules"] == {"aladdin": "view"}
    assert access.landing(created["hub_access"], created["active_modules"]) == "aladdin"


def test_create_user_rejects_duplicates_and_bad_input(admin_store):
    admin_store.create_user("dup@etexgroup.com")
    with pytest.raises(admin_store.UserExists):
        admin_store.create_user("DUP@etexgroup.com")
    with pytest.raises(admin_store.AdminError, match="valid email"):
        admin_store.create_user("not-an-email")
    with pytest.raises(admin_store.AdminError, match="Unknown module"):
        admin_store.create_user("x@etexgroup.com", grants={"nope": "view"})
    with pytest.raises(admin_store.AdminError, match="Permission"):
        admin_store.create_user("y@etexgroup.com", grants={"aladdin": "owner"})
    # Nothing half-written by the failed calls.
    emails = {u["email"] for u in admin_store.list_users()}
    assert not emails & {"x@etexgroup.com", "y@etexgroup.com"}


def test_update_replaces_grants_and_clears_a_default_that_was_removed(admin_store):
    user = admin_store.create_user("grants@etexgroup.com", grants={"aladdin-v2": "view", "aladdin": "edit"})
    with admin_store.get_db().connection() as conn:
        conn.execute(
            "update users set default_module_id = (select id from modules where slug = 'aladdin') where id = %s",
            (user["id"],),
        )

    updated = admin_store.update_user(user["id"], hub_access=True, grants={"aladdin-v2": "admin", "aladdin": ""})

    assert updated["modules"] == {"aladdin-v2": "admin"}
    assert updated["hub_access"] is True
    assert updated["default_module_id"] is None


def test_update_and_delete_unknown_user(admin_store):
    with pytest.raises(admin_store.UserNotFound):
        admin_store.update_user(999999, hub_access=True)
    with pytest.raises(admin_store.UserNotFound):
        admin_store.delete_user(999999, acting_user_id=1)


def test_delete_user_removes_grants_but_not_yourself(admin_store):
    me = _by_email(admin_store, ADMIN_EMAIL)
    with pytest.raises(admin_store.AdminError, match="your own"):
        admin_store.delete_user(me["id"], acting_user_id=me["id"])

    gone = admin_store.create_user("gone@etexgroup.com", grants={"aladdin": "view"})
    admin_store.delete_user(gone["id"], acting_user_id=me["id"])
    assert "gone@etexgroup.com" not in {u["email"] for u in admin_store.list_users()}
    with admin_store.get_db().connection() as conn:
        assert conn.execute("select count(*) from user_modules where user_id = %s", (gone["id"],)).fetchone() == (0,)
