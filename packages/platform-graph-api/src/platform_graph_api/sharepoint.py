"""SharePoint client over Microsoft Graph for known tasks (e.g. gov-sharepoint-volume).

Caller passes auth (GraphTokenProvider or any with acquire_token() -> str) and task.
Only the gov-sharepoint-volume task is supported in v1 (site/folder from config).
All network calls use timeout; errors are safe (codes only); no secrets in output.
"""

from __future__ import annotations

import os
import time
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import quote

import requests
import yaml

from .auth import GraphTokenProvider
from .errors import (
    FileDownloadError,
    GraphAPIError,
    GraphAuthError,
    GraphPermissionError,
    SharePointNotFound,
)

GRAPH_BASE = "https://graph.microsoft.com/v1.0"
TIMEOUT = 30
DOWNLOAD_TIMEOUT = (30, 300)  # (connect, read) seconds; a 1 GB file needs a long read window
MAX_RETRIES = 3

CONFIG_ENV = "PLATFORM_GRAPH_API_CONFIG"

# Fallback when PLATFORM_GRAPH_API_CONFIG is unset
_FALLBACK_TASK_PATHS = {
    "gov-sharepoint-volume": {
        "host": "etexgroup.sharepoint.com",
        "site_path": "/teams/etex-rpa",
        "folder_path": (
            "Data Science/PROJECTS/Copilot Dashboard/2 Stakeholder Inputs/Data"
        ),
    }
}


def _load_task_paths() -> dict[str, dict[str, str]]:
    """Load task paths from yml if PLATFORM_GRAPH_API_CONFIG is set, else fallback."""
    path = os.environ.get(CONFIG_ENV)
    if not path:
        return _FALLBACK_TASK_PATHS
    try:
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        sp = data.get("sharepoint", {})
        tasks: dict[str, dict[str, str]] = {}
        for task_name, cfg in sp.items():
            if isinstance(cfg, dict) and "site_path" in cfg and "folder_path" in cfg:
                tasks[task_name] = {
                    "host": sp.get("host", "etexgroup.sharepoint.com"),
                    "site_path": cfg["site_path"],
                    "folder_path": cfg["folder_path"],
                }
        return tasks or _FALLBACK_TASK_PATHS
    except Exception:
        return _FALLBACK_TASK_PATHS


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "Accept": "application/json"}


def _retry_after_seconds(value: str | None) -> float:
    """Retry-After is either delay-seconds or an HTTP date. Anything unparseable waits 1 s."""
    if not value:
        return 1.0
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    try:
        when = parsedate_to_datetime(value)
        return max(0.0, when.timestamp() - time.time())
    except (TypeError, ValueError):
        return 1.0


def _get(url: str, token: str, params: dict | None = None) -> dict[str, Any]:
    for attempt in range(MAX_RETRIES):
        try:
            resp = requests.get(url, headers=_headers(token), params=params, timeout=TIMEOUT)
        except requests.RequestException as exc:
            raise GraphAPIError(f"network error: {type(exc).__name__}") from None
        if resp.status_code == 429:
            time.sleep(_retry_after_seconds(resp.headers.get("Retry-After")))
            continue
        if resp.status_code in (502, 503, 504) and attempt < MAX_RETRIES - 1:
            time.sleep(1)
            continue
        if resp.status_code == 403:
            raise GraphPermissionError("insufficient permissions")
        if resp.status_code == 404:
            raise SharePointNotFound("resource not found")
        if not resp.ok:
            raise GraphAPIError(f"api error: {resp.status_code}")
        return resp.json()
    raise GraphAPIError("max retries exceeded")


def resolve_site(host: str, site_path: str, token: str) -> str:
    """Return site id for https://{host}{site_path}."""
    url = f"{GRAPH_BASE}/sites/{host}:{quote(site_path)}"
    data = _get(url, token)
    return data["id"]


def resolve_drive(site_id: str, token: str, library: str | None = None) -> str:
    """Return drive id (document library)."""
    url = f"{GRAPH_BASE}/sites/{site_id}/drives"
    data = _get(url, token)
    for d in data.get("value", []):
        if d.get("driveType") == "documentLibrary":
            if library is None or d.get("name") == library:
                return d["id"]
    if data.get("value"):
        return data["value"][0]["id"]
    raise SharePointNotFound("no document library found")


