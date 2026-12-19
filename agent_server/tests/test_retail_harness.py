"""Unit tests for the Northvale Retain retail harness (no live warehouse)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[2]
_AGENT = _REPO / "agent_server"
_BACKEND = _REPO / "backend"
_PM = _REPO / "packages" / "platform-models" / "src"
_PD = _REPO / "packages" / "platform-databricks" / "src"
for p in (_REPO, _AGENT, _BACKEND, _PM, _PD):
    s = str(p)
    if s not in sys.path:
        sys.path.insert(0, s)

from agent_server.core.harness.retail.access import query_allowed, theme_to_action
from agent_server.core.harness.retail.brief import brief_chars, normalize_brief, trim_brief
from agent_server.core.harness.retail.cases import read_case, set_cases_root, write_case
from agent_server.core.harness.retail.middleware import slice_messages
from agent_server.core.harness.retail.skills import (
    SKILL_INDEX,
    load_skill_body,
    skill_allowed_for_role,
)
from agent_server.core.harness.retail.tools import (
    build_main_tools,
    build_read_tools,
    set_turn_context,
)
from agent_server.core.harness.retail.verify import (
    verify_action,
    verify_artifact,
    verify_citations,
)


def test_trim_brief_keeps_role_and_drops_attention_first():
    raw = {
        "page_id": "worklist",
        "title": "Worklist",
        "role": "kam",
        "selection": {"id": "C1", "name": "Acme"},
        "kpis": [{"label": f"K{i}", "value": str(i), "baseline": "x" * 40} for i in range(6)],
        "attention": [{"id": f"A{i}", "label": "Account " + ("Z" * 40), "reason": "Delivery"} for i in range(5)],
        "extra_noise": {"dump": list(range(100))},
    }
    brief, truncated = trim_brief(raw, max_chars=400)
    assert brief["role"] == "kam"
    assert brief["page_id"] == "worklist"
    assert brief["selection"]["id"] == "C1"
    assert "extra_noise" not in brief
    assert truncated is True
    assert brief_chars(brief) <= 400
    # attention should be gone or shorter before kpis vanish entirely
    assert "attention" not in brief or len(brief.get("attention") or []) < 5


def test_normalize_brief_rejects_unknown_role():
    brief = normalize_brief({"page_id": "command", "role": "hacker"})
    assert brief["role"] == "exec"


def test_page_and_main_tools_include_data_access():
    reads = {t.name for t in build_read_tools()}
    assert reads == {"run_query", "root_cause", "load_skill", "read_case"}

    tools = build_main_tools()
    names = {t.name for t in tools}
    assert names == reads | {"emit_artifact"}
    assert "append_review_decision" not in names
    # No free-SQL argument on run_query schema
    run_query = next(t for t in tools if t.name == "run_query")
    schema = run_query.args_schema.model_json_schema()
    props = schema.get("properties") or {}
    assert "query_id" in props
    assert "sql" not in props


def test_page_agent_builds_with_tools_and_hitl():
    from agent_server.core.agents.retail_agent import (
        HITL_INTERRUPT_ON,
        build_retail_page_agent,
        get_retail_checkpointer,
    )

    agent = build_retail_page_agent(checkpointer=get_retail_checkpointer())
    assert agent.name == "retail_page"
    assert "emit_artifact" in HITL_INTERRUPT_ON


def test_query_allowlist_by_role():
    assert query_allowed("kam", "case_profile")
    assert not query_allowed("kam", "model_quality")
    assert query_allowed("ds", "model_quality")
    assert not query_allowed("ds", "case_evidence_for_customer")
    assert query_allowed("exec", "france_trap_check")


def test_verify_action_and_market_trap():
    assert verify_action("hack_the_planet") == "monitor_only"
    assert verify_action("schedule_am_call", theme="Market") == "monitor_only"
    assert verify_action("offer_delivery_recovery_plan", theme="Delivery") == "offer_delivery_recovery_plan"
    assert theme_to_action("Quality") == "investigate_quality_batch"
    assert theme_to_action("Market") == "monitor_only"


def test_verify_citations_drops_unknown():
    assert verify_citations(["E1", "E99", "E2"], ["E1", "E2", "E3"]) == ["E1", "E2"]


def test_emit_artifact_role_and_kpi_caps():
    ok, err = verify_artifact(
        "dashboard",
        {"question": "Where is risk?", "kpis": [{"label": str(i), "value": "1"} for i in range(7)]},
        role="exec",
    )
    assert err and "6" in err

    cleaned, err = verify_artifact(
        "dashboard",
        {"question": "Where is risk?", "kpis": [{"label": "A", "value": "1"}]},
        role="exec",
    )
    assert err is None
    assert cleaned["question"] == "Where is risk?"

    _, err = verify_artifact("dashboard", {"question": "x"}, role="kam")
    assert err and "kam" in err.lower()


def test_load_skill_role_gate(tmp_path=None):
    body = load_skill_body("rca-kam", role="kam")
    assert "Account root cause" in body or "KAM" in body or "approved action" in body.lower()
    with pytest.raises(PermissionError):
        load_skill_body("rca-ds", role="kam")
    assert skill_allowed_for_role("dashboard-design", "kam")
    assert set(SKILL_INDEX) >= {"rca-exec", "rca-kam", "rca-lead", "rca-ds", "dashboard-design"}


def test_agents_md_lists_skills_not_bodies():
    from agent_server.core.agents.retail_agent import HARNESS_AGENTS_MD, _load_system_prompt

    prompt = _load_system_prompt()
    assert HARNESS_AGENTS_MD.is_file()
    assert "rca-kam" in prompt
    assert "load_skill" in prompt.lower() or "Skills" in prompt
    # Skill body procedure text should not be inlined
    assert "Progressive disclosure" not in prompt
    assert "Call `root_cause`" not in prompt


def test_history_slice():
    msgs = list(range(20))
    assert slice_messages(msgs, mode="page") == list(range(14, 20))
    assert slice_messages(msgs, mode="main") == list(range(10, 20))


def test_case_file_roundtrip(tmp_path):
    set_cases_root(tmp_path)
    write_case("cv_test", "C1", {"theme": "Delivery", "evidence_ids": ["E1"], "suggested_action": "offer_delivery_recovery_plan"})
    case = read_case("cv_test", "C1")
    assert case["theme"] == "Delivery"
    assert case["evidence_ids"] == ["E1"]


def test_run_query_tool_refuses_cross_role(monkeypatch):
    set_turn_context(role="kam", conversation_id="cv_x", page_brief={})

    def boom(*_a, **_k):
        raise AssertionError("warehouse should not be called for refused query")

    monkeypatch.setattr(
        "agent_server.core.harness.retail.tools._run_semantic",
        boom,
    )
    tools = {t.name: t for t in build_main_tools()}
    out = json.loads(tools["run_query"].invoke({"query_id": "model_quality", "params": {}}))
    assert "error" in out
    assert "not allowed" in out["error"].lower()


def test_root_cause_market_path(monkeypatch):
    set_turn_context(role="exec", conversation_id="cv_y", page_brief={})

    def fake_run(query_id, params=None):
        if query_id == "france_trap_check":
            return {
                "query_id": query_id,
                "rows": [{"region": "FRANCE", "high_rate": 0.06, "rest_high_rate": 0.23}],
                "columns": [],
            }
        if query_id == "churn_risk_by_theme":
            return {"query_id": query_id, "rows": [{"top_theme": "Ordering", "revenue_at_risk_eur": 1}], "columns": []}
        if query_id == "portfolio_kpi":
            return {
                "query_id": query_id,
                "rows": [{"expected_revenue_at_risk_m_eur": 90.3}],
                "columns": [],
            }
        return {"query_id": query_id, "rows": [], "columns": []}

    monkeypatch.setattr("agent_server.core.harness.retail.tools._run_semantic", fake_run)
    tools = {t.name: t for t in build_main_tools()}
    out = json.loads(tools["root_cause"].invoke({"focus": "france"}))
    assert out["theme"] == "Market"
    assert out["is_s6_market_trap"] is True
    assert out["suggested_action"] == "monitor_only"


def test_root_cause_delivery_plant(monkeypatch):
    set_turn_context(role="exec", conversation_id="cv_z", page_brief={})

    def fake_run(query_id, params=None):
        if query_id == "ops_delivery_monthly":
            return {
                "query_id": query_id,
                "rows": [
                    {"shipping_plant": "P-NL01", "late_delivery_rate": 0.4},
                    {"shipping_plant": "P-DE01", "late_delivery_rate": 0.05},
                ],
                "columns": [],
            }
        if query_id == "churn_risk_by_theme":
            return {"query_id": query_id, "rows": [{"top_theme": "Delivery", "revenue_at_risk_eur": 10}], "columns": []}
        return {"query_id": query_id, "rows": [], "columns": []}

    monkeypatch.setattr("agent_server.core.harness.retail.tools._run_semantic", fake_run)
    tools = {t.name: t for t in build_main_tools()}
    out = json.loads(tools["root_cause"].invoke({}))
    assert out["theme"] == "Delivery"
    assert out["plant"] == "P-NL01"
    assert out["suggested_action"] == "offer_delivery_recovery_plan"


def test_emit_artifact_tool(monkeypatch):
    set_turn_context(role="exec", conversation_id="cv_art", page_brief={})
    tools = {t.name: t for t in build_main_tools()}
    out = json.loads(
        tools["emit_artifact"].invoke(
            {
                "kind": "dashboard",
                "title": "Risk",
                "data": {
                    "question": "Where is revenue at risk?",
                    "kpis": [{"label": "RaR", "value": "90", "baseline": "portfolio"}],
                },
            }
        )
    )
    assert out.get("ok") is True
    bad = json.loads(
        tools["emit_artifact"].invoke(
            {
                "kind": "dashboard",
                "title": "Nope",
                "data": {"question": "x", "kpis": [{"label": str(i), "value": "1"} for i in range(7)]},
            }
        )
    )
    assert "error" in bad


def test_load_skill_tool_and_all_skill_bodies():
    tools = {t.name: t for t in build_main_tools()}
    role_for = {
        "rca-exec": "exec",
        "rca-kam": "kam",
        "rca-lead": "lead",
        "rca-ds": "ds",
        "dashboard-design": "exec",
    }
    for name in SKILL_INDEX:
        role = role_for[name]
        set_turn_context(role=role, conversation_id="cv_sk", page_brief={})
        body = tools["load_skill"].invoke({"name": name})
        assert not body.strip().startswith("{"), name
        assert len(body) > 40, name
    set_turn_context(role="kam", conversation_id="cv_sk", page_brief={})
    denied = json.loads(tools["load_skill"].invoke({"name": "rca-ds"}))
    assert "error" in denied


def test_root_cause_query_sets_are_allowlisted():
    from agent_server.core.harness.retail.access import ROOT_CAUSE_QUERIES

    for role, qs in ROOT_CAUSE_QUERIES.items():
        for qid in qs:
            assert query_allowed(role, qid), (role, qid)
