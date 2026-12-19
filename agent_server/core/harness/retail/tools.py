"""Main-agent tools: run_query, root_cause, load_skill, emit_artifact, read_case."""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any

from langchain_core.tools import StructuredTool
from platform_models.auth import current_user_token
from pydantic import BaseModel, Field

from agent_server.core.harness.retail.access import (
    ROOT_CAUSE_QUERIES,
    query_allowed,
    theme_to_action,
)
from agent_server.core.harness.retail.cases import read_case, write_case
from agent_server.core.harness.retail.skills import load_skill_body, skill_allowed_for_role
from agent_server.core.harness.retail.verify import (
    verify_action,
    verify_artifact,
    verify_citations,
)

logger = logging.getLogger(__name__)

MAX_TOOL_CHARS = 2000
MAX_ROWS = 15
MAX_DRIVERS = 5

# Populated per turn by the retail node / API before invoke.
_TURN: dict[str, Any] = {}


def set_turn_context(
    *,
    role: str,
    conversation_id: str,
    page_brief: dict[str, Any] | None = None,
    auth: dict[str, str] | None = None,
) -> None:
    _TURN.clear()
    _TURN.update(
        {
            "role": role or "exec",
            "conversation_id": conversation_id or "anon",
            "page_brief": page_brief or {},
            "auth": auth,
            "artifacts": [],
            "query_ids": [],
            "skill_names": [],
            "truncated": False,
        }
    )


def get_turn_context() -> dict[str, Any]:
    return _TURN


def pop_emitted_artifacts() -> list[dict[str, Any]]:
    arts = list(_TURN.get("artifacts") or [])
    _TURN["artifacts"] = []
    return arts


def _auth_dict() -> dict[str, str]:
    if isinstance(_TURN.get("auth"), dict) and _TURN["auth"]:
        return dict(_TURN["auth"])
    token = current_user_token()
    if token:
        return {"user": token}
    return {"app": "sp"}


def _clip(payload: Any, *, max_chars: int = MAX_TOOL_CHARS) -> tuple[Any, bool]:
    text = json.dumps(payload, ensure_ascii=False, default=str)
    if len(text) <= max_chars:
        return payload, False
    # Prefer shrinking rows.
    if isinstance(payload, dict) and isinstance(payload.get("rows"), list):
        rows = list(payload["rows"])
        while rows and len(json.dumps({**payload, "rows": rows}, ensure_ascii=False, default=str)) > max_chars:
            rows.pop()
        out = {**payload, "rows": rows, "truncated": True}
        return out, True
    return {"truncated": True, "preview": text[: max_chars - 40]}, True