LIST_SELECT = "id,name,size,lastModifiedDateTime,eTag,cTag,file"


def list_files(
    drive_id: str,
    folder_path: str,
    token: str,
    extensions: tuple[str, ...] = (".xlsx", ".xls", ".csv"),
) -> list[dict[str, Any]]:
    """List files under the folder (flat children only; not recursive).

    Each row carries the change-detection fields: eTag, cTag and the
    quickXorHash Graph reports for the content (None if Graph omits it).
    """
    encoded = quote(folder_path, safe="")
    url: str | None = f"{GRAPH_BASE}/drives/{drive_id}/root:/{encoded}:/children"
    params: dict | None = {"$select": LIST_SELECT}
    files: list[dict[str, Any]] = []
    while url:
        data = _get(url, token, params)
        params = None  # nextLink already carries the query
        for item in data.get("value", []):
            if "file" in item:
                name = item.get("name", "")
                if name.lower().endswith(extensions):
                    lmb = item.get("lastModifiedBy") or {}
                    lmb_identity = lmb.get("user") or lmb.get("application") or {}
                    files.append({
                        "id": item["id"],
                        "name": name,
                        "size": item.get("size"),
                        "lastModified": item.get("lastModifiedDateTime"),
                        "downloadUrl": item.get("@microsoft.graph.downloadUrl"),
                        "eTag": item.get("eTag"),
                        "cTag": item.get("cTag"),
                        "quickXorHash": (item.get("file") or {}).get("hashes", {}).get("quickXorHash"),
                        "lastModifiedBy": lmb_identity.get("displayName") or lmb_identity.get("id"),
                    })
        url = data.get("@odata.nextLink")
        if url and "graph.microsoft.com" not in url:
            url = None
    return files


def download_file(
    drive_id: str,
    item_id: str,
    dest: str,
    token: str,
    chunk_size: int = 8 * 1024 * 1024,
) -> int:
    """Stream one drive item to dest and return the bytes written.

    Writes only to the path given; the caller stages it, verifies the hash and renames.
    The bearer token goes to graph.microsoft.com only. requests drops the Authorization
    header when a redirect moves to another host, so the pre-signed download URL never
    receives the token. Retries 429 and 502/503/504 with Retry-After or a short sleep.
    """
    url = f"{GRAPH_BASE}/drives/{drive_id}/items/{quote(item_id, safe='')}/content"
    for attempt in range(MAX_RETRIES):
        try:
            resp = requests.get(url, headers=_headers(token), stream=True,
                                timeout=DOWNLOAD_TIMEOUT)
        except requests.RequestException as exc:
            if attempt < MAX_RETRIES - 1:
                time.sleep(1)
                continue
            raise FileDownloadError(f"network error: {type(exc).__name__}") from None
        if resp.status_code == 429:
            time.sleep(_retry_after_seconds(resp.headers.get("Retry-After")))
            continue
        if resp.status_code in (502, 503, 504) and attempt < MAX_RETRIES - 1:
            time.sleep(1)
            continue
        if resp.status_code == 403:
            raise GraphPermissionError("insufficient permissions")
        if resp.status_code == 404:
            raise SharePointNotFound("file not found")
        if not resp.ok:
            raise FileDownloadError(f"download error: {resp.status_code}")
        written = 0
        try:
            with open(dest, "wb") as fh:
                for chunk in resp.iter_content(chunk_size=chunk_size):
                    if chunk:
                        fh.write(chunk)
                        written += len(chunk)
        except requests.RequestException as exc:
            raise FileDownloadError(f"stream error: {type(exc).__name__}") from None
        finally:
            resp.close()
        return written
    raise FileDownloadError("max retries exceeded")


