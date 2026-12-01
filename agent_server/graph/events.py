"""One chat turn as server-sent events, in the cost chat dock's contract.

start{conversation_id,id} · step{id,label} · step-done{id} · thought-done{seconds} · token{text} ·
table{table} · sources{items} · followups{items} · done{id,meta} · error{message,code}

The agent runs in a task that feeds a queue, so keepalive comments go out while a tool waits on SQL,
and the turn can be cut at its time budget. The table and sources come from tool artifacts (built
on the server), never from the model. After the turn, figures in the answer that no tool returned
are listed in meta.unverified.
"""

from __future__ import annotations

import asyncio
import bisect
import json
import logging
import re
import time
from typing import AsyncIterator

from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, ToolMessage

from agent_server.backend_client import BackendAuthError, BackendError

logger = logging.getLogger(__name__)

KEEPALIVE = ": keepalive\n\n"


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


def message_text(m) -> str:
    text = getattr(m, "text", "")  # a str property in langchain-core 1.x
    if isinstance(text, str) and text:
        return str(text)
    content = getattr(m, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in content)
    return ""


# --- figures check ---------------------------------------------------------------------------------

_TEXT_NUM = re.compile(r"(?<![\w/.])[-−]?€?\s?(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?\s?(k|M|bn|%)?(?![\w/])")
_TOOL_NUM = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")
_SCALE = {"k": 1e3, "M": 1e6, "bn": 1e9}


def _tool_numbers(texts: list[str]) -> list[float]:
    vals: set[float] = set()
    for t in texts:
        for raw in _TOOL_NUM.findall(t):
            try:
                v = abs(float(raw))
            except ValueError:
                continue
            vals.add(v)
            vals.add(round(v * 100, 6))  # fractions shown as %
    return sorted(vals)


def unverified_numbers(answer: str, tool_texts: list[str]) -> list[str]:
    """Figures in the answer that match no number in this turn's tool results (within display rounding)."""
    known = _tool_numbers(tool_texts)
    misses = []
    for m in _TEXT_NUM.finditer(answer):
        whole, frac, unit = m.group(1), m.group(2), m.group(3)
        value = float(whole.replace(",", "") + (f".{frac}" if frac else ""))
        if not unit and not frac and value <= 12:
            continue  # ranks, counts, months
        if not unit and not frac and 1990 <= value <= 2100:
            continue  # years
        scale = _SCALE.get(unit or "", 1.0)
        target = value * scale
        tol = 0.5 * 10 ** (-len(frac or "")) * scale + 1e-9
        i = bisect.bisect_left(known, target - tol)
        if i < len(known) and known[i] <= target + tol:
            continue
        misses.append(m.group(0).strip())
    return misses


# --- mapper ----------------------------------------------------------------------------------------

class TurnMapper:
    """Maps LangGraph stream items to dock events and keeps what `done` needs."""

    def __init__(self, pack, ctx, reply_id: str, model_name: str):
        self.pack, self.ctx, self.reply_id, self.model_name = pack, ctx, reply_id, model_name
        self.started = time.monotonic()
        self.first_token_at: float | None = None
        self.parts: list[str] = []
        self.need_break = False
        self.sources: list[dict] = []
        self.table: dict | None = None
        self.table_priority = 0
        self.tool_texts: list[str] = []
        self.steps: dict[str, str] = {}
        self.tools_used: list[str] = []
        self.tokens = 0

    def on_messages(self, chunk, meta: dict) -> list[str]:
        if (meta or {}).get("langgraph_node") != "model" or not isinstance(chunk, AIMessageChunk):
            return []
        text = message_text(chunk)
        if not text:
            return []
        out = []
        if self.first_token_at is None:
            self.first_token_at = time.monotonic()
            out.append(sse("thought-done", {"seconds": round(self.first_token_at - self.started, 1)}))
        if self.need_break and self.parts and not "".join(self.parts).endswith("\n"):
            self.parts.append("\n\n")
            out.append(sse("token", {"text": "\n\n"}))
        self.need_break = False
        self.parts.append(text)
        out.append(sse("token", {"text": text}))
        return out

    def on_updates(self, chunk: dict) -> list[str]:
        out = []
        for update in (chunk or {}).values():
            if not isinstance(update, dict):
                continue
            for m in update.get("messages") or []:
                if isinstance(m, AIMessage):
                    usage = getattr(m, "usage_metadata", None) or {}
                    self.tokens += int(usage.get("total_tokens") or 0)
                    plant = self.ctx.page.plant if self.ctx.page else None
                    for call in m.tool_calls:
                        if call["id"] in self.steps:
                            continue
                        label = self.pack.step_label(call["name"], call.get("args") or {}, plant)
                        self.steps[call["id"]] = label
                        self.tools_used.append(call["name"])
                        self.need_break = True
                        out.append(sse("step", {"id": call["id"], "label": label}))
                elif isinstance(m, ToolMessage):
                    out.append(sse("step-done", {"id": m.tool_call_id}))
                    self.tool_texts.append(message_text(m))
                    art = m.artifact if isinstance(getattr(m, "artifact", None), dict) else {}
                    for s in art.get("sources") or []:
                        if s not in self.sources:
                            self.sources.append(s)
                    if art.get("table") and int(art.get("table_priority", 1)) >= self.table_priority:
                        self.table, self.table_priority = art["table"], int(art.get("table_priority", 1))
        return out

    def finish(self) -> list[str]:
        answer = "".join(self.parts)
        out = []
        if not answer.strip():
            msg = "I could not finish an answer for this one. Try a narrower question."
            out.append(sse("token", {"text": msg}))
            answer = msg
        if self.table:
            out.append(sse("table", {"table": self.table}))
        if self.sources:
            out.append(sse("sources", {"items": self.sources}))
        followups = self.pack.followups(self.ctx.page.page_id if self.ctx.page else None)
        if followups:
            out.append(sse("followups", {"items": followups}))
        out.append(sse("done", {"id": self.reply_id, "meta": {
            "model": self.model_name, "latency_ms": int((time.monotonic() - self.started) * 1000),
            "tokens": self.tokens, "tools": self.tools_used,
            "unverified": unverified_numbers(answer, self.tool_texts)}}))
        return out


