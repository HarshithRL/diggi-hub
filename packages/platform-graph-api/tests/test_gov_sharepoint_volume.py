"""Tests for the gov-sharepoint-volume task path via PLATFORM_GRAPH_API_CONFIG yml.

Reads: tests/fixtures/platform-graph-api.yml
Uses:  sharepoint.gov-sharepoint-volume (host / site_path / folder_path)
Auth:  graph_api.m2m (tenant_id + KV secret names resolved via Databricks secrets)

Offline tests cover yaml path loading. The live M2M list is marked `integration`.
"""

from __future__ import annotations

import base64
import importlib
import json
import os
import subprocess
from pathlib import Path

import pytest
import yaml

from platform_graph_api.auth import GraphTokenProvider

# __init__ re-exports sharepoint() and shadows the submodule name
spmod = importlib.import_module("platform_graph_api.sharepoint")
sharepoint = spmod.sharepoint

CONFIG_PATH = str(Path(__file__).resolve().parent / "fixtures" / "platform-graph-api.yml")

TASK = "gov-sharepoint-volume"
EXPECTED_FOLDER = "Data Science/PROJECTS/Copilot Dashboard/2 Stakeholder Inputs/Data"
EXPECTED_SITE = "/teams/etex-rpa"
EXPECTED_HOST = "etexgroup.sharepoint.com"
DEFAULT_SECRET_SCOPE = "WE-SPOKE-MDP-AUT-T-KV"


def _load_yaml() -> dict:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _yaml_gov_sharepoint_volume() -> dict[str, str]:
    data = _load_yaml()
    sp = data.get("sharepoint", {})
    block = sp.get(TASK, {})
    return {
        "host": sp.get("host", ""),
        "site_path": block.get("site_path", ""),
        "folder_path": block.get("folder_path", ""),
        "task_selector": sp.get("task", ""),
    }


def _yaml_m2m() -> dict[str, str]:
    data = _load_yaml()
    graph = data.get("graph_api", {})
    m2m = graph.get("m2m", {})
    return {
        "auth_type": graph.get("auth_type", ""),
        "tenant_id": m2m.get("tenant_id", ""),
        "kv_secret_client_id": m2m.get("kv_secret_client_id", ""),
        "kv_secret_client_secret": m2m.get("kv_secret_client_secret", ""),
    }


def _databricks_secret(scope: str, key: str, profile: str) -> str:
    """Fetch a Databricks secret value (base64 JSON). Never print the value."""
    proc = subprocess.run(
        [
            "databricks",
            "secrets",
            "get-secret",
            scope,
            key,
            "--profile",
            profile,
            "--output",
            "json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip().splitlines()[:1]
        raise RuntimeError(f"secret fetch failed for key={key!r}: {err[0] if err else 'unknown'}")
    payload = json.loads(proc.stdout)
    raw = payload.get("value", "")
    return base64.b64decode(raw).decode("utf-8")


def _m2m_provider_from_yaml() -> GraphTokenProvider:
    m2m = _yaml_m2m()
    if m2m["auth_type"] != "m2m":
        raise RuntimeError(f"expected graph_api.auth_type=m2m, got {m2m['auth_type']!r}")
    if not m2m["tenant_id"] or not m2m["kv_secret_client_id"] or not m2m["kv_secret_client_secret"]:
        raise RuntimeError("yaml graph_api.m2m incomplete")

    if os.getenv("GRAPH_CLIENT_ID") and os.getenv("GRAPH_CLIENT_SECRET"):
        return GraphTokenProvider.from_m2m(
            tenant_id=os.getenv("GRAPH_TENANT_ID") or m2m["tenant_id"],
            client_id=os.environ["GRAPH_CLIENT_ID"],
            client_secret=os.environ["GRAPH_CLIENT_SECRET"],
        )

    scope = os.getenv("PLATFORM_GRAPH_API_SECRET_SCOPE", DEFAULT_SECRET_SCOPE)
    profile = os.getenv("DATABRICKS_CONFIG_PROFILE", "dev")
    client_id = _databricks_secret(scope, m2m["kv_secret_client_id"], profile)
    client_secret = _databricks_secret(scope, m2m["kv_secret_client_secret"], profile)
    return GraphTokenProvider.from_m2m(
        tenant_id=m2m["tenant_id"],
        client_id=client_id,
        client_secret=client_secret,
    )


def test_load_task_paths_reads_yaml(monkeypatch):
    assert Path(CONFIG_PATH).is_file(), f"missing config: {CONFIG_PATH}"
    monkeypatch.setenv("PLATFORM_GRAPH_API_CONFIG", CONFIG_PATH)

    paths = spmod._load_task_paths()
    assert TASK in paths
    assert paths[TASK]["host"] == EXPECTED_HOST
    assert paths[TASK]["site_path"] == EXPECTED_SITE
    assert paths[TASK]["folder_path"] == EXPECTED_FOLDER


def test_load_task_paths_fallback_when_no_env(monkeypatch):
    monkeypatch.delenv("PLATFORM_GRAPH_API_CONFIG", raising=False)

    paths = spmod._load_task_paths()
    assert TASK in paths
    assert paths[TASK]["folder_path"] == EXPECTED_FOLDER


@pytest.mark.integration
def test_gov_sharepoint_volume_print_all_files_real_m2m(capsys, monkeypatch):
    """Real M2M auth from yaml + live SharePoint list for gov-sharepoint-volume."""
    assert Path(CONFIG_PATH).is_file(), f"missing config: {CONFIG_PATH}"
    monkeypatch.setenv("PLATFORM_GRAPH_API_CONFIG", CONFIG_PATH)

    yaml_loc = _yaml_gov_sharepoint_volume()
    m2m = _yaml_m2m()

    try:
        auth = _m2m_provider_from_yaml()
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"real m2m credentials unavailable: {type(exc).__name__}: {exc}")

    assert repr(auth) == "GraphTokenProvider(mode=m2m)"
    assert "SHAREPOINT-CLIENT-SECRET" not in repr(auth)

    client = sharepoint(auth=auth, task=TASK)
    resolved = client.location
    files = client.print_all_files()
    captured = capsys.readouterr()

    host_ok = resolved["host"] == yaml_loc["host"]
    site_ok = resolved["site_path"] == yaml_loc["site_path"]
    folder_ok = resolved["folder_path"] == yaml_loc["folder_path"]
    task_ok = yaml_loc["task_selector"] == TASK
    all_ok = host_ok and site_ok and folder_ok and task_ok

    assert "Location:" in captured.out
    assert resolved["folder_path"] in captured.out
    assert f"for task {TASK}:" in captured.out
    assert isinstance(files, list)
    assert all_ok, (
        f"yaml vs resolved mismatch: host={host_ok} site={site_ok} "
        f"folder={folder_ok} task={task_ok}; m2m tenant={m2m['tenant_id']}"
    )
