"""Live cost-centre actuals for the cost-blocks page (Databricks SQL warehouse).

Rebuilds the workbook's "Cost centers" sheet (SAP BW cost-centre report) from
``synapse-prd.pbi.dbx_cost_center_actuals_line_items_fact`` and overlays the
result onto the plant's workbook seed, item by item.

Reconciliation rules found against the Delfzijl 2025 workbook (all items match
to the cent):

* Work centres (gypsum prep, production, additional work): cost = minus the
  activity-type credits (cost elements ``9010000*``, BW node ``1000EACT``).
* Indirect, logistic and variance centres: the BW "Result" row = net balance
  excluding the period-end assessment credits (cost elements ``903*``).
* Filters: company key, controlling area 1000, currency type 10 (company-code
  currency), fiscal year with variant K4 (calendar year + 4 special periods).
"""

from __future__ import annotations

import fnmatch
import hashlib
import logging
import os
import threading
import time

from databricks.sdk.errors import PermissionDenied, Unauthenticated
from databricks.sdk.service.sql import (
    Disposition,
    ExecuteStatementRequestOnWaitTimeout,
    Format,
    StatementState,
)

from platform_databricks import AuthError
from platform_databricks.auth import parse_auth
from platform_databricks.client import client_for
from platform_databricks.metric_query import WAREHOUSE_ENV

from modules.aladdin_v2 import plants
from modules.aladdin_v2.plants import LiveScope

logger = logging.getLogger(__name__)

FACT = "`synapse-prd`.pbi.dbx_cost_center_actuals_line_items_fact"
DIM_PERIOD = "`synapse-prd`.pbi.dbx_dim_fiscal_period"
SOURCE_LABEL = "synapse-prd.pbi.dbx_cost_center_actuals_line_items_fact"

HIERARCHY = "`synapse-prd`.pbi.dbx_dim_cost_element_hierarchy"
CC_HIERARCHY = "`synapse-prd`.pbi.dbx_dim_costcenter_hierarchy"

_CACHE_TTL_SECONDS = 600
_MAX_QUERY_SECONDS = 170
_lock = threading.Lock()
_cache: dict[str, tuple[float, dict]] = {}


class LiveUnavailable(Exception):
    """Warehouse not configured or the query failed; caller falls back to the seed."""


def _sql(s: LiveScope) -> str:
    """Cost centre x cost-element node (L3 of the Etex hierarchy = the workbook's 1000E* nodes).

    ``cost`` excludes activity credits (9010000*) and assessment credits (903*); ``act`` is the
    activity credit. The BW "Result" used by Cost Blocks is ``cost + act``.
    """
    return f"""
WITH h AS (
  SELECT `L5 CostElement Name` AS ce,
         MAX(CASE WHEN `L3 Hierarchy` = '0HIER_NODE' THEN `L3 CostElement Name` ELSE `L2 CostElement Name` END) AS node,
         MAX(CASE WHEN `L3 Hierarchy` = '0HIER_NODE' THEN `L3 CostElement Description`
                  ELSE `L2 CostElement Description` END) AS node_name
  FROM {HIERARCHY}
  WHERE `L5 Hierarchy` = '0COSTELMNT'
  GROUP BY `L5 CostElement Name`
)
SELECT f.`Cost Center` AS cc,
       COALESCE(h.node, 'UNMAPPED') AS node,
       MAX(h.node_name) AS node_name,
       SUM(CASE WHEN f.`Cost Element` LIKE '9010000%' OR f.`Cost Element` LIKE '903%' THEN 0
                ELSE f.`Amount Euro` END) AS cost_eur,
       SUM(CASE WHEN f.`Cost Element` LIKE '9010000%' THEN f.`Amount Euro` ELSE 0 END) AS activity_credit_eur
FROM {FACT} f
JOIN {DIM_PERIOD} p ON p.`Fiscal Period Key` = f.`Fiscal Period Key`
LEFT JOIN h ON h.ce = f.`Cost Element`
WHERE p.`Fiscal Year` = '{s.fiscal_year}'
  AND p.`Fiscal Variant` = '{s.fiscal_variant}'
  AND p.`Fiscal Month` BETWEEN '{s.month_from}' AND '{s.month_to}'
  AND f.`Company Key` = {int(s.company_key)}
  AND f.`Controlling Area` = '{s.controlling_area}'
  AND f.`Currency Type` = '{s.currency_type}'
  AND f.`Cost Center` LIKE '{s.cc_like}'
GROUP BY 1, 2
"""


