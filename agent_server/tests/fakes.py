"""Test doubles: a scripted chat model, a fake backend page API, an in-memory conversation store."""

from __future__ import annotations

import copy
import json
from datetime import datetime, timezone
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from pydantic import Field

from agent_server.backend_client import BackendAuthError


def tool_call(name: str, args: dict | None = None, call_id: str = "t1") -> AIMessage:
    return AIMessage("", tool_calls=[{"name": name, "args": args or {}, "id": call_id, "type": "tool_call"}])


class ScriptedModel(BaseChatModel):
    """Answers with the next scripted AIMessage; records what it was sent and the user token it saw."""

    responses: list = Field(default_factory=list)
    seen: list = Field(default_factory=list)
    tokens: list = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _next(self, messages) -> AIMessage:
        from platform_models import current_user_token

        self.seen.append(list(messages))
        self.tokens.append(current_user_token())
        return self.responses.pop(0) if self.responses else AIMessage("Done.")

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        return ChatResult(generations=[ChatGeneration(message=self._next(messages))])

    async def _agenerate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        return self._generate(messages, stop, None, **kwargs)

    def _chunks(self, msg: AIMessage):
        words = msg.content.split(" ") if isinstance(msg.content, str) and msg.content else []
        for i, w in enumerate(words):
            yield ChatGenerationChunk(message=AIMessageChunk(content=w if i == len(words) - 1 else w + " "))
        yield ChatGenerationChunk(message=AIMessageChunk(
            content="",
            tool_call_chunks=[{"name": c["name"], "args": json.dumps(c["args"]), "id": c["id"], "index": i,
                               "type": "tool_call_chunk"} for i, c in enumerate(msg.tool_calls)],
            usage_metadata={"input_tokens": 10, "output_tokens": 5, "total_tokens": 15}))

    def _stream(self, messages, stop=None, run_manager=None, **kwargs):
        msg = self._next(messages)
        for chunk in self._chunks(msg):
            if run_manager and chunk.message.content:
                run_manager.on_llm_new_token(chunk.message.content, chunk=chunk)
            yield chunk

    async def _astream(self, messages, stop=None, run_manager=None, **kwargs):
        msg = self._next(messages)
        for chunk in self._chunks(msg):
            if run_manager and chunk.message.content:
                await run_manager.on_llm_new_token(chunk.message.content, chunk=chunk)
            yield chunk


class FakeBackend:
    """Stands in for agent_server.backend_client.BackendClient."""

    def __init__(self, pages: dict[str, Any] | None = None, *, deny: bool = False):
        self.pages = pages if pages is not None else default_pages()
        self.calls: list[dict] = []
        self.deny = deny

    async def page(self, module_id, page_id, *, token, params=None, slow=False):
        self.calls.append({"module": module_id, "page": page_id, "token": token, "params": dict(params or {}),
                           "slow": slow})
        if self.deny:
            raise BackendAuthError("Your session has expired.")
        value = self.pages.get(page_id)
        if callable(value):
            return value(params or {})
        if value is None:
            return {"available": False, "error": "Not available."}
        return copy.deepcopy(value)

    async def aclose(self):
        pass


class MemoryConversations:
    def __init__(self):
        self.rows: dict[str, dict] = {}

    async def create(self, conversation_id, email, module_id, title):
        now = datetime.now(timezone.utc).isoformat()
        self.rows[conversation_id] = {"id": conversation_id, "owner_email": email, "module_id": module_id,
                                      "title": title, "turns": 0, "created_at": now, "updated_at": now}
        return dict(self.rows[conversation_id])

    async def get(self, conversation_id, email):
        r = self.rows.get(conversation_id)
        return dict(r) if r and r["owner_email"] == email else None

    async def list_for(self, email, module_id, limit=50):
        rows = [r for r in self.rows.values() if r["owner_email"] == email and r["module_id"] == module_id]
        return sorted((dict(r) for r in rows), key=lambda r: r["updated_at"], reverse=True)[:limit]

    async def touch(self, conversation_id, email):
        r = self.rows.get(conversation_id)
        if r and r["owner_email"] == email:
            r["turns"] += 1
            r["updated_at"] = datetime.now(timezone.utc).isoformat()

    async def delete(self, conversation_id, email):
        r = self.rows.get(conversation_id)
        if r and r["owner_email"] == email:
            del self.rows[conversation_id]
            return True
        return False


# --- synthetic payloads (shapes of backend/modules/aladdin_v2/*_payload) ----------------------------------

