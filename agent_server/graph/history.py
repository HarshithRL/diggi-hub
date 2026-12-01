"""Checkpointed messages -> the chat dock's message shape, so a reloaded chat looks like the live one.

A user message is one row. Everything the agent did until the next user message (model text, tool
steps, sources, table) folds into one assistant row. Tool results are never shown raw.
"""

from __future__ import annotations

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from agent_server.graph.events import message_text


def to_display(messages: list, pack) -> list[dict]:
    out: list[dict] = []
    current: dict | None = None
    plant = None

    def flush():
        nonlocal current
        if current is not None:
            current["text"] = "\n\n".join(t for t in current.pop("_parts") if t.strip())
            out.append(current)
            current = None

    for i, m in enumerate(messages):
        if isinstance(m, HumanMessage):
            flush()
            ui = (m.additional_kwargs or {}).get("ui") or {}
            plant = ui.get("plant") or plant
            out.append({"id": m.id or f"u-{i}", "role": "user", "text": message_text(m), "createdAt": ui.get("ts")})
        elif isinstance(m, AIMessage):
            if current is None:
                current = {"id": m.id or f"a-{i}", "role": "assistant", "_parts": [], "status": "done", "steps": [],
                           "sources": [], "table": None, "_priority": 0, "followUps": [], "error": None, "thoughtSeconds": None,
                           "createdAt": out[-1].get("createdAt") if out else None}
            current["_parts"].append(message_text(m))
            for call in m.tool_calls:
                current["steps"].append({"id": call["id"], "label": pack.step_label(call["name"], call.get("args") or {},
                                                                                     plant), "done": True})
        elif isinstance(m, ToolMessage) and current is not None:
            art = m.artifact if isinstance(getattr(m, "artifact", None), dict) else {}
            for s in art.get("sources") or []:
                if s not in current["sources"]:
                    current["sources"].append(s)
            if art.get("table") and int(art.get("table_priority", 1)) >= current["_priority"]:
                current["table"], current["_priority"] = art["table"], int(art.get("table_priority", 1))
    flush()
    return out
