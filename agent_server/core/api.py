"""FastAPI routes for module chat SSE, models catalog, and thin conversations."""

from __future__ import annotations

import json
import logging
import time
import uuid
from collections.abc import Callable
from typing import Any, AsyncIterator

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from langchain_core.messages import AIMessageChunk, HumanMessage
from langgraph.types import Command
from pydantic import BaseModel, Field

from agent_server.core.agents.aladdin_agent import (
    allowed_aliases as aladdin_allowed_aliases,
)
from agent_server.core.agents.aladdin_agent import get_model_factory
from agent_server.core.agents.retail_agent import (
    allowed_aliases as retail_allowed_aliases,
)
from agent_server.core.config.loader import load_aladdin_config, load_retail_config
from agent_server.core.graph import (
    TRIGGER_ALADDIN,
    TRIGGER_RETAIL,
    TRIGGER_RETAIL_PAGE,
    get_diggi_hub,
)
from agent_server.core.harness.retail.brief import brief_chars, trim_brief
from agent_server.core.harness.retail.tools import get_turn_context, pop_emitted_artifacts

logger = logging.getLogger(__name__)

MODULE_ALADDIN = "aladdin-v2"
MODULE_RETAIL = "retail-ai"
SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
KEEPALIVE = ": keepalive\n\n"

# Thin in-memory conversation index (process lifetime).
_CONVERSATIONS: dict[str, dict[str, Any]] = {}
_CONVERSATION_ROUTE_MOUNTED = False
# Pending HITL turns keyed by conversation_id (process lifetime / MemorySaver).
_PENDING_HITL: dict[str, dict[str, Any]] = {}


class ChatBody(BaseModel):
    message: str = Field(max_length=4000)
    conversation_id: str | None = None
    model_alias: str | None = Field(default=None, max_length=40)
    trigger: str | None = Field(default=None, max_length=64)
    page: dict[str, Any] | None = None


class ResumeBody(BaseModel):
    conversation_id: str = Field(min_length=3, max_length=80)
    decisions: list[dict[str, Any]] = Field(default_factory=list)
    reply_id: str | None = Field(default=None, max_length=64)


def sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


def _friendly_stream_error(exc: BaseException) -> str:
    """Map opaque model/gateway failures to an actionable SSE error message."""
    raw = str(exc) or "The assistant failed on this turn."
    lowered = raw.lower()
    gateway_markers = (
        "no generations found in stream",
        "no generation chunks were returned",
        "303",
        "/login",
        "see other",
    )
    if any(m in lowered for m in gateway_markers):
        try:
            from agent_server.core.agents.aladdin_agent import get_model_factory

            base = get_model_factory().base_url
        except Exception:
            base = "the configured Databricks AI Gateway"
        return (
            "Databricks AI Gateway did not return model tokens "
            f"(request redirected to login or returned an empty stream). "
            f"Check OAuth access and EXECUTE on system.ai models for {base}. "
            f"Detail: {raw}"
        )
    return raw


def _new_conversation_id() -> str:
    return f"cv_{uuid.uuid4().hex}"


def _chunk_text(chunk: Any) -> str:
    text = getattr(chunk, "text", None)
    if isinstance(text, str) and text:
        return text
    content = getattr(chunk, "content", None)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") in ("text", "output_text"):
                parts.append(str(block.get("text") or ""))
            else:
                t = getattr(block, "text", None)
                if t:
                    parts.append(str(t))
        return "".join(parts)
    return ""