PLANT = {"id": "delfzijl", "name": "Delfzijl (NL)"}
PLANTS = [{"id": "delfzijl", "name": "Delfzijl (NL)", "live": True}, {"id": "kob", "name": "KOB (BE)", "live": False}]


def cockpit_payload():
    periods = [{"id": f"2025{m:03d}", "label": ["Jan", "Feb", "Mar", "Apr", "May", "Jun"][m - 1], "year_end": False}
               for m in range(1, 7)]
    values = {p["id"]: v for p, v in zip(periods, [10_000, 12_000, 9_000, 11_000, 10_500, 423_100])}
    return {
        "plant": PLANT, "plants": PLANTS, "title": "Loss cockpit · Delfzijl", "period": "YTD 2025 · EUR",
        "source": {"kind": "databricks", "label": "live from synapse-prd.pbi", "live_error": None},
        "total_cogs": 61_250_000.0, "live": True, "periods": periods,
        "series": [{"id": "occupation", "name": "Occupation variance", "tone": "occupation", "source": "databricks",
                    "values": values, "ytd": sum(values.values())}],
        "total": values,
        "raw": {"source": "databricks", "values": {p["id"]: -1000.0 for p in periods},
                "groups": [{"name": "Paper", "values": {}, "ytd": -6000.0}]},
        "kpis": [{"label": "Year to date", "value": 475_600.0, "delta": "6 periods", "tone": "mute",
                  "sub": "Order + P&L variances", "source": "databricks"}],
        "alerts": [{"series": "occupation", "name": "Occupation variance", "label": "Jun", "value": 423_100.0,
                    "mean": 10_500.0, "limit": 155_000.0, "z": 9.4, "sev": "Abnormal · above 3σ",
                    "title": "Occupation variance in Jun"}],
        "scanned": 6, "flagged": 1,
        "top": [{"rank": 1, "name": "Occupation variance", "type": "P&L variance", "eur": 475_600.0,
                 "trend_eur": 130_000.0}],
        "ties": [{"series": "occupation", "cost_blocks": "Occupation var.", "cockpit_eur": 475_600.0,
                  "blocks_eur": 475_600.0, "diff_eur": 0.0}],
        "checks": [], "conversion_cost": 30_000_000.0, "gaps": [{"name": "Downtime", "status": "no source yet",
                                                                 "detail": "No downtime series wired yet."}],
    }


def blocks_payload():
    return {
        "plant": PLANT, "plants": PLANTS, "title": "Plant cost blocks · Delfzijl", "period": "YTD 2025 · EUR",
        "source": {"kind": "mixed", "label": "live + workbook"}, "currency": "EUR", "total_cogs": 61_250_000.0,
        "blocks": [{"id": "b1", "step": "BLOCK 1", "name": "Raw materials and packaging", "eur": 31_250_000.0,
                    "pct": 51.0, "source": "databricks",
                    "items": [{"name": "Paper", "code": "material group", "eur": 12_000_000.0, "pct": 19.6,
                               "source": "databricks", "target_eur": 11_500_000.0, "variance_eur": 500_000.0}]},
                   {"id": "b3", "step": "BLOCK 3", "name": "Production", "eur": 9_000_000.0, "pct": 14.7,
                    "source": "workbook", "items": []}],
        "outside": [{"name": "Transport to customers", "eur": 5_000_000.0, "pct": 8.2, "source": "databricks"}],
        "production": {"gross_m2": 10_000_000, "good_m2": 9_400_000, "sorting_loss_pct": 6.0},
        "reconciliation": {"items_mapped": 20, "items_matched": 18, "findings": []},
        "insights": [{"lead": "Raw materials are 51% of COGS", "rest": "."}],
    }


def scrap_payload():
    level1 = [{"code": "TBS", "name": "To be sorted", "family": "TBS", "m2": 300_000.0, "eur": 399_000.0, "pct": 50.0,
               "cum_pct": 50.0, "n": 120, "n_comment": 40,
               "children": [{"code": "01", "key": "TBS/01", "name": "Boards to sort", "m2": 300_000.0,
                             "eur": 399_000.0, "pct": 100.0, "cum_pct": 100.0, "n": 120, "n_comment": 40}]},
              {"code": "DRY", "name": "Dry end", "family": "Dry", "m2": 300_000.0, "eur": 399_000.0, "pct": 50.0,
               "cum_pct": 100.0, "n": 80, "n_comment": 10, "children": []}]
    return {"plant": PLANT, "plants": PLANTS, "title": "Scrap · Delfzijl", "period": "calendar 2025",
            "source": {"kind": "databricks", "label": "live from synapse-prd.pbi", "live_error": None}, "live": True,
            "kpis": [{"id": "waste_m2", "label": "SFC waste", "value": 600_000.0, "unit": "m²", "source": "databricks"},
                     {"id": "waste_pct", "label": "Waste % of gross m²", "value": 6.0, "unit": "%",
                      "source": "derived"}],
            "level1": level1, "events": 200, "commented": 50, "top_l2": {"key": "TBS/01", "name": "Boards to sort",
                                                                          "m2": 300_000.0},
            "rate": {"eur_per_m2": 1.33, "source": "derived", "origin": "PCO"}, "recon": [], "gaps": []}


