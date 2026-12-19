"""Flask Blueprint exposing live YAML-driven Retail AI endpoints."""

from __future__ import annotations

from flask import Blueprint, Response, jsonify, request

from auth import AuthError, auth_for_databricks, identity_from_request

from . import service
from .query_engine import RetailConfigError, RetailQueryError

bp = Blueprint("retail_ai", __name__, url_prefix="/api/modules/retail-ai")


def _auth_or_401():
    try:
        identity = identity_from_request(request)
        auth = auth_for_databricks(request)
        return identity, auth
    except AuthError as exc:
        resp = jsonify({"error": str(exc)})
        resp.status_code = 401
        return resp


def _refresh_flag() -> bool:
    return (request.args.get("refresh") or "").strip().lower() in ("1", "true", "yes")


def _handle_error(exc: Exception):
    if isinstance(exc, RetailQueryError):
        return jsonify({"error": str(exc)}), exc.status
    if isinstance(exc, RetailConfigError):
        return jsonify({"error": str(exc)}), 500
    return jsonify({"error": str(exc)}), 500


@bp.get("/meta")
def retail_meta():
    res = _auth_or_401()
    if isinstance(res, Response):
        return res
    _identity, auth = res
    try:
        return jsonify(service.get_meta(auth, force_refresh=_refresh_flag()))
    except Exception as exc:  # noqa: BLE001
        return _handle_error(exc)


@bp.post("/warmup")
def retail_warmup():
    res = _auth_or_401()
    if isinstance(res, Response):
        return res
    _identity, auth = res
    try:
        return jsonify(service.warmup_cache(auth))
    except Exception as exc:  # noqa: BLE001
        return _handle_error(exc)


@bp.get("/pages/command")
def page_command():
    res = _auth_or_401()
    if isinstance(res, Response):
        return res
    _identity, auth = res
    try:
        return jsonify(service.get_command_page(auth, force_refresh=_refresh_flag()))
    except Exception as exc:  # noqa: BLE001
        return _handle_error(exc)


@bp.get("/pages/segments")
def page_segments():
    res = _auth_or_401()
    if isinstance(res, Response):
        return res
    _identity, auth = res
    try:
        return jsonify(service.get_segments_page(auth, force_refresh=_refresh_flag()))
    except Exception as exc:  # noqa: BLE001
        return _handle_error(exc)


@bp.get("/pages/worklist")
def page_worklist():
    res = _auth_or_401()
    if isinstance(res, Response):
        return res
    _identity, auth = res
    try:
        limit = int(request.args.get("limit") or 60)
        offset = int(request.args.get("offset") or 0)
        return jsonify(
            service.get_worklist_page(
                auth,
                risk_band=(request.args.get("risk_band") or "").strip(),
                action_type=(request.args.get("action_type") or "").strip(),
                region=(request.args.get("region") or "").strip(),
                tier=(request.args.get("tier") or "").strip(),
                customer_type=(request.args.get("customer_type") or "").strip(),
                top_theme=(request.args.get("top_theme") or "").strip(),
                am_name=(request.args.get("am_name") or "").strip(),
                search=(request.args.get("search") or "").strip(),
                limit=limit,
                offset=offset,
                force_refresh=_refresh_flag(),
            )
        )
    except ValueError:
        return jsonify({"error": "limit and offset must be integers."}), 400
    except Exception as exc:  # noqa: BLE001
        return _handle_error(exc)


@bp.get("/pages/c360")
@bp.get("/pages/c360/<customer_id>")
def page_c360(customer_id: str = ""):
    res = _auth_or_401()
    if isinstance(res, Response):
        return res
    _identity, auth = res
    try:
        return jsonify(service.get_c360_page(auth, customer_id, force_refresh=_refresh_flag()))
    except Exception as exc:  # noqa: BLE001
        return _handle_error(exc)


@bp.get("/pages/review")
def page_review():
    res = _auth_or_401()
    if isinstance(res, Response):
        return res
    _identity, auth = res
    try:
        return jsonify(service.get_review_page(auth, force_refresh=_refresh_flag()))
    except Exception as exc:  # noqa: BLE001
        return _handle_error(exc)


@bp.post("/review/<customer_id>")
def post_review(customer_id: str):
    res = _auth_or_401()
    if isinstance(res, Response):
        return res
    identity, auth = res
    body = request.get_json(silent=True) or {}
    try:
        reviewer = str(body.get("reviewer") or identity.get("display_name") or identity.get("email") or "demo_reviewer")
        return jsonify(
            service.submit_review(
                auth,
                customer_id=customer_id,
                as_of_date=str(body.get("as_of_date") or ""),
                decision=str(body.get("decision") or ""),
                reviewer_note=str(body.get("reviewer_note") or ""),
                reviewer=reviewer,
                recommendation_snapshot=str(body.get("recommendation_snapshot") or ""),
            )
        )
    except Exception as exc:  # noqa: BLE001
        return _handle_error(exc)


@bp.get("/pages/playbooks")
def page_playbooks():
    res = _auth_or_401()
    if isinstance(res, Response):
        return res
    _identity, auth = res
    try:
        return jsonify(service.get_playbooks_page(auth, force_refresh=_refresh_flag()))
    except Exception as exc:  # noqa: BLE001
        return _handle_error(exc)


@bp.get("/pages/model")
def page_model():
    res = _auth_or_401()
    if isinstance(res, Response):
        return res
    _identity, auth = res
    try:
        return jsonify(service.get_model_page(auth, force_refresh=_refresh_flag()))
    except Exception as exc:  # noqa: BLE001
        return _handle_error(exc)


@bp.get("/pages/agentops")
def page_agentops():
    res = _auth_or_401()
    if isinstance(res, Response):
        return res
    _identity, auth = res
    try:
        return jsonify(service.get_agentops_page(auth, force_refresh=_refresh_flag()))
    except Exception as exc:  # noqa: BLE001
        return _handle_error(exc)


@bp.get("/pages/audit")
def page_audit():
    res = _auth_or_401()
    if isinstance(res, Response):
        return res
    _identity, auth = res
    try:
        return jsonify(service.get_audit_page(auth, force_refresh=_refresh_flag()))
    except Exception as exc:  # noqa: BLE001
        return _handle_error(exc)


@bp.get("/pages/data-lineage")
def page_data_lineage():
    res = _auth_or_401()
    if isinstance(res, Response):
        return res
    _identity, auth = res
    try:
        return jsonify(service.get_data_lineage_page(auth, force_refresh=_refresh_flag()))
    except Exception as exc:  # noqa: BLE001
        return _handle_error(exc)