def list_versions(drive_id: str, item_id: str, token: str) -> list[dict[str, Any]]:
    """List SharePoint file versions newest-first (id, when, who, size)."""
    url = f"{GRAPH_BASE}/drives/{drive_id}/items/{quote(item_id, safe='')}/versions"
    versions: list[dict[str, Any]] = []
    while url:
        data = _get(url, token)
        for v in data.get("value", []):
            if v.get("id") is None:
                continue
            who = v.get("lastModifiedBy") or {}
            identity = who.get("user") or who.get("application") or {}
            versions.append({
                "id": str(v["id"]),
                "lastModified": v.get("lastModifiedDateTime"),
                "modifiedBy": identity.get("displayName"),
                "size": v.get("size"),
            })
        url = data.get("@odata.nextLink")
        if url and "graph.microsoft.com" not in url:
            url = None
    versions.sort(
        key=lambda row: (row.get("lastModified") is not None, row.get("lastModified") or ""),
        reverse=True,
    )
    for i, row in enumerate(versions):
        row["isCurrent"] = i == 0
    return versions


def sharepoint(auth: Any | None = None, task: str = "gov-sharepoint-volume"):
    """Return a SharePoint client for the task.

    If auth is None, a GraphTokenProvider is created automatically (reads GRAPH_* env).
    Task paths are loaded from PLATFORM_GRAPH_API_CONFIG yml when the env var is set.
    """
    if auth is None:
        auth = GraphTokenProvider()

    paths_map = _load_task_paths()
    if task not in paths_map:
        raise GraphAuthError(f"unknown task: {task}")
    paths = paths_map[task]

    if not hasattr(auth, "acquire_token"):
        raise GraphAuthError("auth must have acquire_token()")
    token = auth.acquire_token()

    site_id = resolve_site(paths["host"], paths["site_path"], token)
    drive_id = resolve_drive(site_id, token)

    class _SharePointClient:
        @property
        def location(self) -> dict[str, str]:
            """Resolved SharePoint location for this task (host / site_path / folder_path)."""
            return {
                "host": paths["host"],
                "site_path": paths["site_path"],
                "folder_path": paths["folder_path"],
            }

        def list_files(self, **kw):
            return list_files(drive_id, paths["folder_path"], token, **kw)

        def list_versions(self, item_id: str):
            """Version history for one drive item id (newest first)."""
            return list_versions(drive_id, item_id, token)

        def download(self, item_id: str, dest: str) -> int:
            """Stream one drive item to dest (staging path). Returns bytes written."""
            return download_file(drive_id, item_id, dest, token)

        def list_all_versions(self, **kw) -> list[dict[str, Any]]:
            """List each task file with its SharePoint version history."""
            out: list[dict[str, Any]] = []
            for f in self.list_files(**kw):
                out.append({
                    "id": f["id"],
                    "name": f["name"],
                    "size": f.get("size"),
                    "lastModified": f.get("lastModified"),
                    "versions": self.list_versions(f["id"]),
                })
            return out

        def print_all_files(self):
            """Print location + file list for the task; return the file list."""
            loc = self.location
            print(f"Task: {task}")
            print(f"Location: https://{loc['host']}{loc['site_path']}")
            print(f"  folder_path: {loc['folder_path']}")
            flist = self.list_files()
            print(f"Found {len(flist)} file(s) for task {task}:")
            for f in flist:
                print(f"  - {f['name']} ({f.get('size', 0)} bytes)")
            return flist

        def print_version_history(self, **kw):
            """Print version history for every file in the task folder; return the rows."""
            loc = self.location
            print(f"Task: {task}")
            print(f"Location: https://{loc['host']}{loc['site_path']}")
            print(f"  folder_path: {loc['folder_path']}")
            rows = self.list_all_versions(**kw)
            print(f"Version history for {len(rows)} file(s):")
            for row in rows:
                versions = row["versions"]
                print(f"\n  {row['name']}  ({len(versions)} version(s))")
                for v in versions:
                    current = "  [current]" if v.get("isCurrent") else ""
                    who = v.get("modifiedBy") or "?"
                    print(
                        f"    v{v['id']}  {v.get('lastModified')}  "
                        f"by {who}  size={v.get('size')}{current}"
                    )
            return rows

        def __repr__(self):
            return f"SharePointClient(task={task})"

    return _SharePointClient()


# Back-compat alias
sharepoint_client = sharepoint
