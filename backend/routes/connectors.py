"""Databricks connector HTTP endpoints."""

from __future__ import annotations

from flask import Blueprint, Response, jsonify, request

from auth import AuthError, auth_for_databricks, identity_from_request
from connectors.databricks import DatabricksConnector
from connectors.databricks.connector import BadRequest, CategoryNotFound, ConnectorError
from platform_databricks import AssetError, WorkspaceError

bp = Blueprint("connectors", __name__)


def _identity_or_401():
    try:
        return identity_from_request(request)
    except AuthError as exc:
        response = jsonify({"error": str(exc)})
        response.status_code = 401
        return response


def _auth_or_401():
    try:
        return auth_for_databricks(request)
    except AuthError as exc:
        response = jsonify({"error": str(exc)})
        response.status_code = 401
        return response


def _map_error(exc: Exception) -> tuple[dict, int]:
    status = int(getattr(exc, "status", 500) or 500)
    if status == 429:
        pass
    elif status not in (400, 401, 403, 404, 501, 502, 503, 504):
        if isinstance(exc, (AssetError, WorkspaceError, ConnectorError)):
            status = int(getattr(exc, "status", 502) or 502)
        else:
            status = 500
    return {"error": str(exc)}, status


@bp.get("/api/connectors/databricks")
def databricks_overview():
    identity = _identity_or_401()
    if isinstance(identity, Response):
        return identity
    auth = _auth_or_401()
    if isinstance(auth, Response):
        return auth
    try:
        connector = DatabricksConnector(auth)
        return jsonify(connector.get_overview())
    except Exception as exc:  # noqa: BLE001
        body, status = _map_error(exc)
        return jsonify(body), status


@bp.get("/api/connectors/databricks/assets/<category_key>")
def databricks_assets(category_key: str):
    identity = _identity_or_401()
    if isinstance(identity, Response):
        return identity
    auth = _auth_or_401()
    if isinstance(auth, Response):
        return auth

    parent = {}
    for field in ("catalog_name", "schema_name", "folder_path"):
        value = (request.args.get(field) or "").strip()
        if value:
            parent[field] = value
    page_token = (request.args.get("page_token") or "").strip() or None
    raw_size = request.args.get("page_size")
    page_size: int | None = 50
    if raw_size is not None and str(raw_size).strip() != "":
        try:
            page_size = int(raw_size)
        except (TypeError, ValueError):
            return jsonify({"error": "page_size must be a positive integer."}), 400

    try:
        connector = DatabricksConnector(auth)
        payload = connector.get_assets(
            category_key,
            parent=parent,
            page_token=page_token,
            page_size=page_size,
        )
        return jsonify(payload)
    except (BadRequest, CategoryNotFound, ConnectorError) as exc:
        body, status = _map_error(exc)
        return jsonify(body), status
    except Exception as exc:  # noqa: BLE001
        body, status = _map_error(exc)
        return jsonify(body), status