def error_event(exc: BaseException) -> str:
    from platform_databricks import AuthError

    try:
        from platform_models import MissingUserTokenError, ModelFactoryError
    except ImportError:  # pragma: no cover
        MissingUserTokenError = ModelFactoryError = ()  # type: ignore[assignment]
    try:
        from langgraph.errors import GraphRecursionError
    except ImportError:  # pragma: no cover
        GraphRecursionError = ()  # type: ignore[assignment]

    if isinstance(exc, (BackendAuthError, AuthError, MissingUserTokenError)):
        return sse("error", {"message": str(exc) or "Your session has expired. Reload the page and sign in again.",
                             "code": "reauth"})
    if isinstance(exc, GraphRecursionError):
        return sse("error", {"message": "This needed too many steps. Try a narrower question.", "code": "limit"})
    if isinstance(exc, BackendError):
        return sse("error", {"message": str(exc), "code": "backend"})
    if isinstance(exc, ModelFactoryError) or type(exc).__module__.split(".")[0] in {"openai", "httpx", "httpx2"}:
        logger.warning("Model call failed: %s", type(exc).__name__)
        return sse("error", {"message": "The language model is not available right now. Try again in a minute.",
                             "code": "model_unavailable"})
    logger.error("Chat turn failed", exc_info=exc)
    return sse("error", {"message": "Something went wrong while answering. Try again.", "code": "internal"})


async def stream_turn(agent, pack, ctx, message: str, *, reply_id: str, model_name: str, recursion_limit: int = 40,
                      keepalive_s: float = 15.0, budget_s: float = 150.0, ui: dict | None = None,
                      on_finish=None) -> AsyncIterator[str]:
    yield sse("start", {"conversation_id": ctx.conversation_id, "id": reply_id})
    mapper = TurnMapper(pack, ctx, reply_id, model_name)
    queue: asyncio.Queue = asyncio.Queue()
    end = object()
    inputs = {"messages": [HumanMessage(message, additional_kwargs={"ui": ui or {}})]}
    config = {"configurable": {"thread_id": ctx.conversation_id}, "recursion_limit": recursion_limit}

    async def produce():
        try:
            async for item in agent.astream(inputs, config=config, context=ctx, stream_mode=["messages", "updates"]):
                await queue.put(item)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - every failure becomes an error event
            await queue.put(("error", exc))
        finally:
            await queue.put(end)

    task = asyncio.create_task(produce())
    loop = asyncio.get_running_loop()
    deadline = loop.time() + budget_s
    try:
        while True:
            wait = min(keepalive_s, max(0.0, deadline - loop.time()))
            try:
                item = await asyncio.wait_for(queue.get(), timeout=wait)
            except asyncio.TimeoutError:
                if loop.time() >= deadline:
                    task.cancel()
                    yield sse("error", {"message": "This is taking too long. Try again, or ask a narrower question.",
                                        "code": "timeout"})
                    return
                yield KEEPALIVE
                continue
            if item is end:
                break
            mode, chunk = item
            if mode == "error":
                yield error_event(chunk)
                return
            events = mapper.on_messages(*chunk) if mode == "messages" else mapper.on_updates(chunk)
            for ev in events:
                yield ev
        for ev in mapper.finish():
            yield ev
    finally:
        if not task.done():
            task.cancel()
        if on_finish is not None:
            try:
                await on_finish()
            except Exception:  # noqa: BLE001
                logger.warning("Turn cleanup failed", exc_info=True)
