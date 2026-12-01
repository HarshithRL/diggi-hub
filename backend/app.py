from flask import Flask, Response, abort, jsonify, request, send_from_directory, stream_with_context
import os
from datetime import datetime, timezone

from profile import (
    Default_Model,
    Theme,
    memory_payload,
    models_payload,
    ms_status_payload,
    profile_payload,
    sp_status_payload,
    usage_payload,
)
from hub import hub_categories, hub_greeting, modules_catalog
from chat import (
    get_conversation as chat_get_conversation,
    get_module as chat_get_module,
    list_conversations as chat_list_conversations,
    stream_demo_reply,
)
from modules import get_dashboard, get_dashboard_page

import agent_proxy

from auth import AuthError, identity_from_request
from platform_databricks import identity_fields
from db.store import (
    ProfilePicError,
    check_db,
    clear_profile_picture,
    get_or_create_user,
    get_profile_picture,
    granted_modules,
    set_profile_picture,
)
from db import admin as admin_store
from access import is_admin, landing, landing_path

# No Flask static route: at "/" it would shadow the SPA catch-all in serve() and 404 every
# client route on refresh. serve() handles both.
FRONTEND_DIST = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend", "dist"))
app = Flask(__name__, static_folder=None)

# Preferences and memory are still demo state. Identity, access and avatars come from Postgres.
_STATE = {
    "preferred_mode": Theme,
    "preferred_model": Default_Model,
    "memory": memory_payload(),
}
MODULES = modules_catalog()
CATEGORIES = hub_categories(MODULES)


def _current_user():
    """(identity, user_row, granted_module_rows) for this request, or an error response.

    The user row is created with no access on first sight of an email.
    """
    try:
        identity = identity_from_request(request)
    except AuthError as exc:
        response = jsonify({"error": str(exc)})
        response.status_code = 401
        return response
    user = get_or_create_user(identity["email"], identity["display_name"])
    return identity, user, granted_modules(user["id"])


def _granted_slugs(rows):
    return {row["slug"] for row in rows}


def _me_payload(identity, user, rows):
    initials_source = {"display_name": user["name"], "email": user["email"]}
    fields = identity_fields(initials_source)
    modules = [
        {"slug": r["slug"], "name": r["name"], "icon": r["icon"], "permission": r["permission"]}
        for r in rows
    ]
    no_access = not user["hub_access"] and not rows
    slugs = [r["slug"] for r in rows]
    return {
        **profile_payload(identity),
        **fields,
        "preferred_mode": _STATE["preferred_mode"],
        "preferred_model": _STATE["preferred_model"],
        "hub": user["hub_access"],
        "hub_access": user["hub_access"],
        "default_module_id": user["default_module_id"],
        "contact_admin": no_access,
        "landing": landing(user["hub_access"], slugs),
        "landing_path": landing_path(user["hub_access"], slugs),
        "is_admin": is_admin(user["email"]),
        "has_profile_image": user["has_profile_image"],
        "profile_image_url": "/api/me/avatar" if user["has_profile_image"] else None,
        "modules": modules,
    }


@app.get("/api/me")
def me():
    current = _current_user()
    if isinstance(current, Response):
        return current
    identity, user, rows = current
    return jsonify(_me_payload(identity, user, rows))


@app.put("/api/me/preferences")
def update_preferences():
    body = request.get_json(silent=True) or {}
    if "preferred_mode" in body and body["preferred_mode"] in ("light", "dark", "system"):
        _STATE["preferred_mode"] = body["preferred_mode"]
    if "preferred_model" in body and body["preferred_model"]:
        _STATE["preferred_model"] = str(body["preferred_model"])
    return jsonify({
        "preferred_mode": _STATE["preferred_mode"],
        "preferred_model": _STATE["preferred_model"],
    })


@app.get("/api/me/avatar")
def get_avatar():
    current = _current_user()
    if isinstance(current, Response):
        return current
    _, user, _ = current
    picture = get_profile_picture(user["id"])
    if picture is None:
        return ("", 404)
    data, content_type = picture
    return Response(data, mimetype=content_type)


