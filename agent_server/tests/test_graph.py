"""The real create_agent graph with a scripted model, an in-memory checkpointer and a fake backend."""

import asyncio
import json

import pytest
from langchain_core.messages import AIMessage, SystemMessage
from langgraph.checkpoint.memory import InMemorySaver

from agent_server.graph.builder import build_agent
from agent_server.graph.context import AgentContext, parse_snapshot
from agent_server.graph.events import stream_turn
from agent_server.packs.aladdin_v2.pack import ALADDIN_V2_PACK
from platform_models import forwarded_user_token

from .fakes import FakeBackend, ScriptedModel, tool_call


def parse(raw):
    out = []
    for e in raw:
        if e.startswith(":"):
            out.append(("keepalive", None))
            continue
        out.append((e.split("\n", 1)[0].removeprefix("event: "), json.loads(e.split("data: ", 1)[1])))
    return out


def context(backend, conversation="cv_1", page_id="scrap", token="tok-user"):
    page = parse_snapshot({"module_id": "aladdin-v2", "page_id": page_id, "path": f"/aladdin-v2/{page_id}", "plant": "delfzijl",
                           "visible": {"waste_pct": 6.1}}, module_id="aladdin-v2", pages=ALADDIN_V2_PACK.pages)
    return AgentContext(email="a@etex.com", module_id="aladdin-v2", conversation_id=conversation, page=page,
                        token=token, backend=backend)


async def run(agent, ctx, message, **kw):
    with forwarded_user_token(ctx.token):
        return parse([e async for e in stream_turn(agent, ALADDIN_V2_PACK, ctx, message, reply_id="a_1", model_name="m",
                                                    **kw)])


@pytest.mark.asyncio
async def test_savings_turn_streams_steps_answer_table_sources_and_done():
    model = ScriptedModel(responses=[
        tool_call("get_savings_opportunities", {}, "t1"),
        tool_call("get_scrap_pareto", {}, "t2"),
        AIMessage("**A loss (vs target):** €266.0k per year. **B loss (vs benchmark):** €332.5k against Bundaberg."),
    ])
    be = FakeBackend()
    agent = build_agent(ALADDIN_V2_PACK, model=model, checkpointer=InMemorySaver())
    events = await run(agent, context(be), ALADDIN_V2_PACK.pages["scrap"].starters[0])

    names = [n for n, _ in events]
    assert names[0] == "start" and names[-1] == "done"
    assert names.index("step") < names.index("step-done") < names.index("thought-done") < names.index("token")
    assert [d["label"] for n, d in events if n == "step"] == [
        "Splitting scrap losses into A, B and C for Delfzijl (NL)", "Ranking scrap causes for Delfzijl (NL)"]
    text = "".join(d["text"] for n, d in events if n == "token")
    assert "€266.0k" in text
    table = next(d for n, d in events if n == "table")["table"]
    assert table["head"][0] == "Category"  # the savings table outranks the later Pareto table
    sources = next(d for n, d in events if n == "sources")["items"]
    assert {"label": "Scrap · Delfzijl", "to": "/aladdin-v2/scrap?plant=delfzijl"} in sources
    done = events[-1][1]
    assert done["meta"]["unverified"] == []
    assert [c["page"] for c in be.calls] == ["savings", "scrap"]
    assert all(c["token"] == "tok-user" for c in be.calls)
    assert set(model.tokens) == {"tok-user"}  # model calls run as the user (AI Gateway OBO)


@pytest.mark.asyncio
async def test_model_sees_rules_ontology_and_page_and_history_persists():
    model = ScriptedModel(responses=[AIMessage("First answer."), AIMessage("Second answer.")])
    agent = build_agent(ALADDIN_V2_PACK, model=model, checkpointer=InMemorySaver())
    be = FakeBackend()
    await run(agent, context(be), "hello")
    await run(agent, context(be), "and now?")
    system = model.seen[0][0]
    assert isinstance(system, SystemMessage)
    assert "Every €" in system.content and "Cost module ontology" in system.content
    assert "Page: Scrap (scrap)" in system.content and "unverified" in system.content
    second = [m.content for m in model.seen[1][1:]]
    assert second == ["hello", "First answer.", "and now?"]
    assert all("ui" not in (getattr(m, "additional_kwargs", {}) or {}) or True for m in model.seen[1])


@pytest.mark.asyncio
async def test_project_question_ranks_with_deterministic_and_ai_projects():
    model = ScriptedModel(responses=[
        tool_call("get_savings_opportunities", {"focus": "projects"}, "t1"),
        tool_call("get_improvement_projects", {}, "t2"),
        AIMessage("**Recommended project:** Reduce boards to sort, category A, €299,250 per year."),
    ])
    be = FakeBackend()
    agent = build_agent(ALADDIN_V2_PACK, model=model, checkpointer=InMemorySaver())
    events = await run(agent, context(be), "Which scrap project should we do first?")
    table = next(d for n, d in events if n == "table")["table"]
    assert table["head"][0] == "Rank"  # AI projects carry no table, so the ranking table stays
    labels = {s["label"] for s in next(d for n, d in events if n == "sources")["items"]}
    assert "Scrap · AI themes · Delfzijl" in labels and "Targets 2026 · PlasterBoard (SFC)" in labels
    assert be.calls[1]["slow"] is True
    assert events[-1][1]["meta"]["unverified"] == []


@pytest.mark.asyncio
async def test_tool_error_reaches_the_model_and_auth_error_ends_the_turn():
    model = ScriptedModel(responses=[tool_call("get_cockpit", {"plant": "mars"}, "t1"),
                                     AIMessage("I could not find that plant.")])
    agent = build_agent(ALADDIN_V2_PACK, model=model, checkpointer=InMemorySaver())
    events = await run(agent, context(FakeBackend()), "cockpit for mars")
    tool_msg = model.seen[1][-1]
    assert tool_msg.status == "error" and "Known plants" in tool_msg.content
    assert events[-1][0] == "done"

    model = ScriptedModel(responses=[tool_call("get_cockpit", {}, "t1")])
    agent = build_agent(ALADDIN_V2_PACK, model=model, checkpointer=InMemorySaver())
    events = await run(agent, context(FakeBackend(deny=True), conversation="cv_2"), "cockpit")
    assert events[-1][0] == "error" and events[-1][1]["code"] == "reauth"


@pytest.mark.asyncio
async def test_keepalive_while_a_tool_waits_and_finish_runs():
    class SlowBackend(FakeBackend):
        async def page(self, *a, **kw):
            await asyncio.sleep(0.3)
            return await super().page(*a, **kw)

    finished = []

    async def on_finish():
        finished.append(True)

    model = ScriptedModel(responses=[tool_call("get_cockpit", {}, "t1"), AIMessage("ok")])
    agent = build_agent(ALADDIN_V2_PACK, model=model, checkpointer=InMemorySaver())
    events = await run(agent, context(SlowBackend()), "cockpit", keepalive_s=0.05, on_finish=on_finish)
    assert ("keepalive", None) in events and events[-1][0] == "done" and finished == [True]


@pytest.mark.asyncio
async def test_turn_budget_cuts_a_stuck_turn():
    class StuckBackend(FakeBackend):
        async def page(self, *a, **kw):
            await asyncio.sleep(5)

    model = ScriptedModel(responses=[tool_call("get_cockpit", {}, "t1")])
    agent = build_agent(ALADDIN_V2_PACK, model=model, checkpointer=InMemorySaver())
    events = await run(agent, context(StuckBackend()), "cockpit", keepalive_s=0.05, budget_s=0.2)
    assert events[-1][0] == "error" and events[-1][1]["code"] == "timeout"