def models_catalog(
    *,
    cfg: dict[str, Any],
    allowed: list[str],
) -> dict[str, Any]:
    """Shape expected by frontend ``normalizeModelsPayload``."""
    factory = get_model_factory()
    allow = set(allowed)
    default_alias = (cfg.get("agent") or {}).get("model_alias", "default")
    if default_alias not in allow and allow:
        default_alias = next(iter(sorted(allow)))

    described = {row["id"]: row for row in factory.describe()}
    aliases_out: list[dict[str, Any]] = []
    models_out: list[dict[str, Any]] = []
    seen_models: set[str] = set()

    for alias, target in factory.registry.aliases.items():
        if alias not in allow:
            continue
        row = described.get(target) or {}
        aliases_out.append(
            {
                "id": alias,
                "target": target,
                "label": alias,
                "family": row.get("family") or "other",
                "description": row.get("description") or "",
            }
        )
        if target not in seen_models and target in described:
            seen_models.add(target)
            models_out.append(
                {
                    "id": target,
                    "label": row.get("id") or target,
                    "family": row.get("family") or "other",
                    "description": row.get("description") or "",
                    "is_default": alias == default_alias,
                    "aliases": list(row.get("aliases") or []),
                }
            )

    return {"default": default_alias, "models": models_out, "aliases": aliases_out}


def _remember_turn(
    conversation_id: str,
    *,
    module_id: str,
    user_text: str,
    assistant_text: str,
    model_alias: str | None,
    artifacts: list[dict[str, Any]] | None = None,
) -> None:
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    conv = _CONVERSATIONS.get(conversation_id)
    if not conv:
        title = " ".join(user_text.split())
        if len(title) > 60:
            title = title[:57].rstrip() + "…"
        conv = {
            "id": conversation_id,
            "module_id": module_id,
            "title": title or "Untitled chat",
            "updated_at": now,
            "messages": [],
            "artifacts": [],
        }
        _CONVERSATIONS[conversation_id] = conv
    conv["updated_at"] = now
    arts = [a for a in (artifacts or []) if isinstance(a, dict) and a.get("id")]
    conv["messages"].append({"role": "user", "text": user_text})
    assistant_msg: dict[str, Any] = {
        "role": "assistant",
        "text": assistant_text,
        "model": model_alias,
    }
    if arts:
        assistant_msg["artifacts"] = arts
    conv["messages"].append(assistant_msg)

    if arts:
        index = list(conv.get("artifacts") or [])
        seen = {str(a.get("id")) for a in index if isinstance(a, dict)}
        for art in arts:
            aid = str(art.get("id") or "")
            if not aid or aid in seen:
                continue
            index.append(
                {
                    "id": aid,
                    "kind": art.get("kind"),
                    "title": art.get("title"),
                    "created_at": now,
                }
            )
            seen.add(aid)
        conv["artifacts"] = index


def _retail_trace_attrs(
    *,
    trigger: str,
    brief: dict[str, Any] | None,
    truncated: bool,
    used_model: Any,
) -> dict[str, Any]:
    turn = get_turn_context() if trigger in (TRIGGER_RETAIL, TRIGGER_RETAIL_PAGE) else {}
    page = brief or {}
    arts = turn.get("artifacts") or []
    return {
        "mode": "page" if trigger == TRIGGER_RETAIL_PAGE else "main",
        "role": page.get("role") or turn.get("role") or "",
        "page_id": page.get("page_id") or "",
        "model": str(used_model or ""),
        "brief_chars": brief_chars(brief),
        "query_ids": list(turn.get("query_ids") or []),
        "skill_names": list(turn.get("skill_names") or []),
        "artifact_kind": (arts[-1].get("kind") if arts else None),
        "truncated": bool(truncated or turn.get("truncated")),
    }


def _emit_retail_mlflow(attrs: dict[str, Any]) -> None:
    """Best-effort local span tags for retail turns (no row payloads)."""
    try:
        import mlflow

        mlflow.set_experiment("diggi-hub-retail")
        with mlflow.start_run(run_name="retail_chat", nested=True):
            for key, value in attrs.items():
                if value is None or value == "":
                    continue
                if isinstance(value, (list, dict)):
                    mlflow.set_tag(key, json.dumps(value, default=str)[:500])
                else:
                    mlflow.set_tag(key, str(value)[:250])
    except Exception:  # noqa: BLE001
        logger.debug("retail mlflow trace skipped", exc_info=True)