@app.put("/api/me/avatar")
def put_avatar():
    current = _current_user()
    if isinstance(current, Response):
        return current
    _, user, _ = current
    file = request.files.get("file")
    if not file:
        return jsonify({"error": "No file uploaded."}), 400
    data = file.read()
    try:
        set_profile_picture(user["id"], data, file.mimetype or "")
    except ProfilePicError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({
        "has_profile_image": True,
        "profile_image_url": "/api/me/avatar",
    })


@app.delete("/api/me/avatar")
def delete_avatar():
    current = _current_user()
    if isinstance(current, Response):
        return current
    _, user, _ = current
    clear_profile_picture(user["id"])
    return jsonify({"has_profile_image": False})


@app.get("/api/me/usage")
def usage():
    now = datetime.now(timezone.utc)
    period = f"{now.year:04d}-{now.month:02d}"
    return jsonify(usage_payload(period))


@app.get("/api/me/memory")
def memory():
    return jsonify(_STATE["memory"])


@app.get("/api/modules")
def list_modules():
    current = _current_user()
    if isinstance(current, Response):
        return current
    identity, user, rows = current
    granted = _granted_slugs(rows)
    catalog = [m for m in MODULES if m["id"] in granted]
    category = (request.args.get("category") or "").strip()
    q = (request.args.get("q") or "").strip().lower()
    items = catalog
    if category and category != "All":
        items = [m for m in items if m["category"] == category]
    if q:
        items = [
            m for m in items
            if q in m["name"].lower()
            or q in m["tagline"].lower()
            or any(q in c.lower() for c in m["capabilities"])
        ]
    summary = {
        "total_modules": len(catalog),
        "live": sum(1 for m in catalog if m["status"] == "live"),
        "sessions_this_week": sum(m["sessions_this_week"] for m in catalog),
        "avg_latency_ms": round(sum(m["latency_ms"] for m in catalog) / len(catalog)) if catalog else 0,
    }
    visible_categories = [c for c in CATEGORIES if any(m["category"] == c for m in catalog)]
    return jsonify({
        "greeting": hub_greeting(user["name"]),
        "hub_access": user["hub_access"],
        "contact_admin": not user["hub_access"] and not rows,
        "modules": items,
        "categories": ["All"] + visible_categories,
        "summary": summary,
        "recent": [],
    })


def _require_admin():
    """(admin_user_row, None), or (None, response). Non-admins get a plain 404."""
    current = _current_user()
    if isinstance(current, Response):
        return None, current
    _, user, _ = current
    if not is_admin(user["email"]):
        return None, (jsonify({"error": "Not found."}), 404)
    return user, None


def _admin_user_payload(row):
    return {
        "id": row["id"],
        "email": row["email"],
        "name": row["name"],
        "hub_access": row["hub_access"],
        "has_profile_image": row["has_profile_image"],
        "modules": row["modules"],
        "landing": landing(row["hub_access"], row["active_modules"]),
        "is_admin": is_admin(row["email"]),
    }


def _admin_call(action):
    admin, denied = _require_admin()
    if denied:
        return denied
    try:
        return action(admin)
    except admin_store.AdminError as exc:
        return jsonify({"error": str(exc)}), exc.status


@app.get("/api/admin/users")
def admin_list_users():
    def action(admin):
        return jsonify({
            "me": admin["id"],
            "modules": [
                {"slug": m["slug"], "name": m["name"], "icon": m["icon"], "is_active": m["is_active"]}
                for m in admin_store.list_modules()
            ],
            "users": [_admin_user_payload(u) for u in admin_store.list_users()],
        })
    return _admin_call(action)


