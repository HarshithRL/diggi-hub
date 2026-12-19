"""Flask Hub API: YAML-driven auth/profile catalog; access + avatars in Postgres."""

from __future__ import annotations

import mimetypes
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, Response, jsonify, request, send_from_directory, stream_with_context

# Ensure backend/ is importable when launched as `python backend/app.py` from the repo root.
_BACKEND = Path(__file__).resolve().parent
_ROOT = _BACKEND.parent
for _p in (
    _BACKEND,
    _ROOT,
    _ROOT / "packages" / "platform-databricks" / "src",
    _ROOT / "packages" / "platform-database" / "src",
    _ROOT / "packages" / "platform-models" / "src",
    _ROOT / "packages" / "authorization" / "src",
):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from auth import AuthError, identity_from_request  # noqa: E402
from config import apply_local_auth_defaults, load_app  # noqa: E402
from db.users import (  # noqa: E402
    ProfilePicError,
    clear_profile_picture,
    get_or_create_user,
    get_profile_picture,
    is_admin_email,
    set_profile_picture,
)
from platform_database import DatabaseConfigError  # noqa: E402
from profile import (  # noqa: E402
    avatar_config,
    default_model,
    default_theme,
    hub_categories,
    hub_greeting,
    memory_payload,
    models_payload,
    modules_catalog,
    modules_grant,
    ms_status_payload,
    profile_payload,
    sp_status_payload,
    usage_payload,
)
from routes.admin import bp as admin_bp  # noqa: E402
from routes.connectors import bp as connectors_bp  # noqa: E402
from modules.retail_ai.routes import bp as retail_ai_bp  # noqa: E402
import agent_proxy  # noqa: E402
from db.authorization import user_has_module  # noqa: E402

# No Flask static route: at "/" it would shadow the SPA catch-all in serve().
app = Flask(__name__, static_folder=None)
app.register_blueprint(admin_bp)
app.register_blueprint(connectors_bp)
app.register_blueprint(retail_ai_bp)

_APP_CFG = load_app()
_FRONTEND_DIST = (_ROOT / str(_APP_CFG.get("frontend_dist") or "frontend/dist")).resolve()

# Preferences and memory are process-local. Identity comes from Databricks.
_STATE = {
    "preferred_mode": default_theme(),
    "preferred_model": default_model(),
    "memory": memory_payload(),
}


def _current_identity():
    """Identity dict for this request, or a 401 response."""
    try:
        return identity_from_request(request)
    except AuthError as exc:
        response = jsonify({"error": str(exc)})
        response.status_code = 401
        return response


def _ephemeral_user(identity) -> dict:
    """Identity-only user when the control-plane database is not configured.

    Diggi Hak has no Lakebase. Local demos still persist through ``.pgsql``.
    """
    email = (identity.get("email") or "").strip().lower()
    return {
        "id": email or "anonymous",
        "email": email,
        "name": identity.get("display_name") or email,
        "role": "admin" if is_admin_email(email) else "user",
        "is_active": True,
        "has_profile_image": False,
    }


def _ensure_user(identity) -> dict:
    email = (identity.get("email") or "").strip().lower()
    try:
        return get_or_create_user(
            email=email,
            name=identity.get("display_name") or email,
            subject=email,
        )
    except (DatabaseConfigError, OSError) as exc:
        app.logger.warning("control-plane database unavailable; using identity only: %s", exc)
        return _ephemeral_user(identity)


def _file_avatar_fallback() -> bool:
    cfg = avatar_config()
    path = cfg.get("path")
    return bool(cfg.get("use_image") and path and os.path.isfile(path))


def _me_payload(identity):
    payload = profile_payload(identity)
    payload["preferred_mode"] = _STATE["preferred_mode"]
    payload["preferred_model"] = _STATE["preferred_model"]
    user = _ensure_user(identity)
    has_image = bool(user.get("has_profile_image")) or _file_avatar_fallback()
    payload["has_profile_image"] = has_image
    payload["profile_image_url"] = "/api/me/avatar" if has_image else None
    return payload


@app.get("/api/me")
def me():
    identity = _current_identity()
    if isinstance(identity, Response):
        return identity
    return jsonify(_me_payload(identity))


@app.put("/api/me/preferences")
def update_preferences():
    identity = _current_identity()
    if isinstance(identity, Response):
        return identity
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
    identity = _current_identity()
    if isinstance(identity, Response):
        return identity
    user = _ensure_user(identity)
    stored = get_profile_picture(user["id"])
    if stored is not None:
        data, content_type = stored
        return Response(data, mimetype=content_type)
    cfg = avatar_config()
    path = cfg.get("path")
    if cfg.get("use_image") and path and os.path.isfile(path):
        guessed, _ = mimetypes.guess_type(path)
        return send_from_directory(
            os.path.dirname(path),
            os.path.basename(path),
            mimetype=guessed or "application/octet-stream",
        )
    return ("", 404)


