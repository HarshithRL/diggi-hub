"""agent_server FastAPI app. Bound to 127.0.0.1; only the Flask backend calls it (after its grant check).

Routes
  GET    /healthz
  POST   /v1/modules/{module_id}/chat/stream     SSE, the Aladdin V2 chat dock's event contract
  GET    /v1/modules/{module_id}/conversations   the caller's conversations
  GET    /v1/conversations/{conversation_id}     one conversation, messages in the dock's shape
  DELETE /v1/conversations/{conversation_id}

The user's token arrives in X-Forwarded-Access-Token; platform_models.ForwardedTokenMiddleware keeps
it in a context variable for the whole request (model calls through the AI Gateway run as the user),
and tools pass it on to the backend page API.
"""

from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any, Callable

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from agent_server import identity
from agent_server.backend_client import BackendClient
from agent_server.config import Settings, load_settings
from agent_server.graph.builder import build_agent
from agent_server.graph.context import AgentContext, parse_snapshot
from agent_server.graph.events import stream_turn
from agent_server.graph.history import to_display
from agent_server.graph.registry import get_pack
from platform_databricks import AuthError
from platform_models import ForwardedTokenMiddleware, current_user_token

logger = logging.getLogger(__name__)

AGENT_MODULES = ("aladdin-v2",)
SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
CONVERSATION_ID = r"^cv_[0-9a-f]{32}$"


class ChatBody(BaseModel):
    message: str = Field(max_length=4000)
    conversation_id: str | None = Field(default=None, pattern=CONVERSATION_ID)
    model_alias: str | None = Field(default=None, max_length=40)
    page: dict | None = None


class TurnLimiter:
    """At most `max_turns` live turns, one per conversation. Entries expire, so a dropped stream cannot leak."""

    def __init__(self, max_turns: int, ttl_s: float):
        self.max_turns, self.ttl_s = max_turns, ttl_s
        self._live: dict[str, float] = {}

    def acquire(self, conversation_id: str) -> str | None:
        now = time.monotonic()
        self._live = {k: t for k, t in self._live.items() if now - t < self.ttl_s}
        if conversation_id in self._live:
            return "busy"
        if len(self._live) >= self.max_turns:
            return "full"
        self._live[conversation_id] = now
        return None

    def release(self, conversation_id: str) -> None:
        self._live.pop(conversation_id, None)


@dataclass
class Services:
    settings: Settings
    backend: Any
    store: Any
    checkpointer: Any
    agents: dict
    identify: Callable
    model_name: str
    limiter: TurnLimiter
    closers: list = field(default_factory=list)


def _error(status: int, message: str) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=status)


def _title(message: str) -> str:
    t = " ".join(message.split())
    return t if len(t) <= 60 else t[:57].rstrip() + "…"