@app.post("/api/admin/users")
def admin_create_user():
    def action(admin):
        body = request.get_json(silent=True) or {}
        row = admin_store.create_user(
            body.get("email"),
            body.get("name"),
            body.get("hub_access", False),
            body.get("modules") or {},
        )
        return jsonify(_admin_user_payload(row)), 201
    return _admin_call(action)


@app.put("/api/admin/users/<int:user_id>")
def admin_update_user(user_id):
    def action(admin):
        body = request.get_json(silent=True) or {}
        row = admin_store.update_user(
            user_id,
            name=body.get("name"),
            hub_access=body.get("hub_access"),
            grants=body.get("modules"),
        )
        return jsonify(_admin_user_payload(row))
    return _admin_call(action)


@app.delete("/api/admin/users/<int:user_id>")
def admin_delete_user(user_id):
    def action(admin):
        admin_store.delete_user(user_id, admin["id"])
        return jsonify({"deleted": user_id})
    return _admin_call(action)


@app.get("/api/admin/settings")
def admin_list_settings():
    def action(admin):
        return jsonify(admin_store.list_settings())
    return _admin_call(action)


@app.put("/api/admin/settings")
def admin_update_settings():
    def action(admin):
        body = request.get_json(silent=True) or {}
        return jsonify(admin_store.set_settings(body))
    return _admin_call(action)


def _access_error(module_id):
    """None when the current user has `module_id`, else a 404 response."""
    current = _current_user()
    if isinstance(current, Response):
        return current
    _, _, rows = current
    if module_id not in _granted_slugs(rows):
        response = jsonify({"error": f"Module '{module_id}' is not available."})
        response.status_code = 404
        return response
    return None


@app.get("/api/modules/<module_id>")
def get_module(module_id):
    denied = _access_error(module_id)
    if denied:
        return denied
    module = chat_get_module(module_id)
    if not module:
        return jsonify({"error": f"Unknown module '{module_id}'."}), 404
    return jsonify(module)


@app.get("/api/modules/<module_id>/conversations")
def module_conversations(module_id):
    denied = _access_error(module_id)
    if denied:
        return denied
    if agent_proxy.is_agent_module(module_id):
        return _agent_json(f"/v1/modules/{module_id}/conversations")
    if not chat_get_module(module_id):
        return jsonify({"error": f"Unknown module '{module_id}'."}), 404
    return jsonify({"conversations": chat_list_conversations(module_id)})


def _agent_json(path, method="GET"):
    """agent_server's JSON answer for `path`, or 503 when it is not running."""
    try:
        status, data = agent_proxy.get_json(path, request.headers, method=method)
    except agent_proxy.AgentUnavailable:
        return jsonify({"error": agent_proxy.UNAVAILABLE}), 503
    return jsonify(data), status


@app.get("/api/modules/<module_id>/dashboard")
def module_dashboard(module_id):
    denied = _access_error(module_id)
    if denied:
        return denied
    if not chat_get_module(module_id):
        return jsonify({"error": f"Unknown module '{module_id}'."}), 404
    try:
        payload = get_dashboard(module_id, headers=request.headers)
    except AuthError as exc:
        return jsonify({"error": str(exc)}), 401
    if payload is None:
        return jsonify({"error": f"No dashboard for module '{module_id}'."}), 404
    return jsonify(payload)


@app.get("/api/modules/<module_id>/dashboard/pages/<page_id>")
def module_dashboard_page(module_id, page_id):
    denied = _access_error(module_id)
    if denied:
        return denied
    if not chat_get_module(module_id):
        return jsonify({"error": f"Unknown module '{module_id}'."}), 404
    try:
        payload = get_dashboard_page(module_id, page_id, headers=request.headers, params=request.args)
    except AuthError as exc:
        return jsonify({"error": str(exc)}), 401
    except KeyError:
        return jsonify({"error": f"Unknown dashboard page '{page_id}'."}), 404
    if payload is None:
        return jsonify({"error": f"No dashboard pages for module '{module_id}'."}), 404
    return jsonify(payload)


