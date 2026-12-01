import json

from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, ToolMessage

from agent_server.graph.context import AgentContext, parse_snapshot
from agent_server.graph.events import TurnMapper, error_event, unverified_numbers
from agent_server.graph.history import to_display
from agent_server.graph.middleware import CANCELLED, patch_messages
from agent_server.backend_client import BackendAuthError
from agent_server.packs.aladdin_v2.pack import ALADDIN_V2_PACK


def parse(events):
    out = []
    for e in events:
        if e.startswith(":"):
            continue
        name = e.split("\n", 1)[0].removeprefix("event: ")
        data = json.loads(e.split("data: ", 1)[1])
        out.append((name, data))
    return out


def ctx(page_id="scrap"):
    page = parse_snapshot({"module_id": "aladdin-v2", "page_id": page_id, "plant": "delfzijl"}, module_id="aladdin-v2",
                          pages=ALADDIN_V2_PACK.pages)
    return AgentContext(email="a@etex.com", module_id="aladdin-v2", conversation_id="cv_1", page=page)


def test_mapper_emits_dock_contract_in_order():
    m = TurnMapper(ALADDIN_V2_PACK, ctx(), "a_1", "test-model")
    call = AIMessage("", tool_calls=[{"name": "get_savings_opportunities", "args": {}, "id": "t1"}],
                     usage_metadata={"input_tokens": 1, "output_tokens": 1, "total_tokens": 2})
    tool = ToolMessage('{"eur": 266000.0}', tool_call_id="t1", name="get_savings_opportunities",
                       artifact={"sources": [{"label": "Scrap · Delfzijl", "to": "/aladdin-v2/scrap?plant=delfzijl"}],
                                 "table": {"head": ["Category"], "rows": [["A"]]}})
    events = m.on_updates({"model": {"messages": [call]}})
    events += m.on_updates({"tools": {"messages": [tool]}})
    events += m.on_messages(AIMessageChunk(content="A loss is "), {"langgraph_node": "model"})
    events += m.on_messages(AIMessageChunk(content="€266.0k."), {"langgraph_node": "model"})
    events += m.on_messages(AIMessageChunk(content="ignored"), {"langgraph_node": "tools"})
    events += m.finish()
    got = parse(events)
    assert [n for n, _ in got] == ["step", "step-done", "thought-done", "token", "token", "table", "sources",
                                   "followups", "done"]
    assert got[0][1] == {"id": "t1", "label": "Splitting scrap losses into A, B and C for Delfzijl (NL)"}
    done = got[-1][1]
    assert done["id"] == "a_1" and done["meta"]["tokens"] == 2 and done["meta"]["unverified"] == []
    assert done["meta"]["tools"] == ["get_savings_opportunities"]


def test_text_after_a_tool_step_starts_a_new_paragraph():
    m = TurnMapper(ALADDIN_V2_PACK, ctx(), "a_1", "x")
    m.on_messages(AIMessageChunk(content="Let me check."), {"langgraph_node": "model"})
    m.on_updates({"model": {"messages": [AIMessage("", tool_calls=[{"name": "get_cockpit", "args": {}, "id": "t"}])]}})
    m.on_messages(AIMessageChunk(content="Done."), {"langgraph_node": "model"})
    assert "".join(m.parts) == "Let me check.\n\nDone."


def test_empty_answer_gets_a_fallback_line():
    got = parse(TurnMapper(ALADDIN_V2_PACK, ctx(), "a", "x").finish())
    assert got[0][0] == "token" and "could not finish" in got[0][1]["text"]


def test_unverified_numbers_respect_display_rounding_and_units():
    tools = ['{"eur":423134.56,"pct":0.0616,"m2":1210000,"z":9.4}']
    assert unverified_numbers("Occupation is €423.1k (z 9.4), waste 6.16% or 1.21M m².", tools) == []
    assert unverified_numbers("That is €999.9k.", tools) == ["€999.9k"]
    assert unverified_numbers("Top 3 causes in 2025, rank 1.", tools) == []


def test_error_events_are_safe_and_coded():
    name, data = parse([error_event(BackendAuthError("Your session has expired."))])[0]
    assert (name, data["code"]) == ("error", "reauth") and data["message"]
    name, data = parse([error_event(RuntimeError("SELECT secret FROM x"))])[0]
    assert data["code"] == "internal" and "SELECT" not in data["message"]


def test_patch_messages_answers_dangling_tool_calls_once():
    msgs = [HumanMessage("q"), AIMessage("", tool_calls=[{"name": "get_cockpit", "args": {}, "id": "t1"}]),
            HumanMessage("again")]
    patched = patch_messages(msgs)
    assert isinstance(patched[2], ToolMessage) and patched[2].content == CANCELLED
    assert patch_messages(patched) is patched


def test_history_folds_a_turn_into_one_assistant_message():
    msgs = [HumanMessage("What is A loss?", id="u1", additional_kwargs={"ui": {"ts": 1, "plant": "delfzijl"}}),
            AIMessage("", id="a1", tool_calls=[{"name": "get_savings_opportunities", "args": {}, "id": "t1"}]),
            ToolMessage("{}", tool_call_id="t1", artifact={"sources": [{"label": "S", "to": "/aladdin-v2/scrap"}],
                                                          "table": {"head": ["Category"], "rows": []}}),
            AIMessage("A loss is €266.0k.", id="a2")]
    rows = to_display(msgs, ALADDIN_V2_PACK)
    assert [r["role"] for r in rows] == ["user", "assistant"]
    a = rows[1]
    assert a["text"] == "A loss is €266.0k." and a["status"] == "done"
    assert a["steps"] == [{"id": "t1", "label": "Splitting scrap losses into A, B and C for Delfzijl (NL)",
                           "done": True}]
    assert a["sources"] == [{"label": "S", "to": "/aladdin-v2/scrap"}] and a["table"]["head"] == ["Category"]
    assert all("{}" not in r["text"] for r in rows)
