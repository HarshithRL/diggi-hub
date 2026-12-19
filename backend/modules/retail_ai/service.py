"""Domain orchestration service for Retail AI (Northvale Retain AI).

Combines YAML ontology/semantic/persona definitions with concurrent
``query_engine`` results to produce clean JSON contracts for each UI page.
"""

from __future__ import annotations

from collections import defaultdict
import time
from typing import Any

_PIPELINE_CACHE: dict[str, Any] = {"exp": 0.0, "state": "UNKNOWN", "updates": []}

from platform_databricks.auth import parse_auth
from platform_databricks.client import client_for

from .query_engine import (
    QueryResult,
    append_review_decision,
    load_bundle,
    resolve_warehouse_id,
    run_batch,
    validate_bundle,
)


def _envelope(data: dict[str, Any], results: dict[str, QueryResult], *, extra_meta: dict[str, Any] | None = None) -> dict[str, Any]:
    bundle = load_bundle()
    as_of = next((r.as_of for r in results.values() if r.as_of), None)
    max_ms = max((r.query_ms for r in results.values()), default=0)
    all_cached = bool(results) and all(r.cached for r in results.values())
    any_stale = any(r.stale for r in results.values())
    sources = {alias: r.meta() for alias, r in results.items()}
    meta: dict[str, Any] = {
        "data_mode": "live",
        "catalog": bundle["module"]["catalog"],
        "warehouse_id": resolve_warehouse_id(bundle),
        "as_of_date": as_of,
        "cached": all_cached,
        "stale": any_stale,
        "query_ms": max_ms,
        "synthetic_notice": bundle["domain"]["domain"]["synthetic_notice"],
        "sources": sources,
    }
    if extra_meta:
        meta.update(extra_meta)
    return {"meta": meta, "data": data}


