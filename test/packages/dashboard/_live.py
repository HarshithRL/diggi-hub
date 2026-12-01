"""Shared live warehouse helpers for copilot-dashboard page KPI tests.

Loads dataset SQL from the dashboard inventory (default filters = dataset WHERE
only; no Lakeview cross-filters). Asset-bound metric views get a MEASURE() KPI
SELECT from the widget fields on the page under test.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import pytest
from databricks.sdk.service.sql import (
    Disposition,
    ExecuteStatementRequestOnWaitTimeout,
    Format,
    StatementState,
)

from platform_databricks import require_local_profile
from platform_databricks.client import client_for
from platform_databricks.metric_query import WAREHOUSE_ENV

DEFAULT_DASHBOARD_ROOT = Path(r"D:\ThinkRail\worktrees\copilot-dashboard\workspace-1")
INVENTORY_REL = Path("src") / "_dashboard_inventory.json"

_MEASURE_BACKTICK = re.compile(r"MEASURE\(`([^`]+)`\)")
_MEASURE_BARE = re.compile(r"MEASURE\(([A-Za-z_][A-Za-z0-9_]*)\)")

pytestmark_live = pytest.mark.skipif(
    not (os.environ.get("DATABRICKS_CONFIG_PROFILE") or "").strip()
    or not (os.environ.get(WAREHOUSE_ENV) or "").strip(),
    reason=f"Set DATABRICKS_CONFIG_PROFILE and {WAREHOUSE_ENV} for live warehouse tests.",
)


def dashboard_root() -> Path:
    raw = (os.environ.get("COPILOT_DASHBOARD_ROOT") or "").strip()
    return Path(raw) if raw else DEFAULT_DASHBOARD_ROOT


@lru_cache(maxsize=1)
def load_inventory() -> dict:
    path = dashboard_root() / INVENTORY_REL
    if not path.is_file():
        raise FileNotFoundError(f"Dashboard inventory not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def page_datasets(page: str) -> list[str]:
    """Unique non-filter datasets used by widgets on a page, in first-seen order."""
    inv = load_inventory()
    seen: list[str] = []
    for widget in inv["widgets_by_page"].get(page, []):
        wtype = str(widget.get("widget_type") or "")
        if wtype.startswith("filter") or wtype in {"text", "markdown"}:
            continue
        name = widget.get("dataset")
        if name and name not in seen:
            seen.append(name)
    return seen


def _measures_for_page_dataset(page: str, dataset: str) -> list[str]:
    inv = load_inventory()
    names: list[str] = []
    for widget in inv["widgets_by_page"].get(page, []):
        if widget.get("dataset") != dataset:
            continue
        for field in widget.get("query_fields") or []:
            for match in _MEASURE_BACKTICK.findall(field):
                if match not in names:
                    names.append(match)
            for match in _MEASURE_BARE.findall(field):
                if match not in names:
                    names.append(match)
    return names


def _quote_ident(name: str) -> str:
    return "`" + name.replace("`", "``") + "`"


def _asset_kpi_sql(view_fqn: str, measure_names: list[str]) -> str:
    if not measure_names:
        raise ValueError(f"No MEASURE fields found for asset view {view_fqn}")
    select = ", ".join(
        f"MEASURE({_quote_ident(m)}) AS {_quote_ident(m)}" for m in measure_names
    )
    return f"SELECT {select} FROM {view_fqn}"


def resolve_dataset_sql(page: str, dataset: str) -> str:
    """Return executable SQL for a page dataset under default (no cross) filters."""
    info = load_inventory()["datasets"][dataset]
    raw = (info.get("source_sql_full") or "").strip()
    if raw.startswith("ASSET_BINDING:"):
        view = raw.split(":", 1)[1].strip()
        measures = _measures_for_page_dataset(page, dataset)
        return _asset_kpi_sql(view, measures)
    if not raw:
        raise ValueError(f"Dataset {dataset!r} has no SQL in the inventory")
    return raw


@dataclass(frozen=True)
class SqlResult:
    columns: list
    rows: list
    truncated: bool


@pytest.fixture(scope="module")
def warehouse():
    require_local_profile()
    warehouse_id = (os.environ.get(WAREHOUSE_ENV) or "").strip()
    if not warehouse_id:
        pytest.skip(f"Set {WAREHOUSE_ENV}")
    return client_for("app", None), warehouse_id


def run_sql(warehouse, sql: str, *, timeout_seconds: int = 50, max_rows: int = 10_000) -> SqlResult:
    client, warehouse_id = warehouse
    resp = client.statement_execution.execute_statement(
        warehouse_id=warehouse_id,
        statement=sql,
        wait_timeout=f"{timeout_seconds}s",
        on_wait_timeout=ExecuteStatementRequestOnWaitTimeout.CANCEL,
        row_limit=max_rows,
        disposition=Disposition.INLINE,
        format=Format.JSON_ARRAY,
    )
    state = resp.status.state
    if state in (StatementState.PENDING, StatementState.RUNNING):
        try:
            client.statement_execution.cancel_execution(resp.statement_id)
        except Exception:
            pass
        raise AssertionError("Query timed out")
    if state != StatementState.SUCCEEDED:
        error = getattr(resp.status, "error", None)
        message = getattr(error, "message", None) or str(state)
        raise AssertionError(f"Query failed: {message}")

    columns = [c.name for c in resp.manifest.schema.columns]
    raw = list(resp.result.data_array or [])
    total = resp.manifest.total_chunk_count or 1
    truncated = bool(resp.manifest.truncated)
    index = 1
    while len(raw) < max_rows and index < total:
        chunk = client.statement_execution.get_statement_result_chunk_n(resp.statement_id, index)
        raw.extend(chunk.data_array or [])
        index += 1
    if index < total or len(raw) > max_rows:
        truncated = True
        raw = raw[:max_rows]
    rows = [dict(zip(columns, row)) for row in raw]
    return SqlResult(columns=columns, rows=rows, truncated=truncated)


def assert_dataset_ok(warehouse, page: str, dataset: str) -> SqlResult:
    sql = resolve_dataset_sql(page, dataset)
    result = run_sql(warehouse, sql)
    assert result.columns, f"{page}/{dataset}: expected columns"
    # KPI / aggregate datasets return rows; empty can be valid for some charts.
    assert isinstance(result.rows, list)
    return result
