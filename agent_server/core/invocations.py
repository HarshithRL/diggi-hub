"""ResponsesAgent ``@invoke`` handlers for diggi_hub (imported once; safe under uvicorn reload)."""

from __future__ import annotations

import uuid
from typing import Any

from mlflow.genai.agent_server import get_request_headers, invoke
from mlflow.types.responses import (
    ResponsesAgentRequest,
    ResponsesAgentResponse,
    create_text_output_item,
)
from platform_models import forwarded_user_token

from agent_server.core.config.loader import load_aladdin_config
from agent_server.core.graph import get_diggi_hub

_FORWARDED_HEADER = "x-forwarded-access-token"


def _content_to_text(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                if block.get("type") in ("text", "output_text", "input_text"):
                    parts.append(str(block.get("text") or ""))
                elif "text" in block:
                    parts.append(str(block["text"]))
            else:
                text = getattr(block, "text", None)
                if text is not None:
                    parts.append(str(text))
        return "".join(parts)
    return str(content)


def _request_to_messages(request: ResponsesAgentRequest) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = []
    for item in request.input or []:
        data = item.model_dump() if hasattr(item, "model_dump") else dict(item)
        role = data.get("role") or "user"
        content = _content_to_text(data.get("content"))
        if role in ("user", "assistant", "system") and content:
            messages.append({"role": role, "content": content})
    return messages


def _last_ai_text(result: dict[str, Any]) -> str:
    messages = result.get("messages") or []
    for msg in reversed(messages):
        typ = getattr(msg, "type", None)
        if typ is None and isinstance(msg, dict):
            typ = msg.get("type")
            if typ is None and msg.get("role") == "assistant":
                return _content_to_text(msg.get("content"))
        if typ == "ai":
            content = getattr(msg, "content", None)
            if content is None and isinstance(msg, dict):
                content = msg.get("content")
            return _content_to_text(content)
    if messages:
        last = messages[-1]
        content = getattr(last, "content", None)
        if content is None and isinstance(last, dict):
            content = last.get("content")
        return _content_to_text(content)
    return ""


@invoke()
async def diggi_hub_invoke(request: ResponsesAgentRequest) -> ResponsesAgentResponse:
    """ResponsesAgent invoke → diggi_hub orchestrator."""
    cfg = load_aladdin_config()
    recursion_limit = int((cfg.get("agent") or {}).get("recursion_limit") or 10)
    headers = get_request_headers() or {}
    token = headers.get(_FORWARDED_HEADER) or headers.get(_FORWARDED_HEADER.title())

    messages = _request_to_messages(request)
    if not messages:
        raise ValueError("request.input must include at least one user message")

    from agent_server.core.graph import TRIGGER_ALADDIN

    graph = get_diggi_hub()
    with forwarded_user_token(token):
        result = await graph.ainvoke(
            {
                "messages": messages,
                "trigger": TRIGGER_ALADDIN,
                "model_alias": None,
            },
            config={"recursion_limit": recursion_limit},
        )

    text = _last_ai_text(result)
    return ResponsesAgentResponse(
        output=[create_text_output_item(text=text, id=f"msg_{uuid.uuid4().hex}")],
    )
