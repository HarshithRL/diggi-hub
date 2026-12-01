"""Harness middleware: safe tool errors and repair of tool calls a cancelled turn left unanswered."""

from __future__ import annotations

import json
import logging

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage, ToolMessage

from agent_server.backend_client import BackendAuthError, BackendError

logger = logging.getLogger(__name__)

# These end the turn: the user must sign in again, the model cannot work around them.
FATAL = (BackendAuthError,)
CANCELLED = "Cancelled before it finished."


def _safe_message(exc: Exception) -> str:
    if isinstance(exc, (ValueError, BackendError)):
        return str(exc)
    logger.warning("Tool failed: %s", type(exc).__name__, exc_info=exc)
    return "The tool failed. Try a different question or try again later."


def _error_message(request, exc: Exception) -> ToolMessage:
    call = request.tool_call
    return ToolMessage(content=json.dumps({"available": False, "error": _safe_message(exc)}),
                       tool_call_id=call["id"], name=call["name"], status="error")


class SafeToolErrors(AgentMiddleware):
    """A failing tool becomes an error ToolMessage the model can read, with no SQL, stack or token in it."""

    def wrap_tool_call(self, request, handler):
        try:
            return handler(request)
        except FATAL:
            raise
        except Exception as exc:  # noqa: BLE001 - every tool failure must reach the model as text
            return _error_message(request, exc)

    async def awrap_tool_call(self, request, handler):
        try:
            return await handler(request)
        except FATAL:
            raise
        except Exception as exc:  # noqa: BLE001
            return _error_message(request, exc)


def patch_messages(messages: list) -> list:
    """Add a "cancelled" ToolMessage after any AI tool call that has no answer (a turn stopped mid-tool).

    Providers reject a history with unanswered tool calls, so this keeps a stopped turn from breaking
    the next one. Only the request is patched; the stored history is unchanged.
    """
    answered = {m.tool_call_id for m in messages if isinstance(m, ToolMessage)}
    out, changed = [], False
    for m in messages:
        out.append(m)
        if isinstance(m, AIMessage):
            for call in m.tool_calls:
                if call["id"] not in answered:
                    out.append(ToolMessage(content=CANCELLED, tool_call_id=call["id"], name=call["name"],
                                           status="error"))
                    changed = True
    return out if changed else messages


class PatchDanglingToolCalls(AgentMiddleware):
    def wrap_model_call(self, request, handler):
        patched = patch_messages(request.messages)
        return handler(request if patched is request.messages else request.override(messages=patched))

    async def awrap_model_call(self, request, handler):
        patched = patch_messages(request.messages)
        return await handler(request if patched is request.messages else request.override(messages=patched))
