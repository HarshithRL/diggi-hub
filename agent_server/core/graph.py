"""diggi_hub orchestrator: route by trigger → Aladdin | Retail | RetailPage → END.

Aladdin and Retail are LangChain ``create_agent`` graphs. diggi_hub nodes
``astream`` them (values mode) so parent ``astream_events`` can emit tokens
early — they are not compiled as subgraphs.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal, NotRequired, TypedDict

from langchain_core.messages import AIMessage, AnyMessage
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command, interrupt

from agent_server.core.agents.aladdin_agent import (
    AladdinContext,
    build_aladdin_agent,
    get_aladdin_agent,
)
from agent_server.core.agents.retail_agent import (
    RetailContext,
    build_retail_main_agent,
    build_retail_page_agent,
    get_retail_main_agent,
    get_retail_page_agent,
)
from agent_server.core.config.loader import load_aladdin_config
from agent_server.core.harness.retail.middleware import slice_messages
from agent_server.core.harness.retail.tools import set_turn_context

_diggi_hub: CompiledStateGraph | None = None
_checkpointer: MemorySaver | None = None

TRIGGER_ALADDIN = "aladdin_agent"
TRIGGER_RETAIL = "retail_agent"
TRIGGER_RETAIL_PAGE = "retail_page"


class DiggiHubState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    trigger: str
    model_alias: NotRequired[str | None]
    page: NotRequired[dict[str, Any] | None]
    role: NotRequired[str | None]
    mode: NotRequired[str | None]


def _route_trigger(
    state: DiggiHubState,
) -> Literal["Aladdin", "Retail", "RetailPage", "unsupported"]:
    trigger = (state.get("trigger") or "").strip()
    if trigger == TRIGGER_ALADDIN:
        return "Aladdin"
    if trigger == TRIGGER_RETAIL_PAGE:
        return "RetailPage"
    if trigger == TRIGGER_RETAIL:
        return "Retail"
    return "unsupported"


def _agent_thread_config(config: RunnableConfig) -> dict[str, Any]:
    """Clean config for nested create_agent so HITL checkpoints stay on that graph."""
    thread_id = ""
    recursion_limit = 25
    if isinstance(config, dict):
        thread_id = str((config.get("configurable") or {}).get("thread_id") or "")
        recursion_limit = int(config.get("recursion_limit") or recursion_limit)
    return {
        "configurable": {"thread_id": thread_id or "anon"},
        "recursion_limit": recursion_limit,
    }


def _interrupt_value(raw: Any) -> Any:
    """Normalize LangGraph / HITL interrupt payloads to a plain value."""
    if raw is None:
        return None
    first = raw[0] if isinstance(raw, (list, tuple)) and raw else raw
    return getattr(first, "value", first)


def _nested_interrupts(state: Any) -> tuple[Any, ...]:
    """Collect interrupt payloads from a nested agent ``aget_state`` result."""
    if state is None:
        return ()
    interrupts = getattr(state, "interrupts", None) or ()
    if interrupts:
        return tuple(interrupts)
    collected: list[Any] = []
    for task in getattr(state, "tasks", None) or ():
        collected.extend(getattr(task, "interrupts", None) or ())
    return tuple(collected)


def _as_resume_payload(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict) and "decisions" in raw:
        return raw
    if isinstance(raw, list):
        return {"decisions": raw}
    return {"decisions": raw}


async def _astream_until_interrupt(
    agent: CompiledStateGraph,
    invoke_input: dict[str, Any] | Command,
    nested_config: dict[str, Any],
    *,
    context: Any,
    hitl: bool,
) -> tuple[dict[str, Any] | None, Any]:
    """Stream nested agent values; return (last_values, pending_interrupt_or_none)."""
    last: dict[str, Any] | None = None
    pending_interrupt: Any = None
    stream_mode: str | list[str] = ["values", "updates"] if hitl else "values"

    async for chunk in agent.astream(
        invoke_input,
        config=nested_config,
        context=context,
        stream_mode=stream_mode,
    ):
        if hitl and isinstance(chunk, tuple) and len(chunk) == 2:
            mode, data = chunk
            if mode == "updates" and isinstance(data, dict) and "__interrupt__" in data:
                pending_interrupt = data["__interrupt__"]
            elif mode == "values" and isinstance(data, dict):
                last = data
                if "__interrupt__" in data:
                    pending_interrupt = data["__interrupt__"]
            continue
        if isinstance(chunk, dict):
            last = chunk
            if hitl and "__interrupt__" in chunk:
                pending_interrupt = chunk["__interrupt__"]
    return last, pending_interrupt


async def _stream_agent_values(
    agent: CompiledStateGraph,
    invoke_input: dict[str, Any] | Command,
    config: RunnableConfig,
    *,
    context: Any,
    hitl: bool = False,
) -> dict[str, Any]:
    """Run create_agent with ``astream`` so parent ``astream_events`` sees model chunks early.

    When ``hitl`` is true, surface nested HumanInTheLoop interrupts via diggi_hub
    ``interrupt()`` so the API can pause the SSE stream and later resume with Command.

    LangGraph re-runs the parent node from the top after ``interrupt()`` resumes, so we
    must detect a still-paused nested agent and ``Command(resume=...)`` it — never send a
    fresh messages invoke onto a thread sitting on a tool_use without tool_result.
    """
    nested_config = _agent_thread_config(config) if hitl else config
    last: dict[str, Any] | None = None

    if hitl:
        try:
            child_state = await agent.aget_state(nested_config)
        except Exception:  # noqa: BLE001
            child_state = None
        child_intr = _nested_interrupts(child_state)
        if child_intr:
            # Nested agent is still paused (parent node re-entered after diggi_hub resume).
            value = _interrupt_value(child_intr[0])
            resume_payload = _as_resume_payload(interrupt(value))
            last, pending = await _astream_until_interrupt(
                agent,
                Command(resume=resume_payload),
                nested_config,
                context=context,
                hitl=True,
            )
            # Nested HITL can fire again in the same turn (another gated tool).
            while pending is not None:
                value = _interrupt_value(pending)
                resume_payload = _as_resume_payload(interrupt(value))
                last, pending = await _astream_until_interrupt(
                    agent,
                    Command(resume=resume_payload),
                    nested_config,
                    context=context,
                    hitl=True,
                )
            if last is None:
                last = {"messages": []}
            return {"messages": list(last.get("messages") or [])}

    last, pending_interrupt = await _astream_until_interrupt(
        agent,
        invoke_input,
        nested_config,
        context=context,
        hitl=hitl,
    )

    if hitl and pending_interrupt is not None:
        value = _interrupt_value(pending_interrupt)
        # Pause diggi_hub; on resume the node restarts and takes the child_intr branch.
        interrupt(value)
        # Unreachable after pause; keep a safe return for type-checkers.
        return {"messages": list((last or {}).get("messages") or [])}

    if last is None:
        last = await agent.ainvoke(invoke_input, config=nested_config, context=context)
    return {"messages": list(last.get("messages") or [])}


def _page_role(state: DiggiHubState) -> str:
    page = state.get("page") or {}
    role = state.get("role") or page.get("role") or "exec"
    return str(role)


async def _aladdin_node(state: DiggiHubState, config: RunnableConfig) -> dict[str, Any]:
    agent = get_aladdin_agent()
    invoke_input = {"messages": list(state.get("messages") or [])}
    alias = state.get("model_alias")
    return await _stream_agent_values(
        agent,
        invoke_input,
        config,
        context=AladdinContext(model_alias=alias),
    )


async def _retail_main_node(state: DiggiHubState, config: RunnableConfig) -> dict[str, Any]:
    agent = get_retail_main_agent()
    role = _page_role(state)
    brief = state.get("page") if isinstance(state.get("page"), dict) else {}
    thread_id = ""
    if isinstance(config, dict):
        thread_id = str((config.get("configurable") or {}).get("thread_id") or "")
    set_turn_context(role=role, conversation_id=thread_id, page_brief=brief)
    messages = slice_messages(list(state.get("messages") or []), mode="main")
    invoke_input = {"messages": messages}
    alias = state.get("model_alias")
    return await _stream_agent_values(
        agent,
        invoke_input,
        config,
        context=RetailContext(
            model_alias=alias,
            mode="main",
            role=role,
            page_brief=dict(brief or {}),
        ),
        hitl=True,
    )


async def _retail_page_node(state: DiggiHubState, config: RunnableConfig) -> dict[str, Any]:
    agent = get_retail_page_agent()
    role = _page_role(state)
    brief = state.get("page") if isinstance(state.get("page"), dict) else {}
    thread_id = ""
    if isinstance(config, dict):
        thread_id = str((config.get("configurable") or {}).get("thread_id") or "")
    set_turn_context(role=role, conversation_id=thread_id, page_brief=brief)
    messages = slice_messages(list(state.get("messages") or []), mode="page")
    invoke_input = {"messages": messages}
    # Page dock uses haiku; ignore client model_alias.
    return await _stream_agent_values(
        agent,
        invoke_input,
        config,
        context=RetailContext(
            model_alias="haiku",
            mode="page",
            role=role,
            page_brief=dict(brief or {}),
        ),
        hitl=True,
    )


def _unsupported(state: DiggiHubState) -> dict[str, Any]:
    trigger = state.get("trigger")
    return {
        "messages": [
            AIMessage(
                content=(
                    f"Unsupported trigger {trigger!r}. "
                    f"Expected {TRIGGER_ALADDIN!r}, {TRIGGER_RETAIL!r}, "
                    f"or {TRIGGER_RETAIL_PAGE!r}."
                )
            )
        ]
    }


def build_diggi_hub(
    cfg: dict[str, Any] | None = None,
    *,
    aladdin: CompiledStateGraph | None = None,
    checkpointer: MemorySaver | None = None,
) -> CompiledStateGraph:
    """Compile diggi_hub with conditional routing to Aladdin or Retail."""
    cfg = cfg or load_aladdin_config()
    orch_name = (cfg.get("orchestrator") or {}).get("name", "diggi_hub")
    if aladdin is None:
        build_aladdin_agent(cfg)
    build_retail_main_agent()
    build_retail_page_agent()

    builder = StateGraph(DiggiHubState)
    builder.add_node("Aladdin", _aladdin_node)
    builder.add_node("Retail", _retail_main_node)
    builder.add_node("RetailPage", _retail_page_node)
    builder.add_node("unsupported", _unsupported)
    builder.add_conditional_edges(
        START,
        _route_trigger,
        {
            "Aladdin": "Aladdin",
            "Retail": "Retail",
            "RetailPage": "RetailPage",
            "unsupported": "unsupported",
        },
    )
    builder.add_edge("Aladdin", END)
    builder.add_edge("Retail", END)
    builder.add_edge("RetailPage", END)
    builder.add_edge("unsupported", END)
    return builder.compile(checkpointer=checkpointer, name=orch_name)


def get_checkpointer() -> MemorySaver:
    global _checkpointer
    if _checkpointer is None:
        _checkpointer = MemorySaver()
    return _checkpointer


def get_diggi_hub() -> CompiledStateGraph:
    """Cached diggi_hub graph (built once per process)."""
    global _diggi_hub
    if _diggi_hub is None:
        get_aladdin_agent()
        get_retail_main_agent()
        get_retail_page_agent()
        _diggi_hub = build_diggi_hub(checkpointer=get_checkpointer())
    return _diggi_hub