def _normalize_interrupt_payload(value: Any) -> dict[str, Any]:
    """Shape HITL interrupt value for the SSE `interrupt` event."""
    if value is None:
        return {"action_requests": [], "review_configs": []}
    if hasattr(value, "value"):
        value = value.value
    if isinstance(value, (list, tuple)) and value:
        first = value[0]
        value = getattr(first, "value", first)
    if not isinstance(value, dict):
        return {"action_requests": [], "review_configs": [], "raw": str(value)}
    return {
        "action_requests": list(value.get("action_requests") or []),
        "review_configs": list(value.get("review_configs") or []),
    }


async def _pending_interrupt(graph: Any, config: dict[str, Any]) -> dict[str, Any] | None:
    """Return normalized interrupt payload if diggi_hub is paused for HITL."""
    try:
        state = await graph.aget_state(config)
    except Exception:  # noqa: BLE001
        return None
    interrupts = getattr(state, "interrupts", None) or ()
    if not interrupts:
        # Some LangGraph versions expose tasks with interrupts instead.
        tasks = getattr(state, "tasks", None) or ()
        collected: list[Any] = []
        for task in tasks:
            collected.extend(getattr(task, "interrupts", None) or ())
        interrupts = collected
    if not interrupts:
        return None
    return _normalize_interrupt_payload(interrupts[0])


