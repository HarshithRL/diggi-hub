"""Role → allowlisted semantic query ids (from persona YAML + page_queries)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

# Query ids each role may call via run_query / root_cause.
# Built from persona page_queries + data_access intent in config/*.yml.
ROLE_QUERY_ALLOWLIST: dict[str, frozenset[str]] = {
    "exec": frozenset(
        {
            "portfolio_kpi",
            "churn_risk_by_region",
            "churn_risk_by_tier",
            "churn_risk_by_type",
            "churn_risk_by_theme",
            "risk_trend",
            "driver_themes",
            "worklist_top",
            "model_quality",
            "case_recommendations_all",
            "case_reviews_all",
            "dq_health",
            "ops_delivery_monthly",
            "ops_quality_monthly",
            "ops_commercial_monthly",
            "france_trap_check",
        }
    ),
    "kam": frozenset(
        {
            "worklist_page",
            "account_managers",
            "case_profile",
            "case_drivers",
            "case_evidence_for_customer",
            "case_orders_monthly",
            "case_recommendations_all",
            "case_reviews_all",
            "segments_scatter",
        }
    ),
    "lead": frozenset(
        {
            "case_recommendations_all",
            "case_evidence_for_customer",
            "case_profile",
            "case_drivers",
            "case_reviews_all",
            "worklist_page",
            "worklist_top",
            "dq_health",
            "segments_scatter",
        }
    ),
    "ds": frozenset(
        {
            "model_quality",
            "prediction_splits",
            "calibration_bins",
            "france_trap_check",
            "dq_health",
            "dq_source_summary",
            "dq_file_quality_summary",
            "dq_file_manifest_summary",
            "dq_key_duplicates",
            "dq_column_profile",
            "dq_quarantine_summary",
            "ops_delivery_monthly",
            "ops_quality_monthly",
            "ops_commercial_monthly",
            "churn_risk_by_theme",
            "driver_themes",
            "segments_scatter",
        }
    ),
}

ROOT_CAUSE_QUERIES: dict[str, tuple[str, ...]] = {
    "exec": (
        "portfolio_kpi",
        "churn_risk_by_region",
        "churn_risk_by_theme",
        "driver_themes",
        "ops_delivery_monthly",
        "ops_quality_monthly",
        "france_trap_check",
    ),
    "kam": (
        "case_profile",
        "case_drivers",
        "case_evidence_for_customer",
        "case_recommendations_all",
    ),
    "lead": (
        "case_profile",
        "case_drivers",
        "case_evidence_for_customer",
        "case_recommendations_all",
        "case_reviews_all",
    ),
    "ds": (
        "model_quality",
        "prediction_splits",
        "calibration_bins",
        "france_trap_check",
        "dq_health",
        "ops_delivery_monthly",
        "ops_quality_monthly",
    ),
}


def allowed_queries(role: str | None) -> frozenset[str]:
    return ROLE_QUERY_ALLOWLIST.get(role or "exec", ROLE_QUERY_ALLOWLIST["exec"])


def query_allowed(role: str | None, query_id: str) -> bool:
    return query_id in allowed_queries(role)


@lru_cache(maxsize=1)
def _playbooks() -> dict[str, Any]:
    path = (
        Path(__file__).resolve().parents[4]
        / "backend"
        / "modules"
        / "retail_ai"
        / "semantic_model"
        / "playbooks.yml"
    )
    # agent_server/core/harness/retail -> parents[4] = repo root? 
    # __file__ = .../agent_server/core/harness/retail/access.py
    # parents[0]=retail, [1]=harness, [2]=core, [3]=agent_server, [4]=repo root
    if not path.is_file():
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def theme_to_action(theme: str | None) -> str:
    """Map SHAP theme to a default approved action via playbooks."""
    t = (theme or "").strip()
    mapping = {
        "Delivery": "offer_delivery_recovery_plan",
        "Quality": "investigate_quality_batch",
        "Commercial": "review_open_quotes",
        "Payment": "resolve_payment_overdue",
        "Relationship": "schedule_am_call",
        "Ordering": "schedule_am_call",
        "Product mix": "schedule_am_call",
        "Service": "offer_delivery_recovery_plan",
        "Market": "monitor_only",
        "Profile": "monitor_only",
        "unclear": "monitor_only",
    }
    return mapping.get(t, "monitor_only")
