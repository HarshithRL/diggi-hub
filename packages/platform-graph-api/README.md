# platform-graph-api

Microsoft Graph auth (M2M / U2M placeholder) and SharePoint file listing for Etex apps. First caller: the **gov-sharepoint-volume** task (SharePoint → UC volume pull).

No Flask/FastAPI, Databricks SDK, or other `platform_*` imports. The caller passes a token provider (`acquire_token() -> str`).

```python
from platform_graph_api import GraphTokenProvider, sharepoint

auth = GraphTokenProvider.from_m2m(
    tenant_id="...",
    client_id="...",       # already resolved; never log
    client_secret="...",
)
sp = sharepoint(auth=auth, task="gov-sharepoint-volume")
print(sp.location)         # host / site_path / folder_path
files = sp.list_files()    # .xlsx / .xls / .csv in the task folder
sp.print_all_files()       # same list, printed
sp.list_versions(item_id)  # one file's SharePoint versions (newest first)
sp.print_version_history() # every task file + version timestamps
```

`sharepoint_client` is a back-compat alias for `sharepoint`.

## Install and test

From this package folder (or with `packages/platform-graph-api/src` on `PYTHONPATH`):

```powershell
pip install -e ".[dev]"
pytest -q                                 # offline only
pytest -q -m integration                  # live Graph + Databricks secrets
```

From the worktree root:

```powershell
.\.venv\Scripts\python.exe -m pytest packages\platform-graph-api\tests -q
```

## Config

Sample YAML: [`tests/fixtures/platform-graph-api.yml`](tests/fixtures/platform-graph-api.yml)

| Section | Purpose |
| --- | --- |
| `graph_api.auth_type` | `m2m` (live) or `u2m` (placeholder) |
| `graph_api.m2m` | `tenant_id` + Key Vault **secret names** (`kv_secret_client_id`, `kv_secret_client_secret`) |
| `sharepoint.task` | Active task name (`gov-sharepoint-volume`) |
| `sharepoint.<task>` | `site_path` + `folder_path` (plus top-level `host`) |

Point the package at a config file with:

```powershell
$env:PLATFORM_GRAPH_API_CONFIG = "packages\platform-graph-api\tests\fixtures\platform-graph-api.yml"
```

If that env var is unset, the package falls back to the built-in `gov-sharepoint-volume` paths.

### Auth env vars

| Env | Role |
| --- | --- |
| `GRAPH_TENANT_ID` | Entra tenant |
| `GRAPH_CLIENT_ID` / `GRAPH_CLIENT_SECRET` | M2M app credentials (resolved values, not KV names) |
| `SSO_USER_ACCESS_TOKEN` | U2M placeholder token |
| `PLATFORM_GRAPH_API_SECRET_SCOPE` | Databricks secret scope for integration tests (default `WE-SPOKE-MDP-AUT-T-KV`) |
| `DATABRICKS_CONFIG_PROFILE` | CLI profile for secret fetch (default `dev`) |

KV secret **names** stay in YAML; jobs/tests resolve them (e.g. `databricks secrets get-secret`) and pass values into `GraphTokenProvider.from_m2m(...)`. Secrets never appear in `repr`, logs, or error messages.

## Public API

| Name | Kind |
| --- | --- |
| `GraphTokenProvider` | `from_env()`, `from_m2m(...)`, `acquire_token() -> str` |
| `sharepoint` / `sharepoint_client` | Factory → client with `location`, `list_files()`, `print_all_files()` |
| `GraphError`, `GraphAuthError`, `GraphAPIError`, `GraphPermissionError`, `SharePointNotFound`, `FileDownloadError` | Errors with `status` for HTTP mapping |

## Layout

```text
packages/platform-graph-api/
  pyproject.toml
  README.md
  src/platform_graph_api/
    __init__.py
    auth.py          # GraphTokenProvider (M2M via MSAL, U2M placeholder)
    errors.py
    sharepoint.py    # task paths, site/drive resolve, list_files
  tests/
    test_boundary.py
    test_sharepoint.py
    test_gov_sharepoint_volume.py   # yaml load + optional live m2m
```

## Current scope (v1 spike)

- M2M token acquire and U2M static-token placeholder
- One task: `gov-sharepoint-volume` list (+ print) and version history
- Retries on GET 429/5xx; follow `@odata.nextLink` only on `graph.microsoft.com`

Live version-history probe for the gov folder:

```powershell
.\.venv\Scripts\python.exe packages\platform-graph-api\scripts\probe_gov_version_history.py
```

Not yet: download to volume, `.read` / `.detect` / full `.history` download, certificate auth, full OBO. Those gaps are tracked in the [package note](../../.prj_kb/packages/platform-graph-api.md).