def savings_payload():
    cats = [{"category": "A", "compares": "SFC waste % vs plant target", "actual_pct": 6.0, "reference_pct": 4.0,
             "reference": "Delfzijl 2026 target (BP after 96.0%)", "gap_pts": 2.0, "m2": 200_000, "eur": 266_000.0,
             "source": "derived"},
            {"category": "B", "compares": "min(actual, target) vs best-in-class target", "actual_pct": 4.0,
             "reference_pct": 1.5, "reference": "Bundaberg 2026 target (BP after 98.5%)", "gap_pts": 2.5,
             "m2": 250_000, "eur": 332_500.0, "source": "derived"},
            {"category": "C", "compares": "no reference", "actual_pct": None, "reference_pct": None, "reference": None,
             "gap_pts": None, "m2": None, "eur": None, "source": "gap"}]
    projects = [{"rank": 1, "title": "Reduce boards to sort (To be sorted)", "cause_key": "TBS/01", "category": "A",
                 "share_pct": 50.0, "saving_m2": 225_000, "saving_eur": 299_250.0, "a_eur": 133_000.0,
                 "b_eur": 166_250.0, "evidence": {"waste_m2": 300_000, "events": 120, "commented": 40},
                 "source": "derived"}]
    return {"plant": PLANT, "available": True, "area": "scrap", "period": "calendar 2025",
            "definitions": {"A": "vs target", "B": "vs benchmark", "C": "innovation"},
            "actual": {"scrap_pct": 6.0, "source": "derived"}, "target": {"scrap_pct": 4.0, "source": "targets"},
            "benchmark": {"plant": "Bundaberg", "scrap_pct": 1.5, "source": "targets"},
            "eur_per_m2": {"value": 1.33, "source": "targets"}, "categories": cats, "total_eur": 598_500.0,
            "projects": projects, "references": [], "assumptions": ["Benchmark = best target."], "gaps": [],
            "table": {"head": ["Category", "What it compares", "Actual", "Reference", "Gap (pts)", "Gap m²",
                               "€ / year"], "rows": [["A", "x", "6.00%", "Delfzijl", "2.00", "200,000 m²", "€266,000"]]},
            "projects_table": {"head": ["Rank", "Project", "Category", "Saving m²", "€ / year", "Evidence"],
                               "rows": [["1", "Reduce boards to sort", "A", "225,000 m²", "€299,250", "120 events"]]}}


def scrap_ai_payload():
    return {"plant": PLANT, "available": True, "rate_eur_per_m2": 1.33, "note": "AI suggestion",
            "themes": [{"title": "Edge damage at the dry end", "summary": "Operators report crushed edges.",
                        "events": 30, "m2": 90_000, "eur": 119_700.0, "keys": ["TBS/01"]}],
            "projects": [{"title": "Fix edge guides", "rationale": "Most comments", "first_action": "Audit guides",
                          "causes": [{"key": "TBS/01"}], "target_reduction_pct": 20, "saving_m2": 60_000,
                          "saving_eur": 79_800.0}]}


def comments_payload(params):
    return {"plant": PLANT, "available": True, "level1": params.get("level1"), "level2": params.get("level2"),
            "matched": 1, "source": "databricks",
            "comments": [{"l1": "TBS", "l2": "01", "text": "edge crushed at stacker", "n": 4, "m2": 120.0}]}


def default_pages():
    return {"cockpit": cockpit_payload(), "blocks": blocks_payload(), "scrap": scrap_payload(),
            "savings": savings_payload(), "scrap_ai": scrap_ai_payload(), "scrap_comments": comments_payload,
            "matrix": {"plant": PLANT, "columns": [{"id": "labour", "name": "Labour"}], "totals": {"labour": 1.0},
                       "blocks": [{"id": "b3", "name": "Production", "total": 9_000_000.0, "pct_plant": 30.0,
                                   "source": "databricks", "rows": []}], "tie": {"diff_eur": 0}, "kpis": [],
                       "gaps": []}}