def _drain_artifacts(
    emitted_artifact_ids: set[str],
    emitted_artifacts: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Pop new turn artifacts, track ids, and return SSE payloads."""
    out: list[dict[str, Any]] = []
    for art in pop_emitted_artifacts():
        aid = str(art.get("id") or "")
        if not aid or aid in emitted_artifact_ids:
            continue
        emitted_artifact_ids.add(aid)
        emitted_artifacts.append(art)
        out.append(art)
    return out


async def _consume_graph_events(
    graph: Any,
    inputs: Any,
    config: dict[str, Any],
    *,
    module_id: str,
    started: float,
    step_id: str,
    yielded_step: bool,
    first_token_at: float | None,
    parts: list[str],
    used_model: Any,
    emitted_artifact_ids: set[str],
    emitted_artifacts: list[dict[str, Any]],
) -> AsyncIterator[tuple[str, Any]]:
    """Yield internal control tuples while streaming graph events as SSE strings via side channel.

    Yields ``("sse", chunk)`` for client events and finally ``("meta", {...})``.
    """
    meta = {
        "yielded_step": yielded_step,
        "first_token_at": first_token_at,
        "used_model": used_model,
    }
    async for event in graph.astream_events(inputs, config=config, version="v2"):
        kind = event.get("event")
        data = event.get("data") or {}

        if kind == "on_tool_end" and module_id == MODULE_RETAIL:
            for art in _drain_artifacts(emitted_artifact_ids, emitted_artifacts):
                yield ("sse", sse("artifact", art))

        if kind == "on_chat_model_stream":
            chunk = data.get("chunk")
            if not isinstance(chunk, AIMessageChunk):
                continue
            text = _chunk_text(chunk)
            if not text:
                continue
            if meta["first_token_at"] is None:
                meta["first_token_at"] = time.monotonic()
                if meta["yielded_step"]:
                    yield ("sse", sse("step-done", {"id": step_id}))
                    meta["yielded_step"] = False
                yield (
                    "sse",
                    sse(
                        "thought-done",
                        {"seconds": round(meta["first_token_at"] - started, 1)},
                    ),
                )
            parts.append(text)
            yield ("sse", sse("token", {"text": text}))
        elif kind == "on_chat_model_end":
            output = data.get("output")
            meta_out = getattr(output, "response_metadata", None) or {}
            if isinstance(meta_out, dict):
                meta["used_model"] = (
                    meta_out.get("model_name") or meta_out.get("model") or meta["used_model"]
                )

    yield ("meta", meta)


async def _stream_turn(
    body: ChatBody,
    *,
    module_id: str,
    default_trigger: str,
    step_label: str,
    recursion_limit: int,
    default_model_alias: str,
) -> AsyncIterator[str]:
    message = (body.message or "").strip()
    if not message:
        yield sse("error", {"message": "Message is empty. Type a question and send again."})
        return

    conversation_id = (body.conversation_id or "").strip() or _new_conversation_id()
    reply_id = f"a_{uuid.uuid4().hex[:16]}"
    model_alias = (body.model_alias or "").strip() or None
    trigger = (body.trigger or default_trigger).strip() or default_trigger

    page_brief = body.page
    brief_truncated = False
    if module_id == MODULE_RETAIL:
        page_brief, brief_truncated = trim_brief(body.page)
        if trigger == TRIGGER_RETAIL_PAGE:
            model_alias = None  # server forces haiku via page agent

    yield sse("start", {"conversation_id": conversation_id, "id": reply_id})

    graph = get_diggi_hub()
    config = {
        "configurable": {"thread_id": conversation_id},
        "recursion_limit": recursion_limit,
    }
    inputs: dict[str, Any] = {
        "messages": [HumanMessage(content=message)],
        "trigger": trigger,
        "model_alias": model_alias,
        "page": page_brief,
        "role": (page_brief or {}).get("role") if isinstance(page_brief, dict) else None,
        "mode": "page" if trigger == TRIGGER_RETAIL_PAGE else "main",
    }

    started = time.monotonic()
    step_id = f"s_{module_id.replace('-', '_')}"
    parts: list[str] = []
    used_model: Any = model_alias or default_model_alias
    emitted_artifact_ids: set[str] = set()
    emitted_artifacts: list[dict[str, Any]] = []
    yielded_step = True
    first_token_at: float | None = None

    try:
        yield sse("step", {"id": step_id, "label": step_label})

        async for kind, payload in _consume_graph_events(
            graph,
            inputs,
            config,
            module_id=module_id,
            started=started,
            step_id=step_id,
            yielded_step=yielded_step,
            first_token_at=first_token_at,
            parts=parts,
            used_model=used_model,
            emitted_artifact_ids=emitted_artifact_ids,
            emitted_artifacts=emitted_artifacts,
        ):
            if kind == "sse":
                yield payload
            else:
                yielded_step = bool(payload.get("yielded_step"))
                first_token_at = payload.get("first_token_at")
                used_model = payload.get("used_model") or used_model

        # Flush any artifacts emitted after the last tool_end observation.
        if module_id == MODULE_RETAIL:
            for art in _drain_artifacts(emitted_artifact_ids, emitted_artifacts):
                yield sse("artifact", art)

        pending = await _pending_interrupt(graph, config)
        if pending is not None:
            _PENDING_HITL[conversation_id] = {
                "reply_id": reply_id,
                "module_id": module_id,
                "user_text": message,
                "trigger": trigger,
                "page_brief": page_brief if isinstance(page_brief, dict) else None,
                "brief_truncated": brief_truncated,
                "parts": list(parts),
                "used_model": used_model,
                "started": started,
                "step_id": step_id,
                "recursion_limit": recursion_limit,
                "emitted_artifacts": list(emitted_artifacts),
            }
            if yielded_step:
                yield sse("step-done", {"id": step_id})
                yield sse("thought-done", {"seconds": round(time.monotonic() - started, 1)})
            yield sse(
                "interrupt",
                {
                    "conversation_id": conversation_id,
                    "id": reply_id,
                    "action_requests": pending.get("action_requests") or [],
                    "review_configs": pending.get("review_configs") or [],
                },
            )
            return

        if yielded_step:
            yield sse("step-done", {"id": step_id})
            yield sse("thought-done", {"seconds": round(time.monotonic() - started, 1)})

        assistant_text = "".join(parts).strip()
        if not assistant_text:
            logger.warning(
                "chat stream used final-state fallback module=%s conversation=%s "
                "(no on_chat_model_stream tokens)",
                module_id,
                conversation_id,
            )
            state = await graph.aget_state(config)
            values = state.values if state else {}
            msgs = values.get("messages") or []
            for msg in reversed(msgs):
                if getattr(msg, "type", None) == "ai":
                    assistant_text = _chunk_text(msg)
                    if assistant_text:
                        yield sse("token", {"text": assistant_text})
                    break
        else:
            logger.info(
                "chat stream tokens=%s module=%s conversation=%s",
                len(parts),
                module_id,
                conversation_id,
            )

        _remember_turn(
            conversation_id,
            module_id=module_id,
            user_text=message,
            assistant_text=assistant_text,
            model_alias=str(used_model) if used_model else None,
            artifacts=emitted_artifacts,
        )

        if module_id == MODULE_RETAIL:
            _emit_retail_mlflow(
                _retail_trace_attrs(
                    trigger=trigger,
                    brief=page_brief if isinstance(page_brief, dict) else None,
                    truncated=brief_truncated,
                    used_model=used_model,
                )
            )

        yield sse(
            "done",
            {
                "id": reply_id,
                "meta": {
                    "model": used_model,
                    "latency_ms": int((time.monotonic() - started) * 1000),
                },
            },
        )
    except Exception as exc:
        logger.exception("chat stream failed module=%s", module_id)
        if yielded_step:
            yield sse("step-done", {"id": step_id})
        if first_token_at is None:
            yield sse(
                "thought-done",
                {"seconds": round(time.monotonic() - started, 1)},
            )
        yield sse("error", {"message": _friendly_stream_error(exc)})


async def _stream_resume(
    body: ResumeBody,
    *,
    module_id: str,
    recursion_limit: int,
    default_model_alias: str,
) -> AsyncIterator[str]:
    conversation_id = (body.conversation_id or "").strip()
    if not conversation_id:
        yield sse("error", {"message": "conversation_id is required to resume."})
        return

    pending = _PENDING_HITL.get(conversation_id)
    if not pending or pending.get("module_id") != module_id:
        yield sse(
            "error",
            {"message": "No pending tool approval for this conversation. Send a new message."},
        )
        return

    reply_id = (body.reply_id or pending.get("reply_id") or f"a_{uuid.uuid4().hex[:16]}")
    decisions = list(body.decisions or [])
    if not decisions:
        yield sse("error", {"message": "decisions are required to resume."})
        return

    graph = get_diggi_hub()
    config = {
        "configurable": {"thread_id": conversation_id},
        "recursion_limit": int(pending.get("recursion_limit") or recursion_limit),
    }
    started = float(pending.get("started") or time.monotonic())
    step_id = str(pending.get("step_id") or f"s_{module_id.replace('-', '_')}")
    parts: list[str] = list(pending.get("parts") or [])
    used_model: Any = pending.get("used_model") or default_model_alias
    emitted_artifacts: list[dict[str, Any]] = [
        a for a in (pending.get("emitted_artifacts") or []) if isinstance(a, dict) and a.get("id")
    ]
    emitted_artifact_ids: set[str] = {str(a["id"]) for a in emitted_artifacts}
    trigger = str(pending.get("trigger") or TRIGGER_RETAIL)
    page_brief = pending.get("page_brief")
    brief_truncated = bool(pending.get("brief_truncated"))
    user_text = str(pending.get("user_text") or "")

    yield sse("start", {"conversation_id": conversation_id, "id": reply_id, "resumed": True})

    try:
        yield sse("step", {"id": step_id, "label": "Resuming"})
        yielded_step = True
        first_token_at: float | None = None

        async for kind, payload in _consume_graph_events(
            graph,
            Command(resume={"decisions": decisions}),
            config,
            module_id=module_id,
            started=started,
            step_id=step_id,
            yielded_step=yielded_step,
            first_token_at=first_token_at,
            parts=parts,
            used_model=used_model,
            emitted_artifact_ids=emitted_artifact_ids,
            emitted_artifacts=emitted_artifacts,
        ):
            if kind == "sse":
                yield payload
            else:
                yielded_step = bool(payload.get("yielded_step"))
                first_token_at = payload.get("first_token_at")
                used_model = payload.get("used_model") or used_model

        if module_id == MODULE_RETAIL:
            for art in _drain_artifacts(emitted_artifact_ids, emitted_artifacts):
                yield sse("artifact", art)

        # Nested HITL can interrupt again (another gated tool in the same turn).
        again = await _pending_interrupt(graph, config)
        if again is not None:
            _PENDING_HITL[conversation_id] = {
                **pending,
                "reply_id": reply_id,
                "parts": list(parts),
                "used_model": used_model,
                "emitted_artifacts": list(emitted_artifacts),
            }
            if yielded_step:
                yield sse("step-done", {"id": step_id})
            yield sse(
                "interrupt",
                {
                    "conversation_id": conversation_id,
                    "id": reply_id,
                    "action_requests": again.get("action_requests") or [],
                    "review_configs": again.get("review_configs") or [],
                },
            )
            return

        _PENDING_HITL.pop(conversation_id, None)

        if yielded_step:
            yield sse("step-done", {"id": step_id})
            if first_token_at is None:
                yield sse("thought-done", {"seconds": round(time.monotonic() - started, 1)})

        assistant_text = "".join(parts).strip()
        if not assistant_text:
            state = await graph.aget_state(config)
            values = state.values if state else {}
            msgs = values.get("messages") or []
            for msg in reversed(msgs):
                if getattr(msg, "type", None) == "ai":
                    assistant_text = _chunk_text(msg)
                    if assistant_text:
                        yield sse("token", {"text": assistant_text})
                    break

        _remember_turn(
            conversation_id,
            module_id=module_id,
            user_text=user_text,
            assistant_text=assistant_text,
            model_alias=str(used_model) if used_model else None,
            artifacts=emitted_artifacts,
        )

        if module_id == MODULE_RETAIL:
            _emit_retail_mlflow(
                _retail_trace_attrs(
                    trigger=trigger,
                    brief=page_brief if isinstance(page_brief, dict) else None,
                    truncated=brief_truncated,
                    used_model=used_model,
                )
            )

        yield sse(
            "done",
            {
                "id": reply_id,
                "meta": {
                    "model": used_model,
                    "latency_ms": int((time.monotonic() - started) * 1000),
                },
            },
        )
    except Exception as exc:
        logger.exception("chat resume failed module=%s", module_id)
        yield sse("error", {"message": _friendly_stream_error(exc)})


def _list_module_conversations(module_id: str) -> dict[str, Any]:
    items = sorted(
        (c for c in _CONVERSATIONS.values() if c.get("module_id") == module_id),
        key=lambda c: c.get("updated_at") or "",
        reverse=True,
    )
    return {
        "conversations": [
            {
                "id": c["id"],
                "title": c.get("title") or "Untitled chat",
                "updated_at": c.get("updated_at"),
                "message_count": len(c.get("messages") or []),
            }
            for c in items
        ]
    }


def _conversation_payload(conv: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": conv["id"],
        "module_id": conv.get("module_id"),
        "title": conv.get("title") or "Untitled chat",
        "updated_at": conv.get("updated_at"),
        "messages": conv.get("messages") or [],
        "artifacts": conv.get("artifacts") or [],
    }


def _ensure_conversation_route(app: FastAPI) -> None:
    """Register global + ensure idempotent (AgentServer may rebuild the ASGI app)."""
    global _CONVERSATION_ROUTE_MOUNTED
    paths = {getattr(r, "path", None) for r in getattr(app, "routes", [])}
    if "/v1/conversations/{conversation_id}" in paths:
        _CONVERSATION_ROUTE_MOUNTED = True
        return

    @app.get("/v1/conversations/{conversation_id}", response_model=None)
    def get_conversation(conversation_id: str):
        conv = _CONVERSATIONS.get(conversation_id)
        if not conv:
            return JSONResponse(
                {"error": f"No conversation with id '{conversation_id}'."},
                status_code=404,
            )
        return _conversation_payload(conv)

    _CONVERSATION_ROUTE_MOUNTED = True


def _mount_module_routes(
    app: FastAPI,
    *,
    module_id: str,
    default_trigger: str,
    step_label: str,
    load_cfg: Callable[[], dict[str, Any]],
    allowed_fn: Callable[[dict[str, Any] | None], list[str]],
) -> None:
    @app.get(f"/v1/modules/{module_id}/models")
    def list_models() -> dict[str, Any]:
        cfg = load_cfg()
        return models_catalog(cfg=cfg, allowed=allowed_fn(cfg))

    @app.get(f"/v1/modules/{module_id}/conversations")
    def list_conversations() -> dict[str, Any]:
        return _list_module_conversations(module_id)

    @app.get(f"/v1/modules/{module_id}/conversations/{{conversation_id}}", response_model=None)
    def get_module_conversation(conversation_id: str):
        conv = _CONVERSATIONS.get(conversation_id)
        if not conv or str(conv.get("module_id") or "") != module_id:
            return JSONResponse(
                {"error": f"No conversation with id '{conversation_id}'."},
                status_code=404,
            )
        return _conversation_payload(conv)

    @app.post(f"/v1/modules/{module_id}/chat/stream")
    async def chat_stream(body: ChatBody, request: Request) -> StreamingResponse:
        # Token already captured by ForwardedTokenMiddleware / AgentServer headers.
        _ = request
        cfg = load_cfg()
        agent_cfg = cfg.get("agent") or {}
        recursion_limit = int(agent_cfg.get("recursion_limit") or 10)
        default_model = str(agent_cfg.get("model_alias") or "default")

        async def generate() -> AsyncIterator[str]:
            async for chunk in _stream_turn(
                body,
                module_id=module_id,
                default_trigger=default_trigger,
                step_label=step_label,
                recursion_limit=recursion_limit,
                default_model_alias=default_model,
            ):
                yield chunk

        return StreamingResponse(generate(), media_type="text/event-stream", headers=SSE_HEADERS)

    @app.post(f"/v1/modules/{module_id}/chat/resume")
    async def chat_resume(body: ResumeBody, request: Request) -> StreamingResponse:
        _ = request
        cfg = load_cfg()
        agent_cfg = cfg.get("agent") or {}
        recursion_limit = int(agent_cfg.get("recursion_limit") or 10)
        default_model = str(agent_cfg.get("model_alias") or "default")

        async def generate() -> AsyncIterator[str]:
            async for chunk in _stream_resume(
                body,
                module_id=module_id,
                recursion_limit=recursion_limit,
                default_model_alias=default_model,
            ):
                yield chunk

        return StreamingResponse(generate(), media_type="text/event-stream", headers=SSE_HEADERS)

    _ensure_conversation_route(app)


def mount_aladdin_routes(app: FastAPI) -> None:
    """Attach Aladdin V2 chat/models/conversation routes."""
    _mount_module_routes(
        app,
        module_id=MODULE_ALADDIN,
        default_trigger=TRIGGER_ALADDIN,
        step_label="Aladdin",
        load_cfg=load_aladdin_config,
        allowed_fn=aladdin_allowed_aliases,
    )


def mount_retail_routes(app: FastAPI) -> None:
    """Attach Retail AI chat/models/conversation routes."""
    _mount_module_routes(
        app,
        module_id=MODULE_RETAIL,
        default_trigger=TRIGGER_RETAIL,
        step_label="Retail",
        load_cfg=load_retail_config,
        allowed_fn=retail_allowed_aliases,
    )