def auth_key(auth: dict) -> str:
    if "user" in auth:
        return "user:" + hashlib.sha256(auth["user"].encode("utf-8")).hexdigest()
    return "local"


def run_query(auth: dict, sql: str) -> list[dict]:
    warehouse_id = (os.environ.get(WAREHOUSE_ENV) or "").strip()
    if not warehouse_id:
        raise LiveUnavailable(f"{WAREHOUSE_ENV} is not set")
    kind, token = parse_auth(auth)
    client = client_for(kind, token)
    try:
        resp = client.statement_execution.execute_statement(
            warehouse_id=warehouse_id,
            statement=sql,
            wait_timeout="50s",
            on_wait_timeout=ExecuteStatementRequestOnWaitTimeout.CONTINUE,
            disposition=Disposition.INLINE,
            format=Format.JSON_ARRAY,
        )
        # The federated Synapse views can take longer than one wait; poll, then cancel.
        deadline = time.monotonic() + _MAX_QUERY_SECONDS
        while (resp.status and resp.status.state in (StatementState.PENDING, StatementState.RUNNING)
               and time.monotonic() < deadline):
            time.sleep(2)
            resp = client.statement_execution.get_statement(resp.statement_id)
        if resp.status and resp.status.state in (StatementState.PENDING, StatementState.RUNNING):
            client.statement_execution.cancel_execution(resp.statement_id)
            raise LiveUnavailable(f"query still running after {_MAX_QUERY_SECONDS}s")
    except (PermissionDenied, Unauthenticated):
        raise AuthError(
            "Re-authorize to query cost-centre actuals: this user needs CAN USE on the warehouse "
            f"and SELECT on {SOURCE_LABEL}."
        ) from None
    state = resp.status.state if resp.status else None
    if state != StatementState.SUCCEEDED:
        error = getattr(resp.status, "error", None)
        raise LiveUnavailable(getattr(error, "message", None) or str(state))
    schema = resp.manifest.schema if resp.manifest else None
    columns = [c.name for c in (schema.columns or [])] if schema else []
    data = (resp.result.data_array if resp.result else None) or []
    return [dict(zip(columns, row)) for row in data]


def cached(key: str, load):
    """Per-user, per-plant cache shared by the cost pages (10 minutes)."""
    with _lock:
        hit = _cache.get(key)
        if hit and time.monotonic() - hit[0] < _CACHE_TTL_SECONDS:
            return hit[1]
    try:
        data = load()
    except (AuthError, LiveUnavailable):
        raise
    except Exception as exc:  # SDK/config errors: callers fall back to the seed
        raise LiveUnavailable(str(exc)) from exc
    with _lock:
        _cache[key] = (time.monotonic(), data)
    return data


def _scope(plant: str) -> LiveScope:
    p = plants.get(plant)
    if not p.live:
        raise LiveUnavailable(f"No live scope for plant '{plant}'")
    return p.scope


def fetch_cc_nodes(plant: str, auth: dict) -> list[dict]:
    """[{cc, node, node_name, cost, activity_credit}] for the plant's workbook period."""
    scope = _scope(plant)

    def load():
        return [
            {
                "cc": r["cc"],
                "node": r["node"],
                "node_name": r["node_name"] or r["node"],
                "cost": float(r["cost_eur"] or 0),
                "activity_credit": float(r["activity_credit_eur"] or 0),
            }
            for r in run_query(auth, _sql(scope))
        ]

    return cached(f"cc_nodes:{plant}:{auth_key(auth)}", load)


def _parents_sql(s: LiveScope) -> str:
    levels = ", ".join(
        f"named_struct('c', `L{i} Cost Center`, 'd', `L{i} Cost Center Description`)" for i in range(1, 11))
    return f"""
WITH p AS (
  SELECT array_distinct(filter(array({levels}), x -> x.c IS NOT NULL)) AS path
  FROM {CC_HIERARCHY}
  WHERE `L1 Controlling Area` = '{s.controlling_area}' OR `L1 Controlling Area` IS NULL
)
SELECT DISTINCT element_at(path, -1).c AS cc, element_at(path, -1).d AS cc_name,
       element_at(path, -2).c AS node, element_at(path, -2).d AS node_name
FROM p
WHERE size(path) > 1 AND element_at(path, -1).c LIKE '{s.cc_like}'
"""


