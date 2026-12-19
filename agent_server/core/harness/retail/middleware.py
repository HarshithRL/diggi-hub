"""Middleware: inject page brief into system prompt; slice history for the model."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain_core.messages import SystemMessage

PAGE_HISTORY = 6
MAIN_HISTORY = 10


class RetailBriefMiddleware(AgentMiddleware):
    """Append the filtered page brief to the system message (not checkpointed)."""

    def wrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], ModelResponse],
    ) -> ModelResponse:
        return handler(self._apply(request))

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        return await handler(self._apply(request))

    def _apply(self, request: ModelRequest) -> ModelRequest:
        ctx = getattr(request, "runtime", None)
        context = getattr(ctx, "context", None) if ctx is not None else None
        brief = getattr(context, "page_brief", None) if context is not None else None
        mode = getattr(context, "mode", None) if context is not None else None
        role = getattr(context, "role", None) if context is not None else None

        extras: list[str] = []
        if role:
            extras.append(f"Active role: {role}.")
        if mode == "page":
            extras.append(
                "Mode: page support. The page brief is a short snapshot. "
                "For any account, score, or dashboard number, call run_query or root_cause. "
                "Do not invent SQL, weights, or accounts. "
                "For a canvas dashboard, load_skill dashboard-design then emit_artifact kind dashboard."
            )
        if brief:
            extras.append(
                "Page brief (filtered):\n"
                + json.dumps(brief, ensure_ascii=False, separators=(",", ":"))
            )

        if not extras:
            return request

        base = request.system_message
        blocks: list[Any] = []
        if base is not None:
            content_blocks = getattr(base, "content_blocks", None)
            if content_blocks:
                blocks.extend(list(content_blocks))
            elif isinstance(base.content, str) and base.content:
                blocks.append({"type": "text", "text": base.content})
            elif isinstance(base.content, list):
                blocks.extend(base.content)
        blocks.append({"type": "text", "text": "\n".join(extras)})
        return request.override(system_message=SystemMessage(content=blocks))


def slice_messages(messages: list[Any], *, mode: str) -> list[Any]:
    """Keep the checkpoint full; only send a tail to create_agent."""
    limit = PAGE_HISTORY if mode == "page" else MAIN_HISTORY
    if len(messages) <= limit:
        return list(messages)
    return list(messages[-limit:])
