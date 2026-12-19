"""Read-only Databricks asset discovery helpers.

No Flask imports. Pass an auth dict: ``{"user": token}`` or ``{"app": "sp"}``.
Each list_* returns an ``AssetPage`` with normalized ``Asset`` records.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Iterable

from databricks.sdk.errors import (
    NotFound,
    PermissionDenied,
    ResourceDoesNotExist,
    Unauthenticated,
)

from platform_databricks._errors import public_sdk_message
from platform_databricks.auth import HOST_ENV, parse_auth
from platform_databricks.client import client_for

_SUBJECT = "Could not list Databricks assets."
_HINT = "Check permissions for the signed-in user or CLI profile."


class AssetError(Exception):
    """Asset discovery failed. Message is safe to show."""

    status = 502


class AssetPermissionError(AssetError):
    """Caller lacks permission for this discovery."""

    status = 403


class AssetNotFound(AssetError):
    """Parent catalog/schema or resource does not exist."""

    status = 404


class AssetUnsupported(AssetError):
    """Discovery is not available in this workspace."""

    status = 501


class AssetConfigError(AssetError):
    """Required parent identifiers are missing or invalid."""

    status = 400


@dataclass(frozen=True)
class Asset:
    id: str
    name: str
    type: str
    metadata: dict[str, Any] = field(default_factory=dict)
    url: str | None = None


@dataclass(frozen=True)
class AssetPage:
    items: list[Asset]
    next_page_token: str | None = None


def _translate(exc: BaseException, *, subject: str = _SUBJECT) -> AssetError:
    msg = public_sdk_message(exc, subject=subject, hint=_HINT)
    if isinstance(exc, (PermissionDenied, Unauthenticated)):
        return AssetPermissionError(msg)
    if isinstance(exc, (NotFound, ResourceDoesNotExist)):
        return AssetNotFound(msg)
    return AssetError(msg)


def _host(client) -> str:
    host = (os.environ.get(HOST_ENV) or "").strip().rstrip("/")
    if host:
        return host
    cfg = getattr(client, "config", None)
    raw = getattr(cfg, "host", None) if cfg is not None else None
    return (raw or "").strip().rstrip("/")


def _str(value: Any) -> str:
    if value is None:
        return ""
    return str(getattr(value, "value", value) or "").strip()


def _attr(obj: Any, *names: str, default: Any = None) -> Any:
    for name in names:
        if obj is None:
            return default
        if isinstance(obj, dict):
            if name in obj and obj[name] is not None:
                return obj[name]
            continue
        val = getattr(obj, name, None)
        if val is not None:
            return val
    return default


def _page_size(page_size: int | None, default: int = 50) -> int:
    try:
        size = int(page_size) if page_size is not None else default
    except (TypeError, ValueError) as exc:
        raise AssetConfigError("page_size must be a positive integer.") from exc
    if size < 1:
        raise AssetConfigError("page_size must be a positive integer.")
    return min(size, 200)


def _require_name(value: str | None, field: str) -> str:
    name = (value or "").strip()
    if not name:
        raise AssetConfigError(f"{field} is required.")
    return name


def _take_page(iterable: Iterable[Any], page_size: int) -> tuple[list[Any], str | None]:
    """Take up to page_size items. next_page_token is None (iterator APIs hide tokens)."""
    items: list[Any] = []
    for i, item in enumerate(iterable):
        if i >= page_size:
            break
        items.append(item)
    return items, None


def _client(auth: dict):
    kind, token = parse_auth(auth)
    return client_for(kind, token)


def _asset(
    *,
    id: str,
    name: str,
    type: str,
    metadata: dict[str, Any] | None = None,
    url: str | None = None,
) -> Asset:
    return Asset(id=id or name, name=name or id, type=type, metadata=metadata or {}, url=url)


def _identity_email(client) -> str:
    try:
        me = client.current_user.me()
    except Exception as exc:  # noqa: BLE001
        raise _translate(exc, subject="Could not resolve the signed-in user.") from None
    from platform_databricks.user import identity_from_user

    return (identity_from_user(me).get("email") or "").strip().lower()


def _owner_matches(owner: str, me_email: str) -> bool:
    if not me_email:
        return False
    return (owner or "").strip().lower() == me_email


def apply_asset_filter(page: AssetPage, asset_filter: str | None, me_email: str) -> AssetPage:
    """Tag and optionally trim assets per YAML filter.

    - ``owner_or_can_use`` / ``owner_or_can_run``: keep items visible via list APIs.
      Tag ``permission`` as ``owner`` when owner matches the signed-in user, else
      ``can_use`` / ``can_run`` (list visibility implies usable/runnable for v1).
    - ``current_user``: keep only assets owned by / belonging to the signed-in user
      (notebooks already scoped to ``/Users/<email>/``).
    """
    if not asset_filter:
        return page
    me = (me_email or "").strip().lower()
    can_perm = "can_run" if asset_filter == "owner_or_can_run" else "can_use"
    out: list[Asset] = []
    for item in page.items:
        meta = dict(item.metadata or {})
        owner = _str(meta.get("owner"))
        if asset_filter == "current_user":
            # Notebooks under the user folder are already current-user scoped.
            if meta.get("user_scoped") or _owner_matches(owner, me):
                meta["permission"] = "owner"
                out.append(
                    Asset(id=item.id, name=item.name, type=item.type, metadata=meta, url=item.url)
                )
            continue
        if asset_filter in ("owner_or_can_use", "owner_or_can_run"):
            meta["permission"] = "owner" if _owner_matches(owner, me) else can_perm
            out.append(
                Asset(id=item.id, name=item.name, type=item.type, metadata=meta, url=item.url)
            )
            continue
        out.append(item)
    return AssetPage(items=out, next_page_token=page.next_page_token)


# ---- discovery functions --------------------------------------------------------


def list_genie_spaces(
    auth: dict, *, page_token: str | None = None, page_size: int | None = 50
) -> AssetPage:
    size = _page_size(page_size)
    client = _client(auth)
    host = _host(client)
    try:
        response = client.genie.list_spaces(page_size=size, page_token=page_token or None)
    except Exception as exc:  # noqa: BLE001
        raise _translate(exc, subject="Could not list Genie spaces.") from None
    spaces = list(_attr(response, "spaces", default=[]) or [])
    items = []
    for space in spaces:
        sid = _str(_attr(space, "space_id", "id"))
        title = _str(_attr(space, "title", "name")) or sid
        meta = {
            "description": _str(_attr(space, "description")),
            "owner": _str(_attr(space, "owner", "created_by")),
        }
        url = f"{host}/genie/rooms/{sid}" if host and sid else None
        items.append(_asset(id=sid, name=title, type="genie_space", metadata=meta, url=url))
    return AssetPage(items=items, next_page_token=_str(_attr(response, "next_page_token")) or None)


def list_dashboards(
    auth: dict, *, page_token: str | None = None, page_size: int | None = 50
) -> AssetPage:
    size = _page_size(page_size)
    client = _client(auth)
    host = _host(client)
    try:
        raw, _ = _take_page(
            client.lakeview.list(page_size=size, page_token=page_token or None),
            size,
        )
    except Exception as exc:  # noqa: BLE001
        raise _translate(exc, subject="Could not list dashboards.") from None
    items = []
    for dash in raw:
        did = _str(_attr(dash, "dashboard_id", "id"))
        name = _str(_attr(dash, "display_name", "name")) or did
        meta = {
            "description": _str(_attr(dash, "description")),
            "owner": _str(_attr(dash, "owner", "create_time")),
            "status": _str(_attr(dash, "lifecycle_state", "status")) or "Published",
        }
        url = f"{host}/dashboardsv3/{did}" if host and did else None
        items.append(_asset(id=did, name=name, type="dashboard", metadata=meta, url=url))
    return AssetPage(items=items, next_page_token=None)


def list_agents(
    auth: dict, *, page_token: str | None = None, page_size: int | None = 50
) -> AssetPage:
    """List Mosaic AI serving endpoints (agent / model serving)."""
    size = _page_size(page_size)
    client = _client(auth)
    host = _host(client)
    try:
        raw, _ = _take_page(client.serving_endpoints.list(), size)
    except Exception as exc:  # noqa: BLE001
        raise _translate(exc, subject="Could not list agents.") from None
    items = []
    for ep in raw:
        name = _str(_attr(ep, "name"))
        eid = name
        state = _attr(ep, "state")
        ready = _str(_attr(state, "ready", "config_update")) if state else ""
        meta = {
            "description": _str(_attr(ep, "creator", "description")),
            "owner": _str(_attr(ep, "creator")),
            "status": ready or "Online",
        }
        url = f"{host}/ml/endpoints/{name}" if host and name else None
        items.append(_asset(id=eid, name=name, type="agent", metadata=meta, url=url))
    return AssetPage(items=items, next_page_token=None)


def list_sql_warehouses(
    auth: dict, *, page_token: str | None = None, page_size: int | None = 50
) -> AssetPage:
    size = _page_size(page_size)
    client = _client(auth)
    host = _host(client)
    try:
        raw, _ = _take_page(
            client.warehouses.list(page_size=size, page_token=page_token or None),
            size,
        )
    except Exception as exc:  # noqa: BLE001
        raise _translate(exc, subject="Could not list SQL warehouses.") from None
    items = []
    for wh in raw:
        wid = _str(_attr(wh, "id"))
        name = _str(_attr(wh, "name")) or wid
        state = _str(_attr(wh, "state"))
        cluster_size = _str(_attr(wh, "cluster_size", "warehouse_type"))
        meta = {
            "description": cluster_size,
            "owner": _str(_attr(wh, "creator_name", "owner")),
            "status": state or "Unknown",
            "state": state,
        }
        url = f"{host}/sql/warehouses/{wid}" if host and wid else None
        items.append(_asset(id=wid, name=name, type="sql_warehouse", metadata=meta, url=url))
    return AssetPage(items=items, next_page_token=None)


def list_ai_search(
    auth: dict, *, page_token: str | None = None, page_size: int | None = 50
) -> AssetPage:
    """List Vector Search endpoints (indexes require an endpoint parent)."""
    size = _page_size(page_size)
    client = _client(auth)
    host = _host(client)
    try:
        raw, _ = _take_page(
            client.vector_search_endpoints.list_endpoints(page_token=page_token or None),
            size,
        )
    except Exception as exc:  # noqa: BLE001
        raise _translate(exc, subject="Could not list AI Search endpoints.") from None
    items = []
    for ep in raw:
        name = _str(_attr(ep, "name"))
        eid = name
        state = _str(_attr(ep, "endpoint_status", "status"))
        if not state:
            status_obj = _attr(ep, "endpoint_status")
            state = _str(_attr(status_obj, "state", "message")) if status_obj else ""
        meta = {
            "description": _str(_attr(ep, "endpoint_type", "description")),
            "owner": _str(_attr(ep, "creator", "owner")),
            "status": state or "Online",
        }
        url = f"{host}/vector-search/endpoints/{name}" if host and name else None
        items.append(_asset(id=eid, name=name, type="ai_search", metadata=meta, url=url))
    return AssetPage(items=items, next_page_token=None)


def list_pipelines(
    auth: dict, *, page_token: str | None = None, page_size: int | None = 50
) -> AssetPage:
    size = _page_size(page_size)
    client = _client(auth)
    host = _host(client)
    try:
        raw, _ = _take_page(
            client.pipelines.list_pipelines(max_results=size, page_token=page_token or None),
            size,
        )
    except Exception as exc:  # noqa: BLE001
        raise _translate(exc, subject="Could not list pipelines.") from None
    items = []
    for pipe in raw:
        pid = _str(_attr(pipe, "pipeline_id", "id"))
        name = _str(_attr(pipe, "name")) or pid
        state = _str(_attr(pipe, "state"))
        meta = {
            "description": _str(_attr(pipe, "cause", "description")) or "Lakeflow Pipeline",
            "owner": _str(_attr(pipe, "creator_user_name", "owner")),
            "status": state or "Unknown",
        }
        url = f"{host}/pipelines/{pid}" if host and pid else None
        items.append(_asset(id=pid, name=name, type="pipeline", metadata=meta, url=url))
    return AssetPage(items=items, next_page_token=None)


def list_jobs(
    auth: dict, *, page_token: str | None = None, page_size: int | None = 50
) -> AssetPage:
    size = _page_size(page_size)
    client = _client(auth)
    host = _host(client)
    try:
        raw, _ = _take_page(
            client.jobs.list(limit=size, page_token=page_token or None),
            size,
        )
    except Exception as exc:  # noqa: BLE001
        raise _translate(exc, subject="Could not list jobs.") from None
    items = []
    for job in raw:
        jid = _str(_attr(job, "job_id", "id"))
        settings = _attr(job, "settings")
        name = _str(_attr(settings, "name")) if settings else ""
        if not name:
            name = jid
        meta = {
            "description": "Databricks Job",
            "owner": _str(_attr(job, "creator_user_name", "owner")),
            "status": "Active",
        }
        url = f"{host}/jobs/{jid}" if host and jid else None
        items.append(_asset(id=jid, name=name, type="job", metadata=meta, url=url))
    return AssetPage(items=items, next_page_token=None)


def _normalize_workspace_path(path: str) -> str:
    raw = (path or "").strip().replace("\\", "/")
    if not raw:
        return ""
    while "//" in raw:
        raw = raw.replace("//", "/")
    if raw != "/" and raw.endswith("/"):
        raw = raw.rstrip("/")
    return raw


def _user_home(me_email: str) -> str:
    return f"/Users/{me_email}"


def _resolve_workspace_folder(folder_path: str | None, me_email: str) -> str:
    """Resolve and confine folder_path under ``/Users/<email>``."""
    home = _user_home(me_email)
    requested = _normalize_workspace_path(folder_path or "")
    if not requested or requested in (".", "/"):
        return home
    if not requested.startswith("/"):
        requested = f"{home}/{requested.lstrip('/')}"
    requested = _normalize_workspace_path(requested)
    if requested != home and not requested.startswith(home + "/"):
        raise AssetConfigError("folder_path must be under the signed-in user home folder.")
    return requested


def list_workspace(
    auth: dict,
    *,
    folder_path: str | None = None,
    page_token: str | None = None,
    page_size: int | None = 50,
) -> AssetPage:
    """List one level of folders and notebooks under the signed-in user home.

    Optional ``folder_path`` must stay under ``/Users/<email>/``. No deep recursion.
    """
    del page_token  # Workspace list API is path-scoped; tokens unused in v1.
    size = _page_size(page_size)
    client = _client(auth)
    host = _host(client)
    me_email = _identity_email(client)
    if not me_email:
        raise AssetConfigError("Signed-in user email is required to list workspace.")
    path = _resolve_workspace_folder(folder_path, me_email)
    try:
        entries = list(client.workspace.list(path) or [])
    except Exception as exc:  # noqa: BLE001
        # Missing user folder is empty, not fatal.
        if path == _user_home(me_email):
            return AssetPage(items=[], next_page_token=None)
        raise _translate(exc, subject="Could not list workspace.") from None

    items: list[Asset] = []
    for obj in entries:
        if len(items) >= size:
            break
        obj_path = _str(_attr(obj, "path"))
        obj_type = _str(_attr(obj, "object_type")).upper()
        name = obj_path.rsplit("/", 1)[-1] if obj_path else ""
        if not name:
            continue
        if obj_type in ("DIRECTORY", "REPO"):
            meta = {
                "description": obj_path,
                "owner": me_email,
                "status": "Folder",
                "path": obj_path,
                "folder_path": path,
                "user_scoped": True,
                "permission": "owner",
            }
            url = f"{host}#folder{obj_path}" if host and obj_path else None
            items.append(
                _asset(id=obj_path, name=name, type="folder", metadata=meta, url=url)
            )
            continue
        if obj_type != "NOTEBOOK":
            continue
        meta = {
            "description": obj_path,
            "owner": me_email,
            "status": "Notebook",
            "path": obj_path,
            "folder_path": path,
            "user_scoped": True,
            "permission": "owner",
        }
        url = f"{host}#notebook{obj_path}" if host and obj_path else None
        items.append(
            _asset(id=obj_path or name, name=name, type="notebook", metadata=meta, url=url)
        )
    return AssetPage(items=items, next_page_token=None)


def list_notebooks(
    auth: dict, *, page_token: str | None = None, page_size: int | None = 50
) -> AssetPage:
    """Deprecated alias: one-level workspace listing at the user home."""
    return list_workspace(auth, folder_path=None, page_token=page_token, page_size=page_size)


def list_pipelines_jobs(
    auth: dict, *, page_token: str | None = None, page_size: int | None = 50
) -> AssetPage:
    """Merged pipelines + jobs page for the Workforce category.

    ACL lookups per asset are skipped in v1: items returned by list APIs are ones
    the caller can already see; ``apply_asset_filter(..., owner_or_can_run)`` tags
    ``permission`` as ``owner`` or ``can_run``.
    """
    size = _page_size(page_size)
    # Fetch up to size from each source, then trim the merge.
    half = max(1, size)
    pipes = list_pipelines(auth, page_token=page_token, page_size=half)
    jobs = list_jobs(auth, page_token=None, page_size=half)
    merged = list(pipes.items) + list(jobs.items)
    return AssetPage(items=merged[:size], next_page_token=None)


def list_catalogs(
    auth: dict, *, page_token: str | None = None, page_size: int | None = 50
) -> AssetPage:
    size = _page_size(page_size)
    client = _client(auth)
    host = _host(client)
    try:
        raw, _ = _take_page(
            client.catalogs.list(max_results=size, page_token=page_token or None),
            size,
        )
    except Exception as exc:  # noqa: BLE001
        raise _translate(exc, subject="Could not list catalogs.") from None
    items = []
    for cat in raw:
        name = _str(_attr(cat, "name"))
        meta = {
            "catalog_name": name,
            "description": _str(_attr(cat, "comment", "description")),
            "owner": _str(_attr(cat, "owner")),
            "status": _str(_attr(cat, "catalog_type", "securable_kind")) or "Managed",
        }
        url = f"{host}/explore/data/{name}" if host and name else None
        items.append(_asset(id=name, name=name, type="catalog", metadata=meta, url=url))
    return AssetPage(items=items, next_page_token=None)


def list_schemas(
    auth: dict,
    *,
    catalog_name: str,
    page_token: str | None = None,
    page_size: int | None = 50,
) -> AssetPage:
    catalog = _require_name(catalog_name, "catalog_name")
    size = _page_size(page_size)
    client = _client(auth)
    host = _host(client)
    try:
        raw, _ = _take_page(
            client.schemas.list(
                catalog_name=catalog, max_results=size, page_token=page_token or None
            ),
            size,
        )
    except Exception as exc:  # noqa: BLE001
        raise _translate(exc, subject="Could not list schemas.") from None
    items = []
    for schema in raw:
        name = _str(_attr(schema, "name"))
        full = f"{catalog}.{name}" if name else catalog
        meta = {
            "catalog_name": catalog,
            "schema_name": name,
            "description": _str(_attr(schema, "comment", "description")),
            "owner": _str(_attr(schema, "owner")),
            "status": "Active",
        }
        url = f"{host}/explore/data/{catalog}/{name}" if host and name else None
        items.append(_asset(id=full, name=name, type="schema", metadata=meta, url=url))
    return AssetPage(items=items, next_page_token=None)


def list_tables(
    auth: dict,
    *,
    catalog_name: str,
    schema_name: str,
    page_token: str | None = None,
    page_size: int | None = 50,
) -> AssetPage:
    catalog = _require_name(catalog_name, "catalog_name")
    schema = _require_name(schema_name, "schema_name")
    size = _page_size(page_size)
    client = _client(auth)
    host = _host(client)
    try:
        iterable = client.tables.list(
            catalog_name=catalog,
            schema_name=schema,
            max_results=size,
            page_token=page_token or None,
            omit_columns=True,
        )
    except Exception as exc:  # noqa: BLE001
        raise _translate(exc, subject="Could not list tables.") from None
    items = []
    for table in iterable:
        table_type = _str(_attr(table, "table_type", "securable_kind")) or "Managed"
        if table_type.upper() == "METRIC_VIEW":
            continue
        name = _str(_attr(table, "name"))
        full = _str(_attr(table, "full_name")) or f"{catalog}.{schema}.{name}"
        meta = {
            "catalog_name": catalog,
            "schema_name": schema,
            "catalog_schema": f"{catalog}.{schema}",
            "description": _str(_attr(table, "comment", "description")),
            "owner": _str(_attr(table, "owner")),
            "status": table_type,
        }
        url = f"{host}/explore/data/{catalog}/{schema}/{name}" if host and name else None
        items.append(_asset(id=full, name=name, type="table", metadata=meta, url=url))
        if len(items) >= size:
            break
    return AssetPage(items=items, next_page_token=None)


def list_metric_views(
    auth: dict,
    *,
    catalog_name: str,
    schema_name: str,
    page_token: str | None = None,
    page_size: int | None = 50,
) -> AssetPage:
    """List Unity Catalog metric views in a schema (Tables API, ``METRIC_VIEW`` only)."""
    catalog = _require_name(catalog_name, "catalog_name")
    schema = _require_name(schema_name, "schema_name")
    size = _page_size(page_size)
    client = _client(auth)
    host = _host(client)
    try:
        iterable = client.tables.list(
            catalog_name=catalog,
            schema_name=schema,
            max_results=size,
            page_token=page_token or None,
            omit_columns=True,
        )
    except Exception as exc:  # noqa: BLE001
        raise _translate(exc, subject="Could not list metric views.") from None
    items = []
    for table in iterable:
        table_type = _str(_attr(table, "table_type", "securable_kind"))
        if table_type.upper() != "METRIC_VIEW":
            continue
        name = _str(_attr(table, "name"))
        full = _str(_attr(table, "full_name")) or f"{catalog}.{schema}.{name}"
        meta = {
            "catalog_name": catalog,
            "schema_name": schema,
            "catalog_schema": f"{catalog}.{schema}",
            "description": _str(_attr(table, "comment", "description")),
            "owner": _str(_attr(table, "owner")),
            "status": "METRIC_VIEW",
        }
        url = f"{host}/explore/data/{catalog}/{schema}/{name}" if host and name else None
        items.append(_asset(id=full, name=name, type="metric_view", metadata=meta, url=url))
        if len(items) >= size:
            break
    return AssetPage(items=items, next_page_token=None)


def list_volumes(
    auth: dict,
    *,
    catalog_name: str,
    schema_name: str,
    page_token: str | None = None,
    page_size: int | None = 50,
) -> AssetPage:
    catalog = _require_name(catalog_name, "catalog_name")
    schema = _require_name(schema_name, "schema_name")
    size = _page_size(page_size)
    client = _client(auth)
    host = _host(client)
    try:
        raw, _ = _take_page(
            client.volumes.list(
                catalog_name=catalog,
                schema_name=schema,
                max_results=size,
                page_token=page_token or None,
            ),
            size,
        )
    except Exception as exc:  # noqa: BLE001
        raise _translate(exc, subject="Could not list volumes.") from None
    items = []
    for vol in raw:
        name = _str(_attr(vol, "name"))
        full = _str(_attr(vol, "full_name")) or f"{catalog}.{schema}.{name}"
        meta = {
            "catalog_name": catalog,
            "schema_name": schema,
            "catalog_schema": f"{catalog}.{schema}",
            "description": _str(_attr(vol, "comment", "description")),
            "owner": _str(_attr(vol, "owner")),
            "status": _str(_attr(vol, "volume_type")) or "Managed",
        }
        url = f"{host}/explore/data/{catalog}/{schema}/{name}" if host and name else None
        items.append(_asset(id=full, name=name, type="volume", metadata=meta, url=url))
    return AssetPage(items=items, next_page_token=None)


def list_functions(
    auth: dict,
    *,
    catalog_name: str,
    schema_name: str,
    page_token: str | None = None,
    page_size: int | None = 50,
) -> AssetPage:
    catalog = _require_name(catalog_name, "catalog_name")
    schema = _require_name(schema_name, "schema_name")
    size = _page_size(page_size)
    client = _client(auth)
    host = _host(client)
    try:
        raw, _ = _take_page(
            client.functions.list(
                catalog_name=catalog,
                schema_name=schema,
                max_results=size,
                page_token=page_token or None,
            ),
            size,
        )
    except Exception as exc:  # noqa: BLE001
        raise _translate(exc, subject="Could not list functions.") from None
    items = []
    for fn in raw:
        name = _str(_attr(fn, "name"))
        full = _str(_attr(fn, "full_name")) or f"{catalog}.{schema}.{name}"
        meta = {
            "catalog_name": catalog,
            "schema_name": schema,
            "catalog_schema": f"{catalog}.{schema}",
            "description": _str(_attr(fn, "comment", "description")),
            "owner": _str(_attr(fn, "owner")),
            "status": "Active",
        }
        url = f"{host}/explore/data/{catalog}/{schema}/{name}" if host and name else None
        items.append(_asset(id=full, name=name, type="function", metadata=meta, url=url))
    return AssetPage(items=items, next_page_token=None)


def list_models(
    auth: dict,
    *,
    catalog_name: str,
    schema_name: str,
    page_token: str | None = None,
    page_size: int | None = 50,
) -> AssetPage:
    catalog = _require_name(catalog_name, "catalog_name")
    schema = _require_name(schema_name, "schema_name")
    size = _page_size(page_size)
    client = _client(auth)
    host = _host(client)
    try:
        raw, _ = _take_page(
            client.registered_models.list(
                catalog_name=catalog,
                schema_name=schema,
                max_results=size,
                page_token=page_token or None,
            ),
            size,
        )
    except Exception as exc:  # noqa: BLE001
        raise _translate(exc, subject="Could not list models.") from None
    items = []
    for model in raw:
        name = _str(_attr(model, "name"))
        full = _str(_attr(model, "full_name")) or f"{catalog}.{schema}.{name}"
        meta = {
            "catalog_name": catalog,
            "schema_name": schema,
            "catalog_schema": f"{catalog}.{schema}",
            "description": _str(_attr(model, "comment", "description")),
            "owner": _str(_attr(model, "owner")),
            "status": "Registered",
        }
        url = f"{host}/explore/data/{catalog}/{schema}/{name}" if host and name else None
        items.append(_asset(id=full, name=name, type="model", metadata=meta, url=url))
    return AssetPage(items=items, next_page_token=None)


def asset_to_dict(asset: Asset) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": asset.id,
        "name": asset.name,
        "type": asset.type,
    }
    if asset.metadata:
        out["metadata"] = dict(asset.metadata)
    if asset.url:
        out["url"] = asset.url
    return out


def page_to_dict(page: AssetPage) -> dict[str, Any]:
    return {
        "items": [asset_to_dict(a) for a in page.items],
        "next_page_token": page.next_page_token,
    }
