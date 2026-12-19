"""Admin API: access management. Non-admins receive 404 (do not advertise the console)."""

from __future__ import annotations

from flask import Blueprint, Response, jsonify, request

from auth import AuthError, identity_from_request
from db import admin as admin_store
from db.users import get_or_create_user, is_admin_email

bp = Blueprint("admin", __name__, url_prefix="/api/admin")


def _current_identity():
    try:
        return identity_from_request(request)
    except AuthError as exc:
        response = jsonify({"error": str(exc)})
        response.status_code = 401
        return response


def _require_admin():
    """(admin_user_row, None) or (None, response). Non-admins get a plain 404."""
    identity = _current_identity()
    if isinstance(identity, Response):
        return None, identity
    email = (identity.get("email") or "").strip().lower()
    if not is_admin_email(email):
        return None, (jsonify({"error": "Not found."}), 404)
    user = get_or_create_user(
        email=email,
        name=identity.get("display_name") or email,
        subject=email,
    )
    return user, None


def _admin_call(action):
    admin, denied = _require_admin()
    if denied:
        return denied
    try:
        return action(admin)
    except admin_store.AdminError as exc:
        return jsonify({"error": str(exc)}), exc.status


@bp.get("/access")
def admin_access_snapshot():
    def action(admin):
        snap = admin_store.access_snapshot()
        snap["me"] = str(admin["id"])
        return jsonify(snap)

    return _admin_call(action)


@bp.get("/users")
def admin_list_users():
    """Compat shape for the admin UI (includes full registry snapshot)."""

    def action(admin):
        snap = admin_store.access_snapshot()
        return jsonify({
            "me": str(admin["id"]),
            "users": snap["users"],
            "modules": snap["modules"],
            "models": snap["models"],
            "connectors": snap["connectors"],
            "module_models": snap["module_models"],
            "admin_emails": snap["admin_emails"],
        })

    return _admin_call(action)


@bp.post("/users")
def admin_create_user():
    def action(admin):
        body = request.get_json(silent=True) or {}
        row = admin_store.create_user(
            body.get("email"),
            body.get("name"),
            modules=body.get("modules"),
            module_models=body.get("module_models"),
            granted_by=admin["id"],
        )
        return jsonify(row), 201

    return _admin_call(action)


@bp.put("/users/<user_id>")
def admin_update_user(user_id):
    def action(admin):
        body = request.get_json(silent=True) or {}
        row = admin_store.update_user(
            user_id,
            name=body.get("name"),
            is_active=body.get("is_active"),
            modules=body.get("modules"),
            module_models=body.get("module_models"),
            granted_by=admin["id"],
        )
        return jsonify(row)

    return _admin_call(action)


@bp.delete("/users/<user_id>")
def admin_delete_user(user_id):
    def action(admin):
        admin_store.delete_user(user_id, admin["id"])
        return jsonify({"deleted": user_id})

    return _admin_call(action)


@bp.put("/modules/<module_id>/models")
def admin_set_module_models(module_id):
    def action(admin):
        body = request.get_json(silent=True) or {}
        model_ids = body.get("model_ids")
        if model_ids is None:
            model_ids = body.get("models")
        result = admin_store.set_module_models(
            module_id,
            model_ids if model_ids is not None else [],
            granted_by=admin["id"],
        )
        return jsonify({"module_id": module_id, "model_ids": result})

    return _admin_call(action)