def _latest_reviews_map(review_rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for row in review_rows:
        cid = str(row.get("customer_id") or "")
        if cid and cid not in latest:
            latest[cid] = row
    return latest


def _enrich_recommendations(
    rec_rows: list[dict[str, Any]],
    review_rows: list[dict[str, Any]],
    playbooks: dict[str, Any],
) -> list[dict[str, Any]]:
    latest_rev = _latest_reviews_map(review_rows)
    action_meta = playbooks.get("ai_action_metadata") or {}
    sorted_by_rev = sorted(rec_rows, key=lambda r: float(r.get("annual_revenue_eur") or 0), reverse=True)
    top5_ids = {str(r["customer_id"]) for r in sorted_by_rev[:5] if r.get("customer_id")}

    out: list[dict[str, Any]] = []
    for r in rec_rows:
        cid = str(r.get("customer_id") or "")
        act = str(r.get("suggested_action") or "monitor_only")
        am = action_meta.get(act) or {}
        rev = latest_rev.get(cid)
        cited_raw = str(r.get("cited_evidence_ids") or "")
        cited = [x.strip() for x in cited_raw.split(",") if x.strip()]
        status = "pending"
        if rev:
            dec = str(rev.get("decision") or "").lower()
            if dec == "approve":
                status = "approved"
            elif dec == "edit":
                status = "approved (edited)"
            elif dec == "reject":
                status = "rejected"
        out.append({
            **r,
            "action_label": am.get("label") or act,
            "primary_rule": am.get("primary_rule") or "R7",
            "action_owner": am.get("owner") or "Retention Lead",
            "cited_ids": cited,
            "escalate": cid in top5_ids or (r.get("risk_band") == "High" and len(cited) < 3),
            "escalation_reason": (
                "Top-5 strategic revenue account"
                if cid in top5_ids
                else ("Low evidence citation count" if r.get("risk_band") == "High" and len(cited) < 3 else "")
            ),
            "review_status": status,
            "latest_review": rev,
        })
    return out


# ---------------------------------------------------------------------------
# Metadata & Warmup
# ---------------------------------------------------------------------------

def get_meta(auth: dict[str, str], *, force_refresh: bool = False) -> dict[str, Any]:
    bundle = load_bundle()
    res = run_batch([("ams", "account_managers", None)], auth, force_refresh=force_refresh)
    personas_out = []
    for key in bundle["persona_order"]:
        p = bundle["personas"][key]
        personas_out.append({
            "id": p["id"],
            "name": p["name"],
            "short_name": p.get("short_name") or p["name"],
            "tagline": p.get("tagline") or "",
            "accent_color": p.get("accent_color") or "#3e63dd",
            "home_page": p["home_page"],
            "nav_pages": p["nav_pages"],
            "mission": p.get("mission") or "",
            "kpis": p.get("kpis") or [],
            "assistant_prompts": p.get("assistant_prompts") or [],
        })
    validation_errors = validate_bundle(bundle)
    return _envelope(
        {
            "module": bundle["module"],
            "domain": bundle["domain"]["domain"],
            "driver_themes": bundle["domain"].get("driver_themes") or {},
            "designed_stories": bundle["domain"].get("designed_stories") or [],
            "raci_workflow": bundle["domain"].get("raci_workflow") or [],
            "guardrails": bundle["domain"].get("guardrails") or [],
            "personas": personas_out,
            "playbooks": bundle["playbooks"],
            "account_managers": res["ams"].rows,
            "validation_errors": validation_errors,
            "ontology_valid": len(validation_errors) == 0,
        },
        res,
    )


def warmup_cache(auth: dict[str, str]) -> dict[str, Any]:
    specs = [
        ("kpi", "portfolio_kpi", None),
        ("region", "churn_risk_by_region", None),
        ("trend", "risk_trend", None),
        ("themes", "driver_themes", None),
        ("top", "worklist_top", {"limit": 10}),
        ("models", "model_quality", None),
        ("recs", "case_recommendations_all", None),
        ("reviews", "case_reviews_all", None),
        ("dq_health", "dq_health", None),
        ("dq_sources", "dq_source_summary", None),
        ("ams", "account_managers", None),
    ]
    res = run_batch(specs, auth)
    return _envelope({"warmed": len(res)}, res)


# ---------------------------------------------------------------------------
# Dashboard Pages
# ---------------------------------------------------------------------------

def get_command_page(auth: dict[str, str], *, force_refresh: bool = False) -> dict[str, Any]:
    bundle = load_bundle()
    # Fetch KPI first (cached) so metric-view breakdowns filter to the exact same latest as_of_date
    first = run_batch([("kpi", "portfolio_kpi", None)], auth, force_refresh=force_refresh)
    kpi = first["kpi"].rows[0] if first["kpi"].rows else {}
    mv_params = {"as_of_date": kpi["as_of_date"]} if kpi.get("as_of_date") else None
    rest = run_batch(
        [
            ("by_region", "churn_risk_by_region", mv_params),
            ("by_tier", "churn_risk_by_tier", mv_params),
            ("by_type", "churn_risk_by_type", mv_params),
            ("trend", "risk_trend", None),
            ("themes", "driver_themes", None),
            ("top", "worklist_top", {"limit": 8}),
            ("models", "model_quality", None),
            ("recs", "case_recommendations_all", None),
            ("reviews", "case_reviews_all", None),
            ("dq_health", "dq_health", None),
        ],
        auth,
        force_refresh=force_refresh,
    )
    res = {**first, **rest}
    recs = _enrich_recommendations(res["recs"].rows, res["reviews"].rows, bundle["playbooks"])
    pending = sum(1 for r in recs if r["review_status"] == "pending")
    approved = [r for r in recs if r["review_status"].startswith("approved")]
    margin_pct = float((bundle["module"].get("defaults") or {}).get("margin_pct", 0.28))
    approved_margin_eur = round(sum(float(r.get("revenue_at_risk_eur") or 0) * margin_pct * 0.4 for r in approved), 0)

    # Aggregate risk trend by month across all regions (score + test)
    trend_by_month: dict[str, dict[str, Any]] = {}
    for row in res["trend"].rows:
        d = row["as_of_date"]
        cur = trend_by_month.setdefault(d, {"as_of_date": d, "split": row["split"], "high_risk_customers": 0, "revenue_at_risk_m_eur": 0.0})
        cur["high_risk_customers"] += int(row.get("high_risk_customers") or 0)
        cur["revenue_at_risk_m_eur"] = round(cur["revenue_at_risk_m_eur"] + float(row.get("revenue_at_risk_m_eur") or 0), 2)
    trend_series = [trend_by_month[k] for k in sorted(trend_by_month)]

    # Coalesce null regions / tiers / types from metric view
    regions = [{**row, "region": row.get("region") or "Unassigned"} for row in res["by_region"].rows]
    tiers = [{**row, "tier": row.get("tier") or "Unassigned"} for row in res["by_tier"].rows]
    types = [{**row, "customer_type": row.get("customer_type") or "Unassigned"} for row in res["by_type"].rows]

    high_themes = [r for r in res["themes"].rows if r.get("risk_band") == "High"]

    # Model headline badge
    model_lookup = {(r["model"], r["metric"]): r["value"] for r in res["models"].rows}
    dq_kpi = {r["dimension"]: r["value"] for r in res["dq_health"].rows if r.get("section") == "kpi"}

    return _envelope(
        {
            "kpi": kpi,
            "review_stats": {
                "total": len(recs),
                "pending": pending,
                "approved": len(approved),
                "rejected": sum(1 for r in recs if r["review_status"] == "rejected"),
                "approved_expected_margin_eur": approved_margin_eur,
            },
            "by_region": regions,
            "by_tier": tiers,
            "by_type": types,
            "trend": trend_series,
            "driver_themes_high": high_themes,
            "top_accounts": res["top"].rows,
            "model_summary": {
                "xgb_pr_auc": model_lookup.get(("xgboost_calibrated", "pr_auc")),
                "xgb_roc_auc": model_lookup.get(("xgboost_calibrated", "roc_auc")),
                "xgb_brier": model_lookup.get(("xgboost_calibrated", "brier")),
                "xgb_threshold": model_lookup.get(("xgboost_calibrated", "threshold")),
                "rule_pr_auc": model_lookup.get(("rule_gap", "pr_auc")),
                "logreg_pr_auc": model_lookup.get(("logistic_regression", "pr_auc")),
            },
            "dq_summary": {
                "sources_pass": int(dq_kpi.get("sources_pass") or 0),
                "sources_under": int(dq_kpi.get("sources_under") or 0),
                "sources_over": int(dq_kpi.get("sources_over") or 0),
                "quarantine_rows": int(dq_kpi.get("quarantine_rows") or 0),
            },
            "theme_colors": {k: v.get("color") for k, v in (bundle["domain"].get("driver_themes") or {}).items()},
        },
        res,
    )


def get_segments_page(auth: dict[str, str], *, force_refresh: bool = False) -> dict[str, Any]:
    bundle = load_bundle()
    first = run_batch([("kpi", "portfolio_kpi", None)], auth, force_refresh=force_refresh)
    kpi = first["kpi"].rows[0] if first["kpi"].rows else {}
    mv_params = {"as_of_date": kpi["as_of_date"]} if kpi.get("as_of_date") else None
    res = run_batch(
        [
            ("scatter", "segments_scatter", None),
            ("summary", "worklist_summary_by_group", None),
            ("by_theme", "churn_risk_by_theme", mv_params),
            ("by_region", "churn_risk_by_region", mv_params),
            ("models", "model_quality", None),
        ],
        auth,
        force_refresh=force_refresh,
    )
    model_lookup = {(r["model"], r["metric"]): r["value"] for r in res["models"].rows}
    threshold = float(model_lookup.get(("xgboost_calibrated", "threshold")) or 0.237)
    return _envelope(
        {
            "threshold": threshold,
            "scatter": res["scatter"].rows,
            "summary": res["summary"].rows,
            "by_theme": [{**r, "top_theme": r.get("top_theme") or "—"} for r in res["by_theme"].rows],
            "by_region": [{**r, "region": r.get("region") or "Unassigned"} for r in res["by_region"].rows],
            "theme_colors": {k: v.get("color") for k, v in (bundle["domain"].get("driver_themes") or {}).items()},
            "theme_descriptions": {k: v.get("description") for k, v in (bundle["domain"].get("driver_themes") or {}).items()},
        },
        res,
    )


def get_worklist_page(
    auth: dict[str, str],
    *,
    risk_band: str = "",
    action_type: str = "",
    region: str = "",
    tier: str = "",
    customer_type: str = "",
    top_theme: str = "",
    am_name: str = "",
    search: str = "",
    limit: int = 60,
    offset: int = 0,
    force_refresh: bool = False,
) -> dict[str, Any]:
    bundle = load_bundle()
    res = run_batch(
        [
            (
                "worklist",
                "worklist_page",
                {
                    "risk_band": risk_band,
                    "action_type": action_type,
                    "region": region,
                    "tier": tier,
                    "customer_type": customer_type,
                    "top_theme": top_theme,
                    "am_name": am_name,
                    "search": search,
                    "limit": limit,
                    "offset": offset,
                },
            ),
            ("ams", "account_managers", None),
            ("recs", "case_recommendations_all", None),
            ("reviews", "case_reviews_all", None),
        ],
        auth,
        force_refresh=force_refresh,
    )
    recs = _enrich_recommendations(res["recs"].rows, res["reviews"].rows, bundle["playbooks"])
    rec_map = {str(r["customer_id"]): r for r in recs}
    rows = []
    total_matching = 0
    for row in res["worklist"].rows:
        if not total_matching:
            total_matching = int(row.get("total_matching") or 0)
        rec = rec_map.get(str(row["customer_id"]))
        rows.append({
            **row,
            "has_recommendation": bool(rec),
            "suggested_action": rec.get("suggested_action") if rec else None,
            "action_label": rec.get("action_label") if rec else None,
            "review_status": rec.get("review_status") if rec else None,
        })

    return _envelope(
        {
            "rows": rows,
            "total_matching": total_matching,
            "limit": limit,
            "offset": offset,
            "account_managers": res["ams"].rows,
        },
        res,
    )


def get_c360_page(auth: dict[str, str], customer_id: str, *, force_refresh: bool = False) -> dict[str, Any]:
    bundle = load_bundle()
    cid = str(customer_id or "").strip()
    if not cid:
        top_res = run_batch([("top", "worklist_top", {"limit": 1})], auth)
        cid = str(top_res["top"].rows[0]["customer_id"]) if top_res["top"].rows else ""

    res = run_batch(
        [
            ("profile", "case_profile", {"customer_id": cid}),
            ("drivers", "case_drivers", {"customer_id": cid}),
            ("evidence", "case_evidence_for_customer", {"customer_id": cid}),
            ("orders", "case_orders_monthly", {"customer_id": cid}),
            ("recs", "case_recommendations_all", None),
            ("reviews", "case_reviews_all", None),
        ],
        auth,
        force_refresh=force_refresh,
    )
    profile = res["profile"].rows[0] if res["profile"].rows else None
    all_recs = _enrich_recommendations(res["recs"].rows, res["reviews"].rows, bundle["playbooks"])
    rec = next((r for r in all_recs if str(r.get("customer_id")) == cid), None)
    cust_reviews = [r for r in res["reviews"].rows if str(r.get("customer_id")) == cid]

    # Map top_theme -> suggested playbook rule
    rules = bundle["playbooks"].get("rules") or []
    theme = (profile or {}).get("top_theme") or ""
    matched_rules = [r for r in rules if theme in (r.get("themes") or [])]

    return _envelope(
        {
            "customer_id": cid,
            "profile": profile,
            "drivers": res["drivers"].rows,
            "evidence": res["evidence"].rows,
            "orders_monthly": res["orders"].rows,
            "recommendation": rec,
            "reviews": cust_reviews,
            "matched_rules": matched_rules,
        },
        res,
    )


def get_review_page(auth: dict[str, str], *, force_refresh: bool = False) -> dict[str, Any]:
    bundle = load_bundle()
    res = run_batch(
        [
            ("recs", "case_recommendations_all", None),
            ("reviews", "case_reviews_all", None),
            ("ev_counts", "case_evidence_counts", None),
        ],
        auth,
        force_refresh=force_refresh,
    )
    recs = _enrich_recommendations(res["recs"].rows, res["reviews"].rows, bundle["playbooks"])
    return _envelope(
        {
            "recommendations": recs,
            "reviews": res["reviews"].rows,
            "evidence_summary": res["ev_counts"].rows,
            "playbooks": bundle["playbooks"].get("rules") or [],
            "escalation_rules": bundle["playbooks"].get("escalation_rules") or [],
            "review_table": (bundle["module"].get("review_store") or {}).get("table"),
        },
        res,
    )


def submit_review(
    auth: dict[str, str],
    *,
    customer_id: str,
    as_of_date: str,
    decision: str,
    reviewer_note: str,
    reviewer: str,
    recommendation_snapshot: str,
) -> dict[str, Any]:
    saved = append_review_decision(
        auth,
        customer_id=customer_id,
        as_of_date=as_of_date,
        decision=decision,
        reviewer_note=reviewer_note,
        reviewer=reviewer,
        recommendation_snapshot=recommendation_snapshot,
    )
    return {"status": "ok", "review": saved}


def get_playbooks_page(auth: dict[str, str], *, force_refresh: bool = False) -> dict[str, Any]:
    bundle = load_bundle()
    res = run_batch(
        [
            ("recs", "case_recommendations_all", None),
            ("themes", "driver_themes", None),
        ],
        auth,
        force_refresh=force_refresh,
    )
    action_counts: dict[str, int] = defaultdict(int)
    for r in res["recs"].rows:
        action_counts[str(r.get("suggested_action") or "monitor_only")] += 1
    theme_counts: dict[str, int] = defaultdict(int)
    for r in res["themes"].rows:
        if r.get("risk_band") == "High":
            theme_counts[str(r.get("theme") or "")] += int(r.get("driver_mentions") or 0)

    rules = []
    for rule in bundle["playbooks"].get("rules") or []:
        ac = rule.get("action_code")
        rules.append({
            **rule,
            "live_recommendation_count": action_counts.get(ac, 0),
            "high_band_driver_mentions": sum(theme_counts.get(t, 0) for t in (rule.get("themes") or [])),
        })
    return _envelope(
        {
            "rules": rules,
            "action_counts": dict(action_counts),
            "escalation_rules": bundle["playbooks"].get("escalation_rules") or [],
        },
        res,
    )


def get_model_page(auth: dict[str, str], *, force_refresh: bool = False) -> dict[str, Any]:
    bundle = load_bundle()
    res = run_batch(
        [
            ("models", "model_quality", None),
            ("splits", "prediction_splits", None),
            ("calibration", "calibration_bins", None),
            ("france_trap", "france_trap_check", None),
            ("delivery", "ops_delivery_monthly", None),
            ("quality", "ops_quality_monthly", None),
            ("commercial", "ops_commercial_monthly", None),
        ],
        auth,
        force_refresh=force_refresh,
    )
    # Pivot model_quality long rows -> list per model
    by_model: dict[str, dict[str, Any]] = {}
    for row in res["models"].rows:
        m = row["model"]
        entry = by_model.setdefault(m, {"model": m, "split": row.get("split"), "model_run_id": row.get("model_run_id")})
        entry[row["metric"]] = row["value"]
    order = ["xgboost_calibrated", "logistic_regression", "rule_gap"]
    comparison = [by_model[k] for k in order if k in by_model] + [v for k, v in by_model.items() if k not in order]

    # Summarize plant late delivery rates (highlighting P-NL01 spike)
    del_by_plant_month: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in res["delivery"].rows:
        del_by_plant_month[str(row.get("shipping_plant") or "?")].append(row)

    # Summarize quality cases by month for top defect codes
    qual_by_defect: dict[str, int] = defaultdict(int)
    for row in res["quality"].rows:
        qual_by_defect[str(row.get("defect_code") or "UNKNOWN")] += int(row.get("quality_cases") or 0)

    return _envelope(
        {
            "comparison": comparison,
            "splits": res["splits"].rows,
            "calibration": res["calibration"].rows,
            "france_trap": res["france_trap"].rows,
            "ops_delivery": res["delivery"].rows,
            "ops_delivery_by_plant": dict(del_by_plant_month),
            "ops_quality": res["quality"].rows,
            "ops_quality_totals": sorted(
                [{"defect_code": k, "cases": v} for k, v in qual_by_defect.items()],
                key=lambda x: x["cases"],
                reverse=True,
            ),
            "ops_commercial": res["commercial"].rows,
            "stories": bundle["domain"].get("designed_stories") or [],
            "models_registry": (bundle["module"].get("pipeline") or {}).get("models") or {},
        },
        res,
    )


def get_agentops_page(auth: dict[str, str], *, force_refresh: bool = False) -> dict[str, Any]:
    bundle = load_bundle()
    res = run_batch(
        [
            ("ev_counts", "case_evidence_counts", None),
            ("recs", "case_recommendations_all", None),
            ("reviews", "case_reviews_all", None),
        ],
        auth,
        force_refresh=force_refresh,
    )
    pipeline_cfg = bundle["module"].get("pipeline") or {}
    now = time.monotonic()
    if not force_refresh and now < _PIPELINE_CACHE["exp"] and _PIPELINE_CACHE["updates"]:
        pipeline_state = _PIPELINE_CACHE["state"]
        pipeline_updates = _PIPELINE_CACHE["updates"]
    else:
        pipeline_updates = []
        pipeline_state = "UNKNOWN"
        try:
            kind, token = parse_auth(auth)
            client = client_for(kind, token)
            pid = pipeline_cfg.get("id")
            if pid:
                p = client.pipelines.get(pid)
                pipeline_state = str(p.state.value if p.state else "IDLE")
                for u in (p.latest_updates or [])[:8]:
                    pipeline_updates.append({
                        "update_id": u.update_id,
                        "state": str(u.state.value if u.state else ""),
                        "creation_time": u.creation_time,
                    })
                _PIPELINE_CACHE.update({"exp": now + 60.0, "state": pipeline_state, "updates": pipeline_updates})
        except Exception:  # noqa: BLE001
            pass

    return _envelope(
        {
            "pipeline": {
                **pipeline_cfg,
                "state": pipeline_state,
                "updates": pipeline_updates,
            },
            "raci_workflow": bundle["domain"].get("raci_workflow") or [],
            "evidence_summary": res["ev_counts"].rows,
            "recommendation_count": len(res["recs"].rows),
            "review_count": len(res["reviews"].rows),
            "escalation_rules": bundle["playbooks"].get("escalation_rules") or [],
        },
        res,
    )


def get_audit_page(auth: dict[str, str], *, force_refresh: bool = False) -> dict[str, Any]:
    bundle = load_bundle()
    res = run_batch(
        [
            ("reviews", "case_reviews_all", None),
            ("recs", "case_recommendations_all", None),
        ],
        auth,
        force_refresh=force_refresh,
    )
    recs = _enrich_recommendations(res["recs"].rows, res["reviews"].rows, bundle["playbooks"])
    return _envelope(
        {
            "reviews": res["reviews"].rows,
            "stats": {
                "total_recommendations": len(recs),
                "pending": sum(1 for r in recs if r["review_status"] == "pending"),
                "approved": sum(1 for r in recs if r["review_status"] == "approved"),
                "edited": sum(1 for r in recs if r["review_status"] == "approved (edited)"),
                "rejected": sum(1 for r in recs if r["review_status"] == "rejected"),
            },
            "guardrails": bundle["domain"].get("guardrails") or [],
        },
        res,
    )


# ---------------------------------------------------------------------------
# NEW: Data Quality, Source Inventory & Semantic Model Lineage Page
# ---------------------------------------------------------------------------

def get_data_lineage_page(auth: dict[str, str], *, force_refresh: bool = False) -> dict[str, Any]:
    bundle = load_bundle()
    res = run_batch(
        [
            ("dq_health", "dq_health", None),
            ("sources", "dq_source_summary", None),
            ("file_quality", "dq_file_quality_summary", None),
            ("manifest", "dq_file_manifest_summary", None),
            ("duplicates", "dq_key_duplicates", None),
            ("col_profile", "dq_column_profile", None),
            ("quarantine", "dq_quarantine_summary", None),
        ],
        auth,
        force_refresh=force_refresh,
    )

    # Build lookup maps to enrich declarative lineage nodes with live DQ facts
    src_by_key = {f"{r['source_system']}.{r['entity']}": r for r in res["sources"].rows}
    dup_by_key = {f"{r['source_system']}.{r['entity']}": r for r in res["duplicates"].rows}
    dq_kpi = {r["dimension"]: r["value"] for r in res["dq_health"].rows if r.get("section") == "kpi"}

    sparse_lookup: dict[tuple[str, str, str], str] = {}
    for s in bundle["schema"].get("expected_sparse_columns") or []:
        sparse_lookup[(s["source_system"], s["entity"], s["column_name"])] = s["reason"]

    # Enrich column profile with expected-sparsity classification & severity
    rules = bundle["semantic"].get("business_rules") or {}
    warn_thr = float(rules.get("dq_null_warn_threshold", 0.50))
    caution_thr = float(rules.get("dq_null_caution_threshold", 0.10))
    enriched_cols = []
    for col in res["col_profile"].rows:
        key = (col["source_system"], col["entity"], col["column_name"])
        expected_reason = sparse_lookup.get(key)
        null_rate = float(col.get("null_rate") or 0.0)
        if expected_reason:
            severity = "expected"
        elif null_rate >= warn_thr:
            severity = "warn"
        elif null_rate >= caution_thr:
            severity = "caution"
        else:
            severity = "ok"
        enriched_cols.append({
            **col,
            "expected_sparse": bool(expected_reason),
            "expected_reason": expected_reason,
            "severity": severity,
        })

    # Enrich lineage nodes
    lineage = bundle["lineage"]
    enriched_nodes = []
    for node in lineage.get("nodes") or []:
        n = dict(node)
        dq_key = n.get("dq_key")
        if dq_key and dq_key in src_by_key:
            sr = src_by_key[dq_key]
            dr = dup_by_key.get(dq_key) or {}
            n["live"] = {
                "status": sr.get("status"),
                "rows_landed": sr.get("rows_landed"),
                "expected_rows": sr.get("expected_rows"),
                "row_delta": sr.get("row_delta"),
                "file_count": sr.get("file_count"),
                "last_ingested_at": sr.get("last_ingested_at"),
                "has_duplicates": bool(dr.get("has_duplicates")),
                "duplicate_rows": int(dr.get("duplicate_row_estimate") or 0),
            }
        elif n["id"] == "slv_quarantine":
            n["live"] = {
                "status": "QUARANTINED" if int(dq_kpi.get("quarantine_rows") or 0) > 0 else "PASS",
                "rows_landed": int(dq_kpi.get("quarantine_rows") or 0),
            }
        enriched_nodes.append(n)

    # Metric view contracts from semantic model
    metric_views = []
    for ds_id, ds in (bundle["semantic"].get("datasets") or {}).items():
        if ds.get("kind") == "metric_view":
            metric_views.append({
                "id": ds_id,
                "uc_name": ds["uc_name"],
                "grain": ds.get("grain"),
                "lineage_node": ds.get("lineage_node"),
                "dimensions": list((ds.get("dimensions") or {}).items()),
                "measures": list((ds.get("measures") or {}).items()),
            })

    validation_errors = validate_bundle(bundle)
    manifest_summary = res["manifest"].rows[0] if res["manifest"].rows else {}

    return _envelope(
        {
            "kpi": {
                "sources_pass": int(dq_kpi.get("sources_pass") or 0),
                "sources_under": int(dq_kpi.get("sources_under") or 0),
                "sources_over": int(dq_kpi.get("sources_over") or 0),
                "quarantine_rows": int(dq_kpi.get("quarantine_rows") or 0),
                "total_files": int(manifest_summary.get("total_files") or 0),
                "total_rows": int(manifest_summary.get("total_rows") or 0),
                "duplicate_tables": sum(1 for r in res["duplicates"].rows if r.get("has_duplicates")),
                "latest_ingested_at": manifest_summary.get("last_ingested_at"),
                "unexpected_high_nulls": sum(1 for c in enriched_cols if c["severity"] == "warn"),
            },
            "lineage": {
                "source_mode": lineage.get("lineage_source"),
                "system_lineage_status": lineage.get("system_lineage_status"),
                "pipeline": lineage.get("pipeline"),
                "live_silver_schema": lineage.get("live_silver_schema"),
                "layers": lineage.get("layers") or [],
                "nodes": enriched_nodes,
                "edges": lineage.get("edges") or [],
            },
            "sources": res["sources"].rows,
            "file_quality": res["file_quality"].rows,
            "manifest_summary": manifest_summary,
            "duplicates": res["duplicates"].rows,
            "column_profile": enriched_cols,
            "quarantine": res["quarantine"].rows,
            "metric_views": metric_views,
            "ontology_summary": {
                "entity_types": len((bundle["schema"].get("types") or {})),
                "relations": len((bundle["schema"].get("relations") or {})),
                "expected_sparse_count": len(sparse_lookup),
                "validation_errors": validation_errors,
                "valid": len(validation_errors) == 0,
            },
            "dq_thresholds": {
                "null_warn_threshold": warn_thr,
                "null_caution_threshold": caution_thr,
            },
        },
        res,
    )
