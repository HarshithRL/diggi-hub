"""YAML-driven Databricks connector: overview tree + lazy asset discovery."""

from __future__ import annotations

from typing import Any, Callable

from config import load_databricks_connector
from config.loader import ALLOWED_PARENT_FIELDS
from platform_databricks import (
    AssetConfigError,
    AssetError,
    AssetNotFound,
    AssetPermissionError,
    AssetUnsupported,
    WorkspaceError,
    WorkspacePermissionError,
    apply_asset_filter,
    asset_to_dict,
    get_workspace_details,
    list_agents,
    list_ai_search,
    list_catalogs,
    list_functions,
    list_genie_spaces,
    list_metric_views,
    list_models,
    list_pipelines_jobs,
    list_schemas,
    list_tables,
    list_volumes,
    list_workspace,
)

DISCOVERY: dict[str, Callable[..., Any]] = {
    "catalogs": list_catalogs,
    "schemas": list_schemas,
    "tables": list_tables,
    "functions": list_functions,
    "volumes": list_volumes,
    "models": list_models,
    "metric_views": list_metric_views,
    "genie_spaces": list_genie_spaces,
    "ai_search": list_ai_search,
    "agents": list_agents,
    "workspace": list_workspace,
    "pipelines_jobs": list_pipelines_jobs,
}


class ConnectorError(Exception):
    """Connector-level failure with an HTTP status."""

    status = 500

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        if status is not None:
            self.status = status


class CategoryNotFound(ConnectorError):
    status = 404


class BadRequest(ConnectorError):
    status = 400


def _enabled_nodes(categories: list[dict]) -> list[dict]:
    """Return enabled roots, pruning disabled nodes and their descendants."""
    out: list[dict] = []
    for node in categories or []:
        if not node.get("enabled", True):
            continue
        copy = dict(node)
        children = node.get("children")
        if children:
            copy["children"] = _enabled_nodes(children)
        out.append(copy)
    return out


def _index_nodes(nodes: list[dict], index: dict[str, dict] | None = None) -> dict[str, dict]:
    index = index if index is not None else {}
    for node in nodes:
        index[node["key"]] = node
        children = node.get("children") or []
        if children:
            _index_nodes(children, index)
    return index


def _tree_for_overview(nodes: list[dict]) -> dict[str, Any]:
    """Build overview assets map with explicit ``order`` (Flask may sort JSON keys)."""
    tree: dict[str, Any] = {}
    order: list[str] = []
    for node in nodes:
        key = node["key"]
        order.append(key)
        entry: dict[str, Any] = {
            "label": node["label"],
            "discoverable": bool(node.get("discovery")),
        }
        if node.get("discovery"):
            entry["status"] = "not_loaded"
        if node.get("filter"):
            entry["filter"] = node["filter"]
        parent_fields = node.get("parent_fields")
        if parent_fields:
            entry["parent_fields"] = list(parent_fields)
        children = node.get("children") or []
        if children:
            child_tree = _tree_for_overview(children)
            entry["children"] = child_tree
        tree[key] = entry
    tree["order"] = order
    return tree


class DatabricksConnector:
    """Request-scoped connector: validated YAML + user auth + package discovery."""

    def __init__(self, auth: dict, config: dict | None = None):
        self.auth = auth
        self.config = config if config is not None else load_databricks_connector()
        self._enabled = _enabled_nodes(list(self.config.get("categories") or []))
        self._by_key = _index_nodes(self._enabled)
        self._me_email = ""

    def _signed_in_email(self) -> str:
        if self._me_email:
            return self._me_email
        try:
            details = get_workspace_details(self.auth)
            self._me_email = (
                (details.get("email") or details.get("signed_in_user") or "").strip().lower()
            )
        except Exception:  # noqa: BLE001
            self._me_email = ""
        return self._me_email

    def get_overview(self) -> dict[str, Any]:
        workspace: dict[str, Any]
        try:
            if self.config.get("workspace_details", True):
                workspace = get_workspace_details(self.auth)
                self._me_email = (
                    (workspace.get("email") or workspace.get("signed_in_user") or "")
                    .strip()
                    .lower()
                )
            else:
                workspace = {"status": "ok"}
        except WorkspacePermissionError as exc:
            workspace = {"status": "forbidden", "error": str(exc)}
        except WorkspaceError as exc:
            workspace = {"status": "error", "error": str(exc)}
        except Exception:  # noqa: BLE001
            workspace = {"status": "error", "error": "Could not load workspace details."}

        return {
            "connector": "databricks",
            "label": self.config.get("label") or "Databricks",
            "workspace": workspace,
            "assets": _tree_for_overview(self._enabled),
        }

    def get_assets(
        self,
        category_key: str,
        *,
        parent: dict[str, str] | None = None,
        page_token: str | None = None,
        page_size: int | None = 50,
    ) -> dict[str, Any]:
        key = (category_key or "").strip()
        node = self._by_key.get(key)
        if node is None:
            raise CategoryNotFound(f"Unknown or disabled category '{key}'.")
        discovery = node.get("discovery")
        if not discovery:
            raise BadRequest(f"Category '{key}' is not discoverable.")
        fn = DISCOVERY.get(discovery)
        if fn is None:
            raise ConnectorError(f"Discovery '{discovery}' is not registered.", status=501)

        parent = parent or {}
        required = list(node.get("parent_fields") or [])
        missing = [f for f in required if not (parent.get(f) or "").strip()]
        if missing:
            raise BadRequest(f"Missing required parent field(s): {', '.join(missing)}.")

        kwargs: dict[str, Any] = {
            "page_token": page_token or None,
            "page_size": page_size,
        }
        for field in required:
            kwargs[field] = parent[field].strip()
        # Forward optional allowlisted parent keys (e.g. folder_path for workspace).
        for field, value in parent.items():
            if field in required or field not in ALLOWED_PARENT_FIELDS:
                continue
            stripped = (value or "").strip()
            if stripped:
                kwargs[field] = stripped

        label = node["label"]
        try:
            page = fn(self.auth, **kwargs)
            filt = node.get("filter")
            if filt:
                page = apply_asset_filter(page, filt, self._signed_in_email())
        except AssetConfigError as exc:
            raise BadRequest(str(exc)) from None
        except AssetPermissionError as exc:
            return self._asset_payload(key, label, status="forbidden", error=str(exc))
        except AssetUnsupported as exc:
            return self._asset_payload(key, label, status="unsupported", error=str(exc))
        except AssetNotFound as exc:
            raise CategoryNotFound(str(exc)) from None
        except AssetError as exc:
            return self._asset_payload(key, label, status="error", error=str(exc))

        items = [asset_to_dict(a) for a in page.items]
        status = "empty" if not items else "ok"
        return self._asset_payload(
            key,
            label,
            status=status,
            items=items,
            next_page_token=page.next_page_token,
        )

    @staticmethod
    def _asset_payload(
        key: str,
        label: str,
        *,
        status: str,
        items: list[dict] | None = None,
        next_page_token: str | None = None,
        error: str | None = None,
    ) -> dict[str, Any]:
        entry: dict[str, Any] = {
            "label": label,
            "status": status,
        }
        if items is not None:
            entry["items"] = items
            entry["next_page_token"] = next_page_token
        if error:
            entry["error"] = error
        return {
            "connector": "databricks",
            "assets": {key: entry},
        }