def fetch_cc_parents(plant: str, auth: dict) -> dict[str, dict]:
    """{cost_centre: {"name", "nodes": {node: node_name}}} from the Etex cost-centre hierarchy."""
    scope = _scope(plant)

    def load():
        out: dict[str, dict] = {}
        for r in run_query(auth, _parents_sql(scope)):
            c = out.setdefault(r["cc"], {"name": r["cc_name"], "nodes": {}})
            c["nodes"][r["node"]] = r["node_name"]
        return out

    return cached(f"cc_parents:{plant}:{auth_key(auth)}", load)


def fetch_cc_actuals(plant: str, auth: dict) -> dict[str, dict]:
    """{cost_centre: {"result": eur, "activity_credit": eur}}, summed from ``fetch_cc_nodes``."""
    out: dict[str, dict] = {}
    for r in fetch_cc_nodes(plant, auth):
        c = out.setdefault(r["cc"], {"result": 0.0, "activity_credit": 0.0})
        c["result"] += r["cost"] + r["activity_credit"]
        c["activity_credit"] += r["activity_credit"]
    return out


def item_ccs(patterns: list[str], ccs) -> list[str]:
    return sorted(c for c in ccs if any(fnmatch.fnmatch(c, p) for p in patterns))


def cc_items(plant: str) -> dict[str, tuple[str, list[str]]]:
    """Workbook cell -> (method, cost-centre patterns) from the plant mapping file."""
    raw = plants.mapping(plant).get("cc_items", {})
    return {k: (v[0], v[1]) for k, v in raw.items() if not k.startswith("_")}


def overlay(payload: dict, plant: str, actuals: dict[str, dict]) -> dict:
    """Replace mapped workbook items with Databricks values; record per-item differences."""
    item_map = cc_items(plant)
    residual_cells = set(plants.mapping(plant).get("residual_items", []))
    matched = mapped = 0
    findings = []

    for block in payload["blocks"]:
        live_items = 0
        residual = None
        for item in block["items"]:
            cell = item.get("cell", "").split("!")[-1]
            if cell in residual_cells:
                residual = item
                continue
            if cell not in item_map:
                item["source"] = "workbook"
                continue
            method, patterns = item_map[cell]
            ccs = item_ccs(patterns, actuals)
            value = sum(
                -actuals[c]["activity_credit"] if method == "act" else actuals[c]["result"] for c in ccs
            )
            value = round(value, 2)
            diff = round(value - item["eur"], 2)
            if item.get("flag") and value:
                item["name"] = f"Cost centre {item['code']}"
                item["flag"] = "Found in Databricks; missing from the workbook's cost-centre report (#N/A)."
            mapped += 1
            if abs(diff) < 1:
                matched += 1
            else:
                findings.append({"block": block["name"], "item": item["name"], "cell": cell,
                                 "workbook_eur": item["eur"], "databricks_eur": value, "diff_eur": diff})
            item.update({
                "workbook_eur": item["eur"],
                "eur": value,
                "diff_eur": diff,
                "source": "databricks",
                "cost_centres": ccs,
            })
            live_items += 1

        if residual is not None:
            # Block total stays on the workbook (P&L) figure; the residual absorbs the live items.
            others = sum(i["eur"] for i in block["items"] if i is not residual)
            residual.update({
                "workbook_eur": residual["eur"],
                "eur": round(block["eur"] - others, 2),
                "source": "derived",
            })
            residual["diff_eur"] = round(residual["eur"] - residual["workbook_eur"], 2)
            block["source"] = "mixed"
        elif live_items and live_items == len(block["items"]):
            block["workbook_eur"] = block["eur"]
            block["eur"] = round(sum(i["eur"] for i in block["items"]), 2)
            block["source"] = "databricks"
        elif live_items:
            block["source"] = "mixed"
        else:
            block["source"] = "workbook"

    payload["reconciliation"] = {
        "source": SOURCE_LABEL,
        "items_mapped": mapped,
        "items_matched": matched,
        "findings": findings,
    }
    return payload