def create_app(*, settings: Settings | None = None, store=None, checkpointer=None, backend=None, model=None,
               factory=None, identify_fn: Callable | None = None) -> FastAPI:
    """Production builds everything from the environment; tests pass fakes for any piece."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        s = settings or load_settings()
        closers = []
        b = backend
        if b is None:
            b = BackendClient(s.backend_url, timeout_s=s.tool_timeout_s, slow_timeout_s=s.slow_tool_timeout_s)
            closers.append(b.aclose)
        st, cp = store, checkpointer
        if st is None or cp is None:
            from agent_server.db import AgentDatabase

            db = await AgentDatabase.open(s.db_schema)
            st, cp = st or db.conversations, cp or db.checkpointer
            closers.append(db.close)
        f, m = factory, model
        if m is None:
            from platform_models import ModelFactory

            f = f or ModelFactory.from_env()
            m = f.chat("default")
        agents = {mid: build_agent(get_pack(mid), model=m, checkpointer=cp, factory=f) for mid in AGENT_MODULES}
        app.state.svc = Services(settings=s, backend=b, store=st, checkpointer=cp, agents=agents,
                                 identify=identify_fn or identity.identify,
                                 model_name=str(getattr(m, "model_name", None) or getattr(m, "model", None) or "model"),
                                 limiter=TurnLimiter(s.max_turns, s.turn_budget_s + 30), closers=closers)
        logger.info("agent_server ready: modules %s, backend %s", ", ".join(agents), s.backend_url)
        try:
            yield
        finally:
            for close in closers:
                await close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(ForwardedTokenMiddleware)

    @app.exception_handler(RequestValidationError)
    async def _invalid(request: Request, exc: RequestValidationError):
        return _error(400, "Invalid request.")

    async def _who(svc: Services):
        try:
            return await svc.identify(current_user_token()), None
        except AuthError as exc:
            return None, _error(401, str(exc) or "Sign in again.")

    @app.get("/healthz")
    async def healthz():
        return {"ok": True}

    @app.post("/v1/modules/{module_id}/chat/stream")
    async def chat_stream(module_id: str, body: ChatBody, request: Request):
        svc: Services = request.app.state.svc
        pack, agent = get_pack(module_id), svc.agents.get(module_id)
        if pack is None or agent is None:
            return _error(404, "This module has no assistant.")
        who, denied = await _who(svc)
        if denied:
            return denied
        message = body.message.strip()
        if not message:
            return _error(400, "Message is required.")
        email = who["email"]
        if body.conversation_id:
            conv = await svc.store.get(body.conversation_id, email)
            if conv is None or conv["module_id"] != module_id:
                return _error(404, "Conversation not available.")
        else:
            conv = await svc.store.create(f"cv_{uuid.uuid4().hex}", email, module_id, _title(message))
        busy = svc.limiter.acquire(conv["id"])
        if busy == "busy":
            return _error(409, "This conversation is still answering. Wait for it or stop it first.")
        if busy == "full":
            return _error(429, "The assistant is busy. Try again in a moment.")
        page = parse_snapshot(body.page, module_id=module_id, pages=pack.pages)
        token = current_user_token()
        ctx = AgentContext(email=email, module_id=module_id, conversation_id=conv["id"], page=page,
                           model_alias=body.model_alias, token=token, backend=svc.backend)
        ui = {"ts": int(time.time() * 1000), "page_id": page.page_id if page else None,
              "plant": page.plant if page else None}

        async def finish():
            svc.limiter.release(conv["id"])
            await svc.store.touch(conv["id"], email)

        s = svc.settings
        events = stream_turn(agent, pack, ctx, message, reply_id=f"a_{uuid.uuid4().hex[:12]}",
                             model_name=body.model_alias or svc.model_name, recursion_limit=s.recursion_limit,
                             keepalive_s=s.keepalive_s, budget_s=s.turn_budget_s, ui=ui, on_finish=finish)
        return StreamingResponse(events, media_type="text/event-stream", headers=SSE_HEADERS)

    @app.get("/v1/modules/{module_id}/conversations")
    async def conversations(module_id: str, request: Request):
        svc: Services = request.app.state.svc
        who, denied = await _who(svc)
        if denied:
            return denied
        rows = await svc.store.list_for(who["email"], module_id)
        return {"conversations": [{"id": r["id"], "title": r["title"], "updated_at": r["updated_at"],
                                   "message_count": r["turns"] * 2} for r in rows]}

    @app.get("/v1/conversations/{conversation_id}")
    async def conversation(conversation_id: str, request: Request):
        svc: Services = request.app.state.svc
        who, denied = await _who(svc)
        if denied:
            return denied
        conv = await svc.store.get(conversation_id, who["email"])
        agent = svc.agents.get(conv["module_id"]) if conv else None
        if conv is None or agent is None:
            return _error(404, "Conversation not available.")
        state = await agent.aget_state({"configurable": {"thread_id": conversation_id}})
        messages = (state.values or {}).get("messages", []) if state else []
        return {"id": conv["id"], "module_id": conv["module_id"], "title": conv["title"],
                "updated_at": conv["updated_at"], "messages": to_display(messages, get_pack(conv["module_id"]))}

    @app.delete("/v1/conversations/{conversation_id}")
    async def delete_conversation(conversation_id: str, request: Request):
        svc: Services = request.app.state.svc
        who, denied = await _who(svc)
        if denied:
            return denied
        if not await svc.store.delete(conversation_id, who["email"]):
            return _error(404, "Conversation not available.")
        await svc.checkpointer.adelete_thread(conversation_id)
        return {"deleted": conversation_id}

    return app


app = create_app()