def _agent_stream(module_id, body):
    """Pass agent_server's SSE turn through byte for byte (the grant was checked by the caller)."""
    try:
        upstream = agent_proxy.open_stream(module_id, body, request.headers)
    except agent_proxy.AgentUnavailable:
        return jsonify({"error": agent_proxy.UNAVAILABLE}), 503
    if upstream.status_code != 200:
        return jsonify(agent_proxy.error_body(upstream)), upstream.status_code

    @stream_with_context
    def relay():
        try:
            for chunk in upstream.iter_content(chunk_size=None):
                if chunk:
                    yield chunk
        finally:
            upstream.close()

    return Response(relay(), mimetype="text/event-stream", headers={
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
    })


def _agent_conversation(conversation_id):
    """An agent_server conversation, shown only if the caller still has its module."""
    response, status = _agent_json(f"/v1/conversations/{conversation_id}")
    if status != 200:
        return response, status
    denied = _access_error(response.get_json().get("module_id", ""))
    return denied or (response, status)


@app.get("/api/conversations/<conversation_id>")
def get_conversation(conversation_id):
    if agent_proxy.is_agent_conversation(conversation_id):
        return _agent_conversation(conversation_id)
    conv = chat_get_conversation(conversation_id)
    if not conv:
        return jsonify({"error": f"No conversation with id '{conversation_id}'."}), 404
    denied = _access_error(conv["module_id"])
    if denied:
        return denied
    return jsonify(conv)


@app.post("/api/modules/<module_id>/chat/stream")
def chat_stream(module_id):
    denied = _access_error(module_id)
    if denied:
        return denied
    if not chat_get_module(module_id):
        return jsonify({"error": f"Unknown module '{module_id}'."}), 404

    if request.content_type and "multipart/form-data" in request.content_type:
        message = (request.form.get("message") or "").strip()
        conversation_id = (request.form.get("conversation_id") or "").strip() or None
    else:
        body = request.get_json(silent=True) or {}
        message = (body.get("message") or "").strip()
        conversation_id = (body.get("conversation_id") or "").strip() or None

    if not message:
        return jsonify({"error": "Message is empty. Type a question and send again."}), 400

    if agent_proxy.is_agent_module(module_id):
        body = request.get_json(silent=True) or {}
        return _agent_stream(module_id, {**body, "message": message, "conversation_id": conversation_id})

    @stream_with_context
    def generate():
        yield from stream_demo_reply(module_id, conversation_id, message)

    return Response(generate(), mimetype="text/event-stream", headers={
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
    })


@app.get("/api/models")
def models():
    return jsonify(models_payload())


@app.get("/api/connectors/microsoft/status")
def ms_status():
    return jsonify(ms_status_payload())


@app.get("/api/connectors/microsoft/login")
def ms_login():
    return jsonify({"error": "Microsoft sign-in is not configured in this demo."}), 501


@app.delete("/api/connectors/microsoft")
def ms_disconnect():
    return jsonify(ms_status_payload())


@app.get("/api/connectors/microsoft/sharepoint/status")
def sp_status():
    return jsonify(sp_status_payload())


@app.post("/api/client-logs")
def client_logs():
    return ("", 204)


@app.get("/api/frontend-logs")
def frontend_logs():
    return jsonify({"count": 0, "logs": []})


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve(path):
    # Unknown API paths stay 404 instead of returning the SPA shell.
    if path == "api" or path.startswith("api/"):
        abort(404)
    if path and os.path.isfile(os.path.join(FRONTEND_DIST, path)):
        return send_from_directory(FRONTEND_DIST, path)
    return send_from_directory(FRONTEND_DIST, "index.html")


if __name__ == "__main__":
    # Bad DB_BACKEND / PG* settings stop the process here, not on the first request.
    check_db()
    # Databricks Apps inject DATABRICKS_APP_PORT. Local dev stays on 5000.
    port = int(os.environ.get("DATABRICKS_APP_PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=not os.environ.get("DATABRICKS_APP_PORT"))