@app.put("/api/me/avatar")
def put_avatar():
    identity = _current_identity()
    if isinstance(identity, Response):
        return identity
    file = request.files.get("file")
    if not file:
        return jsonify({"error": "No file uploaded."}), 400
    data = file.read()
    content_type = (file.mimetype or "").strip() or "application/octet-stream"
    user = _ensure_user(identity)
    try:
        set_profile_picture(user["id"], data, content_type)
    except ProfilePicError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({
        "has_profile_image": True,
        "profile_image_url": "/api/me/avatar",
    })


@app.delete("/api/me/avatar")
def delete_avatar():
    identity = _current_identity()
    if isinstance(identity, Response):
        return identity
    user = _ensure_user(identity)
    clear_profile_picture(user["id"])
    return jsonify({"has_profile_image": False})


@app.get("/api/me/usage")
def usage():
    identity = _current_identity()
    if isinstance(identity, Response):
        return identity
    now = datetime.now(timezone.utc)
    period = f"{now.year:04d}-{now.month:02d}"
    return jsonify(usage_payload(period))


@app.get("/api/me/memory")
def memory():
    identity = _current_identity()
    if isinstance(identity, Response):
        return identity
    return jsonify(_STATE["memory"])


@app.get("/api/models")
def models():
    identity = _current_identity()
    if isinstance(identity, Response):
        return identity
    return jsonify(models_payload())


@app.get("/api/connectors/microsoft/status")
def ms_status():
    identity = _current_identity()
    if isinstance(identity, Response):
        return identity
    return jsonify(ms_status_payload())


@app.get("/api/connectors/microsoft/login")
def ms_login():
    identity = _current_identity()
    if isinstance(identity, Response):
        return identity
    return jsonify({"error": "Microsoft sign-in is not configured in this demo."}), 501


@app.delete("/api/connectors/microsoft")
def ms_disconnect():
    identity = _current_identity()
    if isinstance(identity, Response):
        return identity
    return jsonify(ms_status_payload())


@app.get("/api/connectors/microsoft/sharepoint/status")
def sp_status():
    identity = _current_identity()
    if isinstance(identity, Response):
        return identity
    return jsonify(sp_status_payload())


@app.get("/api/modules")
def list_modules():
    identity = _current_identity()
    if isinstance(identity, Response):
        return identity
    grants = modules_grant()
    granted = {g["slug"] for g in grants if g.get("slug")}
    catalog = [m for m in modules_catalog() if m.get("id") in granted]
    category = (request.args.get("category") or "").strip()
    q = (request.args.get("q") or "").strip().lower()
    items = catalog
    if category and category != "All":
        items = [m for m in items if m.get("category") == category]
    if q:
        items = [
            m for m in items
            if q in str(m.get("name") or "").lower()
            or q in str(m.get("tagline") or "").lower()
            or any(q in str(c).lower() for c in (m.get("capabilities") or []))
        ]
    summary = {
        "total_modules": len(catalog),
        "live": sum(1 for m in catalog if m.get("status") == "live"),
        "sessions_this_week": sum(int(m.get("sessions_this_week") or 0) for m in catalog),
        "avg_latency_ms": (
            round(sum(int(m.get("latency_ms") or 0) for m in catalog) / len(catalog))
            if catalog else 0
        ),
    }
    me_payload = _me_payload(identity)
    categories = hub_categories(catalog)
    visible_categories = [c for c in categories if any(m.get("category") == c for m in catalog)]
    return jsonify({
        "greeting": hub_greeting(identity.get("display_name") or ""),
        "hub_access": bool(me_payload.get("hub")),
        "contact_admin": bool(me_payload.get("contact_admin")),
        "modules": items,
        "categories": ["All"] + visible_categories,
        "summary": summary,
        "recent": [],
    })


# Short-TTL grant cache: avoids Postgres on every SSE open during a chat burst.
_ACCESS_CACHE: dict[tuple[str, str], tuple[float, bool]] = {}
_ACCESS_TTL_SEC = 30.0


def _access_error(module_id: str):
    """None when the current user may use ``module_id``, else a 401/404 response."""
    identity = _current_identity()
    if isinstance(identity, Response):
        return identity
    user = _ensure_user(identity)
    user_id = str(user["id"])
    cache_key = (user_id, module_id)
    now = time.monotonic()
    cached = _ACCESS_CACHE.get(cache_key)
    if cached is not None:
        expires, allowed = cached
        if now < expires:
            if allowed:
                return None
            response = jsonify({"error": f"Module '{module_id}' is not available."})
            response.status_code = 404
            return response

    yaml_grants = {g["slug"] for g in modules_grant() if g.get("slug")}
    allowed = False
    try:
        if user_has_module(user["id"], module_id):
            allowed = True
    except Exception:
        # Local DB may be empty; fall through to YAML grant list.
        pass
    if not allowed and (
        module_id in yaml_grants or module_id in {m.get("id") for m in modules_catalog()}
    ):
        allowed = True
    _ACCESS_CACHE[cache_key] = (now + _ACCESS_TTL_SEC, allowed)
    if allowed:
        return None
    response = jsonify({"error": f"Module '{module_id}' is not available."})
    response.status_code = 404
    return response