def _run_semantic(query_id: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    from modules.retail_ai.query_engine import RetailQueryError, run_query

    try:
        result = run_query(query_id, _auth_dict(), params or {})
    except RetailQueryError as exc:
        return {"query_id": query_id, "error": str(exc), "rows": []}
    except Exception as exc:  # noqa: BLE001
        logger.exception("run_query failed id=%s", query_id)
        return {"query_id": query_id, "error": str(exc), "rows": []}

    rows = list(result.rows or [])[:MAX_ROWS]
    payload = {
        "query_id": query_id,
        "columns": list(result.columns or []),
        "rows": rows,
        "row_count": len(rows),
        "as_of": result.as_of,
        "cached": result.cached,
        "error": result.error,
    }
    clipped, truncated = _clip(payload)
    if truncated:
        _TURN["truncated"] = True
    ids = _TURN.setdefault("query_ids", [])
    if query_id not in ids:
        ids.append(query_id)
    return clipped if isinstance(clipped, dict) else payload


# ----- tool args -----


class RunQueryArgs(BaseModel):
    query_id: str = Field(description="Allowlisted semantic query id from northvale_semantic.yml")
    params: dict[str, Any] = Field(default_factory=dict, description="Named query params")


class RootCauseArgs(BaseModel):
    customer_id: str | None = Field(default=None, description="Customer id for account-level RCA")
    focus: str | None = Field(
        default=None,
        description="Optional focus: plant, region, theme, or market",
    )


class LoadSkillArgs(BaseModel):
    name: str = Field(description="Skill name: rca-exec, rca-kam, rca-lead, rca-ds, dashboard-design")


class EmitArtifactArgs(BaseModel):
    kind: str = Field(description="dashboard | doc | slides | worksheet")
    title: str = Field(description="Short artifact title")
    data: dict[str, Any] = Field(default_factory=dict, description="Kind-specific payload")


class ReadCaseArgs(BaseModel):
    customer_id: str = Field(description="Customer id for a previously written case file")


def _tool_run_query(query_id: str, params: dict[str, Any] | None = None) -> str:
    role = _TURN.get("role") or "exec"
    if not query_allowed(role, query_id):
        return json.dumps(
            {
                "error": f"Query '{query_id}' is not allowed for role '{role}'.",
                "allowed_hint": "Use a query from your persona page_queries / data_access.",
            }
        )
    # Drop unknown nested noise; engine coerces known params.
    clean_params = {str(k): v for k, v in (params or {}).items() if v is not None and v != ""}
    return json.dumps(_run_semantic(query_id, clean_params), ensure_ascii=False, default=str)


def _pick_theme_from_rows(theme_rows: list[dict[str, Any]]) -> str:
    if not theme_rows:
        return "unclear"
    best = max(
        theme_rows,
        key=lambda r: float(r.get("revenue_at_risk_eur") or r.get("driver_mentions") or r.get("high_risk_customers") or 0),
    )
    return str(best.get("top_theme") or best.get("theme") or "unclear")


def _france_is_trap(rows: list[dict[str, Any]]) -> bool:
    if not rows:
        return False
    # france_trap_check compares High rates; treat as trap when France high-share is clearly lower.
    for row in rows:
        label = str(row.get("region") or row.get("country") or row.get("cohort") or "").upper()
        if "FRANCE" in label or label == "FR":
            return True
        if row.get("is_trap") or row.get("market_trap"):
            return True
    # Heuristic: presence of the query result with a france_high_share column below rest.
    fr = next((r for r in rows if "france" in json.dumps(r).lower()), None)
    if not fr:
        return False
    fr_rate = fr.get("high_rate") or fr.get("high_risk_share") or fr.get("france_high_share")
    rest_rate = fr.get("rest_high_rate") or fr.get("rest_high_share")
    try:
        if fr_rate is not None and rest_rate is not None and float(fr_rate) < float(rest_rate) * 0.6:
            return True
    except (TypeError, ValueError):
        pass
    return False


def _tool_root_cause(customer_id: str | None = None, focus: str | None = None) -> str:
    role = _TURN.get("role") or "exec"
    brief = _TURN.get("page_brief") or {}
    cid = (customer_id or (brief.get("selection") or {}).get("id") or "").strip() or None
    query_ids = ROOT_CAUSE_QUERIES.get(role, ROOT_CAUSE_QUERIES["exec"])
    bundles: dict[str, Any] = {}
    for qid in query_ids:
        params: dict[str, Any] = {}
        if cid and qid in {
            "case_profile",
            "case_drivers",
            "case_evidence_for_customer",
            "case_recommendations_all",
            "case_reviews_all",
        }:
            params["customer_id"] = cid
        if role == "kam" and brief.get("filters", {}).get("am_name"):
            params.setdefault("am_name", brief["filters"]["am_name"])
        bundles[qid] = _run_semantic(qid, params)

    theme = "unclear"
    evidence_ids: list[str] = []
    evidence_rows: list[dict[str, Any]] = []
    drivers: list[dict[str, Any]] = []
    action = "monitor_only"
    plant = None
    defect = None
    is_s6 = False
    metrics: dict[str, Any] = {}

    if role == "exec":
        theme = _pick_theme_from_rows(bundles.get("churn_risk_by_theme", {}).get("rows") or [])
        if theme == "unclear":
            theme = _pick_theme_from_rows(bundles.get("driver_themes", {}).get("rows") or [])
        is_s6 = _france_is_trap(bundles.get("france_trap_check", {}).get("rows") or [])
        if is_s6 and (focus or "").lower() in ("", "market", "france", None):
            theme = "Market"
        # Plant concentration from ops delivery
        delivery = bundles.get("ops_delivery_monthly", {}).get("rows") or []
        if delivery:
            top = max(delivery, key=lambda r: float(r.get("late_delivery_rate") or r.get("late_deliveries") or 0))
            plant = top.get("shipping_plant") or top.get("plant")
            if plant and theme == "unclear":
                theme = "Delivery"
        quality = bundles.get("ops_quality_monthly", {}).get("rows") or []
        if quality:
            top_q = max(quality, key=lambda r: float(r.get("quality_cases") or r.get("high_severity_cases") or 0))
            defect = top_q.get("defect_code")
            if defect and str(defect).upper() == "DELAMINATION":
                theme = "Quality"
        kpi_rows = bundles.get("portfolio_kpi", {}).get("rows") or []
        if kpi_rows:
            metrics = {k: kpi_rows[0].get(k) for k in kpi_rows[0] if k != "as_of_date"}
        action = theme_to_action(theme)

    elif role in ("kam", "lead"):
        profile_rows = bundles.get("case_profile", {}).get("rows") or []
        profile = profile_rows[0] if profile_rows else {}
        theme = str(profile.get("top_theme") or "unclear")
        plant = profile.get("shipping_plant") or profile.get("plant_name")
        drivers = (bundles.get("case_drivers", {}).get("rows") or [])[:MAX_DRIVERS]
        ev_rows = bundles.get("case_evidence_for_customer", {}).get("rows") or []
        for row in ev_rows:
            eid = str(row.get("evidence_id") or "").strip()
            if eid:
                evidence_ids.append(eid)
                evidence_rows.append(
                    {
                        "id": eid,
                        "type": row.get("evidence_type"),
                        "theme": row.get("theme"),
                        "text": str(row.get("evidence_text") or "")[:160],
                    }
                )
        rec_rows = bundles.get("case_recommendations_all", {}).get("rows") or []
        if cid:
            rec_rows = [r for r in rec_rows if str(r.get("customer_id")) == cid] or rec_rows
        if rec_rows:
            action = str(rec_rows[0].get("suggested_action") or theme_to_action(theme))
            cited = str(rec_rows[0].get("cited_evidence_ids") or "")
            if cited:
                evidence_ids = verify_citations([x.strip() for x in cited.split(",")], evidence_ids) or evidence_ids
        else:
            action = theme_to_action(theme)
        metrics = {
            "risk_band": profile.get("risk_band"),
            "churn_probability": profile.get("churn_probability"),
            "revenue_at_risk_eur": profile.get("revenue_at_risk_eur"),
            "customer_name": profile.get("customer_name"),
        }
        if role == "lead":
            reviews = bundles.get("case_reviews_all", {}).get("rows") or []
            metrics["prior_reviews"] = len(reviews)

    else:  # ds
        is_s6 = _france_is_trap(bundles.get("france_trap_check", {}).get("rows") or [])
        theme = "Market" if is_s6 else "unclear"
        mq = bundles.get("model_quality", {}).get("rows") or []
        metrics["model_quality"] = mq[:12]
        metrics["dq"] = (bundles.get("dq_health", {}).get("rows") or [])[:8]
        metrics["splits"] = (bundles.get("prediction_splits", {}).get("rows") or [])[:8]
        action = "monitor_only"

    action = verify_action(action, theme=theme)
    evidence_ids = verify_citations(evidence_ids, evidence_ids)

    result = {
        "role": role,
        "customer_id": cid,
        "theme": theme,
        "is_s6_market_trap": bool(is_s6 or theme == "Market"),
        "plant": plant,
        "defect": defect,
        "suggested_action": action,
        "evidence_ids": evidence_ids[:12],
        "evidence": evidence_rows[:8],
        "drivers": drivers,
        "metrics": metrics,
        "focus": focus,
        "synthetic_notice": True,
    }

    if cid:
        write_case(
            str(_TURN.get("conversation_id") or "anon"),
            cid,
            {
                "theme": theme,
                "suggested_action": action,
                "evidence_ids": evidence_ids,
                "as_of": bundles.get("case_profile", {}).get("as_of"),
                "is_s6_market_trap": result["is_s6_market_trap"],
            },
        )

    clipped, truncated = _clip(result)
    if truncated:
        _TURN["truncated"] = True
    return json.dumps(clipped, ensure_ascii=False, default=str)


def _tool_load_skill(name: str) -> str:
    role = _TURN.get("role") or "exec"
    try:
        body = load_skill_body(name, role=role)
    except (KeyError, PermissionError, FileNotFoundError) as exc:
        return json.dumps({"error": str(exc)})
    names = _TURN.setdefault("skill_names", [])
    if name not in names:
        names.append(name)
    return body


def _artifact_text_summary(kind: str, title: str, data: dict[str, Any]) -> str:
    """Plain-text body for copy/download in the artifact panel."""
    lines: list[str] = [title or kind]
    if kind == "dashboard":
        question = str(data.get("question") or "").strip()
        if question:
            lines = [question]
        rng = str(data.get("range") or "").strip()
        if rng:
            lines.append(rng)
        for kpi in list(data.get("kpis") or [])[:6]:
            if not isinstance(kpi, dict):
                continue
            label = str(kpi.get("label") or "").strip()
            value = kpi.get("value")
            if label or value is not None:
                lines.append(f"{label}: {value}")
        main = data.get("main") or {}
        marks = main.get("marks") or main.get("rows") or main.get("series") or []
        for m in list(marks)[:12]:
            if not isinstance(m, dict):
                continue
            label = str(m.get("label") or m.get("name") or m.get("id") or "").strip()
            value = m.get("value")
            if value is None:
                value = m.get("revenue_at_risk_eur")
            if value is None:
                value = m.get("y")
            if label:
                lines.append(f"{label}\t{value if value is not None else ''}")
    elif kind == "doc":
        heading = str(data.get("heading") or title or "").strip()
        if heading:
            lines = [heading]
        for block in list(data.get("blocks") or []):
            if not isinstance(block, dict):
                continue
            if block.get("p"):
                lines.append(str(block["p"]))
            for item in list(block.get("ul") or []):
                lines.append(f"- {item}")
    elif kind == "slides":
        for i, slide in enumerate(list(data.get("slides") or [])[:8], start=1):
            if not isinstance(slide, dict):
                continue
            lines.append(f"{i}. {slide.get('title') or 'Slide'}")
            for b in list(slide.get("bullets") or [])[:5]:
                lines.append(f"  - {b}")
    elif kind == "worksheet":
        cols = list(data.get("columns") or [])
        if cols:
            lines.append("\t".join(str(c) for c in cols))
        for row in list(data.get("rows") or [])[:40]:
            if isinstance(row, (list, tuple)):
                lines.append("\t".join(str(c) for c in row))
    existing = data.get("text")
    if isinstance(existing, str) and existing.strip():
        return existing.strip()
    return "\n".join(lines).strip() or (title or kind)


def _tool_emit_artifact(kind: str, title: str, data: dict[str, Any] | None = None) -> str:
    role = _TURN.get("role") or "exec"
    cleaned, err = verify_artifact(kind, data or {}, role=role)
    if err:
        return json.dumps({"error": err})
    # If doc cites evidence, filter against last case when possible.
    if kind == "doc" and isinstance(cleaned.get("cited_evidence_ids"), list):
        cid = (_TURN.get("page_brief") or {}).get("selection", {}).get("id")
        case = read_case(str(_TURN.get("conversation_id") or "anon"), str(cid)) if cid else None
        allowed = (case or {}).get("evidence_ids") or cleaned.get("cited_evidence_ids")
        cleaned["cited_evidence_ids"] = verify_citations(cleaned.get("cited_evidence_ids"), allowed)

    cleaned["text"] = _artifact_text_summary(kind, title or kind, cleaned)

    art = {
        "id": f"art_{uuid.uuid4().hex[:12]}",
        "kind": kind,
        "kindLabel": {
            "dashboard": "Dashboard",
            "doc": "Document",
            "slides": "Slides",
            "worksheet": "Worksheet",
        }.get(kind, kind.title()),
        "title": (title or kind)[:80],
        "data": cleaned,
    }
    _TURN.setdefault("artifacts", []).append(art)
    return json.dumps({"ok": True, "artifact_id": art["id"], "kind": kind, "title": art["title"]})


def _tool_read_case(customer_id: str) -> str:
    case = read_case(str(_TURN.get("conversation_id") or "anon"), customer_id)
    if not case:
        return json.dumps({"error": f"No case file for customer '{customer_id}'."})
    return json.dumps(case, ensure_ascii=False, default=str)


def build_read_tools() -> list[StructuredTool]:
    """Read tools shared by the page dock and the full Assistant."""
    return [
        StructuredTool.from_function(
            name="run_query",
            description="Run one allowlisted Northvale semantic query. Role-scoped; no free SQL.",
            func=_tool_run_query,
            args_schema=RunQueryArgs,
        ),
        StructuredTool.from_function(
            name="root_cause",
            description="Deterministic root-cause pack for the active role (theme, evidence, action).",
            func=_tool_root_cause,
            args_schema=RootCauseArgs,
        ),
        StructuredTool.from_function(
            name="load_skill",
            description="Load one role skill or dashboard-design (progressive disclosure).",
            func=_tool_load_skill,
            args_schema=LoadSkillArgs,
        ),
        StructuredTool.from_function(
            name="read_case",
            description="Read a previously saved case file for a customer in this conversation.",
            func=_tool_read_case,
            args_schema=ReadCaseArgs,
        ),
    ]


def build_main_tools() -> list[StructuredTool]:
    """Full Assistant / page dock tools: reads plus emit_artifact (HITL-gated)."""
    return [
        *build_read_tools(),
        StructuredTool.from_function(
            name="emit_artifact",
            description="Emit a dashboard, doc, slides, or worksheet artifact to the panel.",
            func=_tool_emit_artifact,
            args_schema=EmitArtifactArgs,
        ),
    ]


# Re-export for tests
__all__ = [
    "build_main_tools",
    "build_read_tools",
    "get_turn_context",
    "pop_emitted_artifacts",
    "set_turn_context",
    "skill_allowed_for_role",
]
