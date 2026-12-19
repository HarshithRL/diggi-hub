"""Deterministic harness checks for citations, actions, and artifacts."""

from __future__ import annotations

from typing import Any

APPROVED_ACTIONS = frozenset(
    {
        "schedule_am_call",
        "offer_delivery_recovery_plan",
        "investigate_quality_batch",
        "review_open_quotes",
        "resolve_payment_overdue",
        "monitor_only",
    }
)

RETENTION_ACTIONS = APPROVED_ACTIONS - {"monitor_only"}

ROLE_ARTIFACT_KINDS = {
    "exec": frozenset({"dashboard", "slides", "doc"}),
    "kam": frozenset({"doc"}),
    "lead": frozenset({"doc"}),
    "ds": frozenset({"worksheet", "dashboard"}),
}

MAX_DASHBOARD_KPIS = 6
MAX_SLIDES = 8
MAX_WORKSHEET_ROWS = 30
MAX_MAIN_MARKS = 12


def verify_action(action: str | None, *, theme: str | None = None) -> str:
    """Normalize to the closed enum. Market theme forces monitor_only."""
    norm = (action or "").strip().lower() or "monitor_only"
    if norm not in APPROVED_ACTIONS:
        norm = "monitor_only"
    if (theme or "").strip() == "Market" and norm in RETENTION_ACTIONS:
        return "monitor_only"
    return norm


def verify_citations(
    cited: list[str] | None,
    allowed: list[str] | set[str] | frozenset[str] | None,
) -> list[str]:
    """Keep only evidence ids present in the case pack."""
    allow = {str(x).strip() for x in (allowed or []) if str(x).strip()}
    out: list[str] = []
    for raw in cited or []:
        eid = str(raw).strip()
        if eid and eid in allow and eid not in out:
            out.append(eid)
    return out


def verify_artifact(
    kind: str,
    data: dict[str, Any] | None,
    *,
    role: str | None,
) -> tuple[dict[str, Any], str | None]:
    """Validate artifact payload. Returns (cleaned_data, error_or_none)."""
    role_key = role if role in ROLE_ARTIFACT_KINDS else "exec"
    allowed_kinds = ROLE_ARTIFACT_KINDS[role_key]
    if kind not in allowed_kinds:
        return {}, f"Role '{role_key}' cannot emit artifact kind '{kind}'."

    payload = dict(data or {})

    if kind == "dashboard":
        kpis = list(payload.get("kpis") or [])
        if len(kpis) > MAX_DASHBOARD_KPIS:
            return {}, f"Dashboard may have at most {MAX_DASHBOARD_KPIS} KPIs."
        main = payload.get("main") or {}
        marks = main.get("marks") or main.get("rows") or main.get("series") or []
        if isinstance(marks, list) and len(marks) > MAX_MAIN_MARKS:
            return {}, f"Dashboard main view may have at most {MAX_MAIN_MARKS} marks."
        if not payload.get("question"):
            return {}, "Dashboard requires a question."
        return payload, None

    if kind == "slides":
        slides = list(payload.get("slides") or [])
        if len(slides) > MAX_SLIDES:
            return {}, f"Slides may have at most {MAX_SLIDES} slides."
        return payload, None

    if kind == "worksheet":
        rows = list(payload.get("rows") or [])
        if len(rows) > MAX_WORKSHEET_ROWS:
            return {}, f"Worksheet may have at most {MAX_WORKSHEET_ROWS} rows."
        return payload, None

    if kind == "doc":
        return payload, None

    return {}, f"Unknown artifact kind '{kind}'."