def _agent_json(path: str, method: str = "GET"):
    try:
        status, data = agent_proxy.get_json(path, request.headers, method=method)
    except agent_proxy.AgentUnavailable:
        return jsonify({"error": agent_proxy.UNAVAILABLE}), 503
    return jsonify(data), status


def _agent_stream(module_id: str, body: dict):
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

    return Response(
        relay(),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _agent_resume_stream(module_id: str, body: dict):
    try:
        upstream = agent_proxy.open_resume_stream(module_id, body, request.headers)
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

    return Response(
        relay(),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _agent_conversation(conversation_id: str):
    # Prefer module-scoped GET (always mounted); fall back to global path.
    last = None
    for module_id in ("retail-ai", "aladdin-v2"):
        response, status = _agent_json(f"/v1/modules/{module_id}/conversations/{conversation_id}")
        last = (response, status)
        if status == 200:
            denied = _access_error(response.get_json().get("module_id", module_id))
            return denied or (response, status)
    response, status = _agent_json(f"/v1/conversations/{conversation_id}")
    if status == 200:
        denied = _access_error(response.get_json().get("module_id", ""))
        return denied or (response, status)
    return last or (response, status)


@app.get("/api/modules/<module_id>/models")
def module_models(module_id):
    denied = _access_error(module_id)
    if denied:
        return denied
    if not agent_proxy.is_agent_module(module_id):
        return jsonify({"error": f"No models catalog for module '{module_id}'."}), 404
    return _agent_json(f"/v1/modules/{module_id}/models")


@app.get("/api/modules/<module_id>/conversations")
def module_conversations(module_id):
    denied = _access_error(module_id)
    if denied:
        return denied
    if not agent_proxy.is_agent_module(module_id):
        return jsonify({"conversations": []})
    return _agent_json(f"/v1/modules/{module_id}/conversations")


@app.get("/api/conversations/<conversation_id>")
def get_conversation(conversation_id):
    if agent_proxy.is_agent_conversation(conversation_id):
        return _agent_conversation(conversation_id)
    return jsonify({"error": f"No conversation with id '{conversation_id}'."}), 404


@app.post("/api/modules/<module_id>/chat/stream")
def chat_stream(module_id):
    denied = _access_error(module_id)
    if denied:
        return denied
    if not agent_proxy.is_agent_module(module_id):
        return jsonify({"error": f"No assistant for module '{module_id}'."}), 404

    body = request.get_json(silent=True) or {}
    message = (body.get("message") or "").strip()
    if not message:
        return jsonify({"error": "Message is empty. Type a question and send again."}), 400
    conversation_id = (body.get("conversation_id") or "").strip() or None
    return _agent_stream(
        module_id,
        {
            **body,
            "message": message,
            "conversation_id": conversation_id,
            "trigger": body.get("trigger") or agent_proxy.default_trigger(module_id),
        },
    )


@app.post("/api/modules/<module_id>/chat/resume")
def chat_resume(module_id):
    denied = _access_error(module_id)
    if denied:
        return denied
    if not agent_proxy.is_agent_module(module_id):
        return jsonify({"error": f"No assistant for module '{module_id}'."}), 404

    body = request.get_json(silent=True) or {}
    conversation_id = (body.get("conversation_id") or "").strip()
    decisions = body.get("decisions")
    if not conversation_id:
        return jsonify({"error": "conversation_id is required."}), 400
    if not isinstance(decisions, list) or not decisions:
        return jsonify({"error": "decisions are required."}), 400
    return _agent_resume_stream(
        module_id,
        {
            "conversation_id": conversation_id,
            "decisions": decisions,
            "reply_id": body.get("reply_id") or body.get("id"),
        },
    )


@app.post("/api/client-logs")
def client_logs():
    return ("", 204)


@app.get("/api/frontend-logs")
def frontend_logs():
    identity = _current_identity()
    if isinstance(identity, Response):
        return identity
    return jsonify({"logs": []})


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve(path):
    """Serve the built SPA; API 404s stay JSON."""
    if path.startswith("api/"):
        return jsonify({"error": "Not found."}), 404
    if not _FRONTEND_DIST.is_dir():
        return jsonify({"error": "Frontend build not found. Run npm run build in frontend/."}), 404
    target = (_FRONTEND_DIST / path).resolve() if path else _FRONTEND_DIST
    try:
        target.relative_to(_FRONTEND_DIST)
    except ValueError:
        return jsonify({"error": "Not found."}), 404
    if path and target.is_file():
        return send_from_directory(_FRONTEND_DIST, path)
    return send_from_directory(_FRONTEND_DIST, "index.html")


if __name__ == "__main__":
    apply_local_auth_defaults()
    cfg = load_app()
    app.run(
        host=str(cfg.get("host") or "127.0.0.1"),
        port=int(cfg["port"]),
        debug=False,
    )
