"""YAML-driven Query Engine for Retail AI (Northvale Retain AI).

Reads ontology/, semantic_model/, and config/ YAML files, validates semantic
and ontology integrity, compiles allowlisted parameterized SQL and Unity Catalog
Metric View queries, and executes them against a Databricks SQL warehouse with:

1. Cached WorkspaceClient reuse via ``platform_databricks.client.client_for``
2. Thread-safe stale-while-revalidate (SWR) TTL cache
3. Parallel fan-out via ``ThreadPoolExecutor`` for multi-widget page loads
4. Graceful handling of optional tables (e.g. ``ai_module.case_review`` before first write)
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from databricks.sdk.service.sql import (
    Disposition,
    ExecuteStatementRequestOnWaitTimeout,
    Format,
    StatementParameterListItem,
    StatementState,
)

from platform_databricks.auth import parse_auth
from platform_databricks.client import client_for
from platform_databricks.metric_query import (
    MetricView,
    build_statement,
)

MODULE_ROOT = Path(__file__).resolve().parent
ONTOLOGY_DIR = MODULE_ROOT / "ontology"
SEMANTIC_DIR = MODULE_ROOT / "semantic_model"
CONFIG_DIR = MODULE_ROOT / "config"

_INT_TYPES = frozenset({"BYTE", "SHORT", "INT", "LONG"})
_FLOAT_TYPES = frozenset({"FLOAT", "DOUBLE", "DECIMAL"})


class RetailConfigError(Exception):
    """Raised when module YAML configuration, ontology, or semantic model is invalid."""


class RetailQueryError(Exception):
    """Raised when a query request fails validation or Databricks execution."""

    def __init__(self, message: str, status: int = 500):
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class QueryResult:
    query_id: str
    dataset: str
    uc_name: str
    columns: list[str]
    rows: list[dict[str, Any]]
    cached: bool
    stale: bool
    query_ms: int
    truncated: bool
    as_of: str | None = None
    error: str | None = None

    def meta(self) -> dict[str, Any]:
        return {
            "query_id": self.query_id,
            "dataset": self.dataset,
            "uc_name": self.uc_name,
            "row_count": len(self.rows),
            "cached": self.cached,
            "stale": self.stale,
            "query_ms": self.query_ms,
            "truncated": self.truncated,
            "as_of": self.as_of,
            "error": self.error,
        }


# ---------------------------------------------------------------------------
# YAML Loading & Validation
# ---------------------------------------------------------------------------

_BUNDLE_LOCK = threading.Lock()
_BUNDLE_CACHE: dict[str, Any] = {"sig": None, "bundle": None}


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise RetailConfigError(f"Missing YAML file: {path}")
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise RetailConfigError(f"Invalid YAML in {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise RetailConfigError(f"YAML file must contain a top-level mapping: {path}")
    return raw


def _dir_signature() -> tuple[tuple[str, int], ...]:
    files: list[Path] = []
    for directory in (ONTOLOGY_DIR, SEMANTIC_DIR, CONFIG_DIR):
        if directory.is_dir():
            for p in sorted(directory.iterdir()):
                if p.suffix in (".yml", ".yaml") and p.is_file():
                    files.append(p)
    return tuple((str(p), p.stat().st_mtime_ns) for p in files)


def load_bundle(*, force: bool = False) -> dict[str, Any]:
    """Load and cache all Retail AI YAML definitions (auto-reloads on file mtime change)."""
    sig = _dir_signature()
    with _BUNDLE_LOCK:
        if not force and _BUNDLE_CACHE["bundle"] is not None and _BUNDLE_CACHE["sig"] == sig:
            return _BUNDLE_CACHE["bundle"]

        module_cfg = _read_yaml(CONFIG_DIR / "module.yml")
        schema_yml = _read_yaml(ONTOLOGY_DIR / "schema.yaml")
        domain_yml = _read_yaml(ONTOLOGY_DIR / "domain.yml")
        lineage_yml = _read_yaml(ONTOLOGY_DIR / "lineage.yml")
        semantic_yml = _read_yaml(SEMANTIC_DIR / "northvale_semantic.yml")
        playbooks_yml = _read_yaml(SEMANTIC_DIR / "playbooks.yml")

        personas: dict[str, dict[str, Any]] = {}
        persona_order: list[str] = []
        for entry in module_cfg.get("personas") or []:
            key = str(entry["key"]).strip()
            p_path = CONFIG_DIR / str(entry["file"])
            persona_data = _read_yaml(p_path)
            personas[key] = persona_data
            persona_order.append(key)

        metric_views: dict[str, MetricView] = {}
        for ds_name, ds in (semantic_yml.get("datasets") or {}).items():
            if ds.get("kind") == "metric_view":
                metric_views[ds_name] = MetricView(
                    name=ds["uc_name"],
                    measures=ds["measures"],
                    dimensions=ds["dimensions"],
                    date_dimensions=ds.get("date_dimensions") or (),
                )

        bundle = {
            "module": module_cfg,
            "schema": schema_yml,
            "domain": domain_yml,
            "lineage": lineage_yml,
            "semantic": semantic_yml,
            "playbooks": playbooks_yml,
            "personas": personas,
            "persona_order": persona_order,
            "metric_views": metric_views,
        }
        _BUNDLE_CACHE["sig"] = sig
        _BUNDLE_CACHE["bundle"] = bundle
        return bundle


def _check_acyclic(nodes: list[str], edges: list[tuple[str, str]]) -> list[str]:
    """Return list of error strings if the directed graph contains a cycle."""
    adj: dict[str, list[str]] = {n: [] for n in nodes}
    indeg: dict[str, int] = {n: 0 for n in nodes}
    for src, dst in edges:
        if src in adj and dst in adj:
            adj[src].append(dst)
            indeg[dst] += 1
    queue = [n for n, d in indeg.items() if d == 0]
    visited = 0
    while queue:
        cur = queue.pop()
        visited += 1
        for nxt in adj[cur]:
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                queue.append(nxt)
    if visited != len(nodes):
        return ["Lineage graph contains a cycle; feeds_into requires acyclicity."]
    return []


def validate_ontology(bundle: dict[str, Any] | None = None) -> list[str]:
    """Validate ontology schema, relation endpoints, lineage references, and acyclicity."""
    b = bundle or load_bundle()
    errors: list[str] = []

    types = b["schema"].get("types") or {}
    relations = b["schema"].get("relations") or {}
    if not types:
        errors.append("ontology/schema.yaml: missing types mapping.")
    for rel_name, rel in relations.items():
        for side in ("from_types", "to_types"):
            for t in rel.get(side) or []:
                if t not in types:
                    errors.append(f"Relation '{rel_name}' references unknown type '{t}' in {side}.")
        card = rel.get("cardinality")
        if card and card not in ("one_to_one", "one_to_many", "many_to_one", "many_to_many"):
            errors.append(f"Relation '{rel_name}' has invalid cardinality '{card}'.")

    lineage = b["lineage"]
    layer_ids = {ly["id"] for ly in (lineage.get("layers") or [])}
    node_ids: list[str] = []
    seen_nodes: set[str] = set()
    for node in lineage.get("nodes") or []:
        nid = node.get("id")
        if not nid:
            errors.append("ontology/lineage.yml: node missing id.")
            continue
        if nid in seen_nodes:
            errors.append(f"ontology/lineage.yml: duplicate node id '{nid}'.")
        seen_nodes.add(nid)
        node_ids.append(nid)
        if node.get("layer") not in layer_ids:
            errors.append(f"ontology/lineage.yml: node '{nid}' has unknown layer '{node.get('layer')}'.")

    edge_pairs: list[tuple[str, str]] = []
    for edge in lineage.get("edges") or []:
        if not isinstance(edge, list) or len(edge) != 2:
            errors.append(f"ontology/lineage.yml: invalid edge '{edge}'.")
            continue
        src, dst = edge[0], edge[1]
        if src not in seen_nodes:
            errors.append(f"ontology/lineage.yml: edge source '{src}' not defined.")
        if dst not in seen_nodes:
            errors.append(f"ontology/lineage.yml: edge target '{dst}' not defined.")
        edge_pairs.append((src, dst))

    errors.extend(_check_acyclic(node_ids, edge_pairs))
    return errors


def validate_bundle(bundle: dict[str, Any] | None = None) -> list[str]:
    """Validate ontology + semantic model + persona YAML cross-references."""
    b = bundle or load_bundle()
    errors = validate_ontology(b)

    datasets = b["semantic"].get("datasets") or {}
    queries = b["semantic"].get("queries") or {}
    metric_views = b["metric_views"]

    for qid, qdef in queries.items():
        ds_name = qdef.get("dataset")
        if ds_name not in datasets:
            errors.append(f"Query '{qid}' references unknown dataset '{ds_name}'.")
            continue
        kind = qdef.get("kind")
        if kind == "metric_view":
            mv = metric_views.get(ds_name)
            if mv is None:
                errors.append(f"Query '{qid}' expects metric_view dataset '{ds_name}'.")
            else:
                try:
                    build_statement(
                        mv,
                        measures=qdef.get("measures") or (),
                        dimensions=qdef.get("dimensions") or (),
                        filters=qdef.get("filters") or None,
                        order_by=qdef.get("order_by") or (),
                        limit=qdef.get("limit"),
                        max_rows=int((b["module"].get("databricks") or {}).get("max_rows", 2000)),
                    )
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"Query '{qid}' metric_view invalid: {exc}")
        elif kind == "sql_template":
            if not (qdef.get("sql") or "").strip():
                errors.append(f"Query '{qid}' sql_template is missing sql.")
        else:
            errors.append(f"Query '{qid}' has unsupported kind '{kind}'.")

    for pkey, pcfg in b["personas"].items():
        for kpi in pcfg.get("kpis") or []:
            qid = kpi.get("query")
            if qid not in queries:
                errors.append(f"Persona '{pkey}' KPI '{kpi.get('id')}' references unknown query '{qid}'.")
        for page, qlist in (pcfg.get("page_queries") or {}).items():
            for qid in qlist:
                if qid not in queries:
                    errors.append(f"Persona '{pkey}' page '{page}' references unknown query '{qid}'.")

    return errors


# ---------------------------------------------------------------------------
# Cache (Thread-Safe Stale-While-Revalidate)
# ---------------------------------------------------------------------------

class _SWRCache:
    def __init__(self, max_entries: int = 256):
        self._max = max_entries
        self._lock = threading.Lock()
        self._data: OrderedDict[str, tuple[float, float, float, QueryResult]] = OrderedDict()
        self._refreshing: set[str] = set()

    def get(self, key: str) -> tuple[QueryResult | None, str]:
        """Return (result, state) where state is 'hit' | 'stale' | 'miss'."""
        now = time.monotonic()
        with self._lock:
            entry = self._data.get(key)
            if entry is None:
                return None, "miss"
            _stored_at, soft_exp, hard_exp, result = entry
            if now <= soft_exp:
                self._data.move_to_end(key)
                return result, "hit"
            if now <= hard_exp:
                self._data.move_to_end(key)
                return result, "stale"
            del self._data[key]
            return None, "miss"

    def set(self, key: str, result: QueryResult, soft_ttl_s: float, hard_ttl_s: float) -> None:
        now = time.monotonic()
        with self._lock:
            self._data[key] = (now, now + soft_ttl_s, now + max(soft_ttl_s, hard_ttl_s), result)
            self._data.move_to_end(key)
            while len(self._data) > self._max:
                self._data.popitem(last=False)

    def try_mark_refreshing(self, key: str) -> bool:
        with self._lock:
            if key in self._refreshing:
                return False
            self._refreshing.add(key)
            return True

    def unmark_refreshing(self, key: str) -> None:
        with self._lock:
            self._refreshing.discard(key)

    def invalidate_prefix(self, prefix: str) -> int:
        with self._lock:
            keys = [k for k in self._data if k.startswith(prefix)]
            for k in keys:
                del self._data[k]
            return len(keys)

    def clear(self) -> None:
        with self._lock:
            self._data.clear()
            self._refreshing.clear()


_CACHE = _SWRCache(max_entries=256)
_POOL = ThreadPoolExecutor(max_workers=6, thread_name_prefix="retail-ai-qe")


def clear_cache() -> None:
    _CACHE.clear()


def invalidate_query(query_id: str) -> int:
    return _CACHE.invalidate_prefix(f"{query_id}|")


# ---------------------------------------------------------------------------
# Warehouse Execution Helpers
# ---------------------------------------------------------------------------

def resolve_warehouse_id(bundle: dict[str, Any] | None = None) -> str:
    b = bundle or load_bundle()
    explicit = (os.environ.get("RETAIL_AI_WAREHOUSE_ID") or "").strip()
    if explicit:
        return explicit
    cfg_wh = str(((b["module"].get("databricks") or {}).get("warehouse_id")) or "").strip()
    if cfg_wh:
        return cfg_wh
    return (os.environ.get("DATABRICKS_WAREHOUSE_ID") or "").strip()


def _type_name(col: Any) -> str:
    raw = getattr(col, "type_name", None)
    return str(getattr(raw, "value", raw) or "").upper()


def _convert_value(value: Any, type_name: str) -> Any:
    if value is None:
        return None
    if type_name in _INT_TYPES:
        return int(value)
    if type_name in _FLOAT_TYPES:
        return float(value)
    if type_name == "BOOLEAN":
        return str(value).lower() == "true"
    return value


def _coerce_params(qdef: dict[str, Any], raw_params: dict[str, Any] | None) -> tuple[dict[str, Any], list[StatementParameterListItem]]:
    specs = qdef.get("params") or {}
    raw = raw_params or {}
    resolved: dict[str, Any] = {}
    items: list[StatementParameterListItem] = []

    for pname, spec in specs.items():
        ptype = spec.get("type", "string")
        val = raw.get(pname)
        if val is None:
            if spec.get("required"):
                raise RetailQueryError(f"Missing required parameter '{pname}'.", status=400)
            val = spec.get("default")
        if ptype == "int":
            try:
                ival = int(val)
            except (TypeError, ValueError) as exc:
                raise RetailQueryError(f"Parameter '{pname}' must be an integer.", status=400) from exc
            if "min" in spec and ival < int(spec["min"]):
                ival = int(spec["min"])
            if "max" in spec and ival > int(spec["max"]):
                ival = int(spec["max"])
            resolved[pname] = ival
            items.append(StatementParameterListItem(name=pname, value=str(ival), type="INT"))
        elif ptype == "float":
            try:
                fval = float(val)
            except (TypeError, ValueError) as exc:
                raise RetailQueryError(f"Parameter '{pname}' must be a number.", status=400) from exc
            resolved[pname] = fval
            items.append(StatementParameterListItem(name=pname, value=str(fval), type="DOUBLE"))
        else:
            sval = str(val if val is not None else "").strip()
            if spec.get("required") and not sval:
                raise RetailQueryError(f"Parameter '{pname}' cannot be empty.", status=400)
            resolved[pname] = sval
            items.append(StatementParameterListItem(name=pname, value=sval, type="STRING"))
    return resolved, items


def _cache_key(query_id: str, resolved_params: dict[str, Any], warehouse_id: str) -> str:
    payload = json.dumps(resolved_params, sort_keys=True, default=str)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
    return f"{query_id}|{warehouse_id}|{digest}"


def _execute_sql(
    auth: dict[str, str],
    warehouse_id: str,
    sql: str,
    params: list[StatementParameterListItem],
    timeout_s: int,
    max_rows: int,
) -> tuple[list[str], list[dict[str, Any]], bool]:
    kind, token = parse_auth(auth)
    client = client_for(kind, token)
    resp = client.statement_execution.execute_statement(
        warehouse_id=warehouse_id,
        statement=sql,
        parameters=params or None,
        wait_timeout=f"{min(max(timeout_s, 5), 50)}s",
        on_wait_timeout=ExecuteStatementRequestOnWaitTimeout.CANCEL,
        row_limit=max_rows,
        disposition=Disposition.INLINE,
        format=Format.JSON_ARRAY,
    )
    state = resp.status.state
    if state in (StatementState.PENDING, StatementState.RUNNING):
        try:
            client.statement_execution.cancel_execution(resp.statement_id)
        except Exception:  # noqa: BLE001
            pass
        raise RetailQueryError("Databricks query timed out. Try a narrower filter.", status=504)
    if state != StatementState.SUCCEEDED:
        err = getattr(resp.status, "error", None)
        msg = str(getattr(err, "message", None) or state)
        raise RetailQueryError(msg, status=502)

    if not resp.manifest or not resp.manifest.schema or not resp.manifest.schema.columns:
        return [], [], False

    columns = [c.name for c in resp.manifest.schema.columns]
    types = [_type_name(c) for c in resp.manifest.schema.columns]
    raw = list((resp.result.data_array if resp.result else None) or [])
    total_chunks = resp.manifest.total_chunk_count or 1
    truncated = bool(resp.manifest.truncated)

    idx = 1
    while len(raw) < max_rows and idx < total_chunks:
        chunk = client.statement_execution.get_statement_result_chunk_n(resp.statement_id, idx)
        raw.extend(chunk.data_array or [])
        idx += 1
    if idx < total_chunks or len(raw) > max_rows:
        raw = raw[:max_rows]
        truncated = True

    rows = [
        {name: _convert_value(val, types[i]) for i, (name, val) in enumerate(zip(columns, row))}
        for row in raw
    ]
    return columns, rows, truncated


def _infer_as_of(rows: list[dict[str, Any]]) -> str | None:
    if not rows:
        return None
    for key in ("as_of_date", "latest_ingested_at", "summarised_at", "last_ingested_at", "profiled_at", "checked_at"):
        val = rows[0].get(key)
        if val:
            return str(val)[:19]
    return None


def _run_fresh(
    query_id: str,
    qdef: dict[str, Any],
    ds_def: dict[str, Any],
    bundle: dict[str, Any],
    auth: dict[str, str],
    warehouse_id: str,
    resolved_params: dict[str, Any],
    sql_params: list[StatementParameterListItem],
) -> QueryResult:
    db_cfg = bundle["module"].get("databricks") or {}
    timeout_s = int(db_cfg.get("statement_timeout_s", 35))
    max_rows = int(qdef.get("max_rows") or db_cfg.get("max_rows", 2000))
    t0 = time.monotonic()

    try:
        if qdef["kind"] == "metric_view":
            mv = bundle["metric_views"][qdef["dataset"]]
            merged_filters = {**(qdef.get("filters") or {}), **(resolved_params or {})}
            sql, mv_params = build_statement(
                mv,
                measures=qdef.get("measures") or (),
                dimensions=qdef.get("dimensions") or (),
                filters=merged_filters or None,
                order_by=qdef.get("order_by") or (),
                limit=qdef.get("limit"),
                max_rows=max_rows,
            )
            columns, rows, truncated = _execute_sql(auth, warehouse_id, sql, mv_params, timeout_s, max_rows)
        else:
            sql = str(qdef["sql"])
            columns, rows, truncated = _execute_sql(auth, warehouse_id, sql, sql_params, timeout_s, max_rows)
    except RetailQueryError as exc:
        elapsed = int((time.monotonic() - t0) * 1000)
        if qdef.get("optional") and ("TABLE_OR_VIEW_NOT_FOUND" in str(exc) or "NOT_FOUND" in str(exc).upper()):
            return QueryResult(
                query_id=query_id,
                dataset=qdef["dataset"],
                uc_name=ds_def["uc_name"],
                columns=[],
                rows=[],
                cached=False,
                stale=False,
                query_ms=elapsed,
                truncated=False,
                error=None,
            )
        raise

    elapsed = int((time.monotonic() - t0) * 1000)
    return QueryResult(
        query_id=query_id,
        dataset=qdef["dataset"],
        uc_name=ds_def["uc_name"],
        columns=columns,
        rows=rows,
        cached=False,
        stale=False,
        query_ms=elapsed,
        truncated=truncated,
        as_of=_infer_as_of(rows),
    )


def run_query(
    query_id: str,
    auth: dict[str, str],
    params: dict[str, Any] | None = None,
    *,
    force_refresh: bool = False,
    allow_optional_empty: bool = True,
) -> QueryResult:
    """Execute one allowlisted semantic query with SWR TTL caching."""
    bundle = load_bundle()
    queries = bundle["semantic"].get("queries") or {}
    datasets = bundle["semantic"].get("datasets") or {}
    if query_id not in queries:
        raise RetailQueryError(f"Unknown semantic query '{query_id}'.", status=404)

    qdef = queries[query_id]
    ds_def = datasets[qdef["dataset"]]
    warehouse_id = resolve_warehouse_id(bundle)
    if not warehouse_id:
        raise RetailQueryError("No Databricks SQL warehouse configured for retail-ai.", status=500)

    resolved_params, sql_params = _coerce_params(qdef, params) if qdef["kind"] == "sql_template" else (dict(params or {}), [])
    cache_cfg = bundle["module"].get("cache") or {}
    soft_ttl = float(qdef.get("cache_soft_ttl_s", cache_cfg.get("default_soft_ttl_s", 120)))
    hard_ttl = float(qdef.get("cache_hard_ttl_s", cache_cfg.get("default_hard_ttl_s", 600)))
    key = _cache_key(query_id, resolved_params, warehouse_id)

    if not force_refresh:
        hit, state = _CACHE.get(key)
        if state == "hit" and hit is not None:
            return QueryResult(**{**hit.__dict__, "cached": True, "stale": False, "query_ms": 0})
        if state == "stale" and hit is not None:
            if _CACHE.try_mark_refreshing(key):
                def _bg() -> None:
                    try:
                        fresh = _run_fresh(query_id, qdef, ds_def, bundle, auth, warehouse_id, resolved_params, sql_params)
                        _CACHE.set(key, fresh, soft_ttl, hard_ttl)
                    except Exception:  # noqa: BLE001
                        pass
                    finally:
                        _CACHE.unmark_refreshing(key)

                _POOL.submit(_bg)
            return QueryResult(**{**hit.__dict__, "cached": True, "stale": True, "query_ms": 0})

    try:
        fresh = _run_fresh(query_id, qdef, ds_def, bundle, auth, warehouse_id, resolved_params, sql_params)
    except RetailQueryError as exc:
        if allow_optional_empty and qdef.get("optional"):
            return QueryResult(
                query_id=query_id,
                dataset=qdef["dataset"],
                uc_name=ds_def["uc_name"],
                columns=[],
                rows=[],
                cached=False,
                stale=False,
                query_ms=0,
                truncated=False,
                error=str(exc),
            )
        raise

    _CACHE.set(key, fresh, soft_ttl, hard_ttl)
    return fresh


def run_batch(
    specs: list[tuple[str, str, dict[str, Any] | None]],
    auth: dict[str, str],
    *,
    force_refresh: bool = False,
) -> dict[str, QueryResult]:
    """Run multiple ``(alias, query_id, params)`` queries concurrently."""
    if not specs:
        return {}
    futures = {
        alias: _POOL.submit(run_query, query_id, auth, params, force_refresh=force_refresh)
        for alias, query_id, params in specs
    }
    results: dict[str, QueryResult] = {}
    for alias, fut in futures.items():
        results[alias] = fut.result()
    return results


def append_review_decision(
    auth: dict[str, str],
    *,
    customer_id: str,
    as_of_date: str,
    decision: str,
    reviewer_note: str,
    reviewer: str,
    recommendation_snapshot: str,
) -> dict[str, Any]:
    """Append a human review decision to ``harshith_r.ai_module.case_review``."""
    allowed = {"approve", "edit", "reject"}
    norm = (decision or "").strip().lower()
    if norm not in allowed:
        raise RetailQueryError(f"Invalid decision '{decision}'. Must be one of: approve, edit, reject.", status=400)
    if norm in ("edit", "reject") and not (reviewer_note or "").strip():
        raise RetailQueryError("A reviewer note/reason is required for edit or reject decisions.", status=400)

    bundle = load_bundle()
    table = str(((bundle["module"].get("review_store") or {}).get("table")) or "harshith_r.ai_module.case_review")
    warehouse_id = resolve_warehouse_id(bundle)
    if not warehouse_id:
        raise RetailQueryError("No Databricks SQL warehouse configured for retail-ai.", status=500)

    ddl = f"""
    CREATE TABLE IF NOT EXISTS {table} (
      customer_id STRING,
      as_of_date DATE,
      decision STRING,
      reviewer_note STRING,
      reviewer STRING,
      recommendation_snapshot STRING,
      reviewed_at TIMESTAMP
    ) USING DELTA
    """
    _execute_sql(auth, warehouse_id, ddl, [], 35, 1)

    ins = f"""
    INSERT INTO {table} (
      customer_id, as_of_date, decision, reviewer_note, reviewer, recommendation_snapshot, reviewed_at
    ) VALUES (
      :customer_id, CAST(:as_of_date AS DATE), :decision, :reviewer_note, :reviewer, :recommendation_snapshot, current_timestamp()
    )
    """
    params = [
        StatementParameterListItem(name="customer_id", value=str(customer_id).strip(), type="STRING"),
        StatementParameterListItem(name="as_of_date", value=str(as_of_date).strip()[:10], type="STRING"),
        StatementParameterListItem(name="decision", value=norm, type="STRING"),
        StatementParameterListItem(name="reviewer_note", value=str(reviewer_note or "").strip(), type="STRING"),
        StatementParameterListItem(name="reviewer", value=str(reviewer or "demo_reviewer").strip(), type="STRING"),
        StatementParameterListItem(name="recommendation_snapshot", value=str(recommendation_snapshot or "").strip(), type="STRING"),
    ]
    _execute_sql(auth, warehouse_id, ins, params, 35, 1)
    invalidate_query("case_reviews_all")
    return {
        "customer_id": str(customer_id).strip(),
        "as_of_date": str(as_of_date).strip()[:10],
        "decision": norm,
        "reviewer_note": str(reviewer_note or "").strip(),
        "reviewer": str(reviewer or "demo_reviewer").strip(),
        "table": table,
    }
