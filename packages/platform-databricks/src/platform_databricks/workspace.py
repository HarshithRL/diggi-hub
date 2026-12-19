"""Workspace metadata for the signed-in Databricks identity.

No Flask imports. Pass an auth dict: ``{"user": token}`` or ``{"app": "sp"}``.
"""

from __future__ import annotations

import os
from typing import Any

from platform_databricks._errors import public_sdk_message
from platform_databricks.auth import HOST_ENV, AuthError, parse_auth
from platform_databricks.client import client_for
from platform_databricks.user import identity_from_user


class WorkspaceError(Exception):
    """Workspace details could not be loaded. Message is safe to show."""

    status = 502


class WorkspacePermissionError(WorkspaceError):
    """Caller lacks permission to read workspace identity."""

    status = 403


def _workspace_host(client) -> str:
    host = (os.environ.get(HOST_ENV) or "").strip().rstrip("/")
    if host:
        return host
    cfg = getattr(client, "config", None)
    raw = getattr(cfg, "host", None) if cfg is not None else None
    return (raw or "").strip().rstrip("/")


def _cloud_provider(host: str) -> str:
    lowered = host.lower()
    if "azuredatabricks" in lowered or "azuredatabricks.net" in lowered or "adb-" in lowered:
        return "Azure"
    if "gcp.databricks.com" in lowered:
        return "GCP"
    if "cloud.databricks.com" in lowered:
        return "AWS"
    return "Unknown"


def _groups_from_user(me: Any) -> list[dict[str, str]]:
    """Normalize SCIM group memberships from ``current_user.me()``."""
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in getattr(me, "groups", None) or []:
        if isinstance(item, dict):
            display = str(item.get("display") or item.get("display_name") or "").strip()
            value = str(item.get("value") or item.get("id") or "").strip()
        else:
            display = str(
                getattr(item, "display", None) or getattr(item, "display_name", None) or ""
            ).strip()
            value = str(getattr(item, "value", None) or getattr(item, "id", None) or "").strip()
        name = display or value
        if not name:
            continue
        key = value or name.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append({"id": value or name, "name": name})
    out.sort(key=lambda g: g["name"].lower())
    return out


def get_workspace_details(auth: dict) -> dict[str, Any]:
    """Return workspace host, id, cloud, signed-in user, and group memberships."""
    kind, token = parse_auth(auth)
    client = client_for(kind, token)
    try:
        me = client.current_user.me()
        identity = identity_from_user(me)
        groups = _groups_from_user(me)
        workspace_id = ""
        try:
            wid = client.get_workspace_id()
            workspace_id = str(wid) if wid is not None else ""
        except Exception:  # noqa: BLE001 - optional metadata
            workspace_id = ""
    except AuthError:
        raise
    except Exception as exc:  # noqa: BLE001
        from databricks.sdk.errors import PermissionDenied, Unauthenticated

        msg = public_sdk_message(
            exc,
            subject="Could not load workspace details.",
            hint="Check the CLI profile or App user authorization.",
        )
        if isinstance(exc, (PermissionDenied, Unauthenticated)):
            raise WorkspacePermissionError(msg) from None
        raise WorkspaceError(msg) from None

    host = _workspace_host(client)
    name = ""
    if host:
        # Host like https://dbc-xxxx.cloud.databricks.com → use first label as display name.
        bare = host.replace("https://", "").replace("http://", "").split("/")[0]
        name = bare.split(".")[0] if bare else ""

    return {
        "status": "ok",
        "host": host or None,
        "name": name or None,
        "workspace_id": workspace_id or None,
        "cloud_provider": _cloud_provider(host) if host else None,
        "authentication": "Databricks user identity",
        "signed_in_user": identity.get("email") or identity.get("display_name"),
        "display_name": identity.get("display_name"),
        "email": identity.get("email"),
        "groups": groups,
    }
