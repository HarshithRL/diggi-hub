"""Nested HITL resume must Command(resume=) — not re-invoke messages on a paused thread."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from langgraph.types import Command

from agent_server.core import graph as graph_mod


class _FakeInterrupt(Exception):
    def __init__(self, value: Any):
        self.value = value
        super().__init__(str(value))


def test_stream_agent_values_resumes_nested_interrupt(monkeypatch):
    """On diggi_hub node re-entry, nested pending interrupt → Command(resume), not messages."""
    decisions = {"decisions": [{"type": "approve"}]}
    resume_calls: list[Any] = []
    invoke_calls: list[Any] = []

    async def fake_astream(inp, config=None, context=None, stream_mode=None):
        invoke_calls.append(inp)
        if isinstance(inp, Command):
            resume_calls.append(inp.resume)
            yield {"messages": [{"role": "assistant", "content": "done after approve"}]}
            return
        yield (
            "updates",
            {
                "__interrupt__": (
                    SimpleNamespace(
                        value={
                            "action_requests": [{"name": "emit_artifact", "args": {}}],
                            "review_configs": [],
                        }
                    ),
                )
            },
        )
        yield (
            "values",
            {
                "messages": [{"role": "assistant", "content": "tool_use pending"}],
                "__interrupt__": (
                    SimpleNamespace(
                        value={
                            "action_requests": [{"name": "emit_artifact", "args": {}}],
                            "review_configs": [],
                        }
                    ),
                ),
            },
        )

    agent = MagicMock()
    agent.astream = fake_astream
    agent.aget_state = AsyncMock(return_value=SimpleNamespace(interrupts=(), tasks=()))
    agent.ainvoke = AsyncMock(side_effect=AssertionError("ainvoke should not run on hitl pause"))

    def boom_interrupt(value, **kwargs):
        raise _FakeInterrupt(value)

    monkeypatch.setattr(graph_mod, "interrupt", boom_interrupt)

    async def first_pass():
        await graph_mod._stream_agent_values(
            agent,
            {"messages": [{"role": "user", "content": "build dashboard"}]},
            {"configurable": {"thread_id": "cv_test"}, "recursion_limit": 25},
            context=None,
            hitl=True,
        )

    try:
        asyncio.run(first_pass())
        raise AssertionError("expected diggi_hub interrupt pause")
    except _FakeInterrupt:
        pass

    paused_value = {
        "action_requests": [{"name": "emit_artifact", "args": {}}],
        "review_configs": [],
    }
    agent.aget_state = AsyncMock(
        return_value=SimpleNamespace(
            interrupts=(SimpleNamespace(value=paused_value),),
            tasks=(),
        )
    )

    def resume_interrupt(value, **kwargs):
        return decisions

    monkeypatch.setattr(graph_mod, "interrupt", resume_interrupt)

    async def second_pass():
        return await graph_mod._stream_agent_values(
            agent,
            {"messages": [{"role": "user", "content": "build dashboard"}]},
            {"configurable": {"thread_id": "cv_test"}, "recursion_limit": 25},
            context=None,
            hitl=True,
        )

    out = asyncio.run(second_pass())

    assert resume_calls == [decisions]
    assert any(isinstance(c, Command) for c in invoke_calls)
    assert out["messages"][0]["content"] == "done after approve"
