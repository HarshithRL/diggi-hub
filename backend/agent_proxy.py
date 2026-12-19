"""Forwards module chat to agent_server (FastAPI on loopback) for modules that have a real agent.

Flask stays the only public entry: it checks the user's module grant first, then calls agent_server
with the user's forwarded token so the agent acts as that user. SSE bytes are passed through
unchanged; agent_server speaks the assistant chat event contract.
"""

from __future__ import annotations

import os
import re

import requests

AGENT_MODULES = frozenset({"aladdin-v2", "retail-ai"})
TOKEN_HEADER = "X-Forwarded-Access-Token"
REQUEST_ID_HEADER = "X-Request-ID"
_AGENT_CONVERSATION = re.compile(r"^cv_[0-9a-f]{32}$")
STREAM_TIMEOUT = (5, 180)
JSON_TIMEOUT = (5, 30)
UNAVAILABLE = (
    "The assistant service isn't running. "
    "Start agent_server (`python -m agent_server.start_server`) and try again."
)
DEFAULT_TRIGGER = "aladdin_agent"
_DEFAULT_TRIGGERS = {
    "aladdin-v2": "aladdin_agent",
    "retail-ai": "retail_agent",
}


def default_trigger(module_id: str) -> str:
    """Per-module diggi_hub trigger when the client omits ``trigger``."""
    return _DEFAULT_TRIGGERS.get(module_id, DEFAULT_TRIGGER)


class AgentUnavailable(Exception):
    """agent_server could not be reached."""


def is_agent_module(module_id: str) -> bool:
    return module_id in AGENT_MODULES


def is_agent_conversation(conversation_id: str | None) -> bool:
    return bool(conversation_id and _AGENT_CONVERSATION.match(conversation_id))


def _base_url() -> str:
    return (os.environ.get("AGENT_SERVER_URL") or "http://127.0.0.1:8001").strip().rstrip("/")


def _headers(incoming) -> dict:
    out = {"Accept": "application/json"}
    for name in (TOKEN_HEADER, REQUEST_ID_HEADER):
        value = incoming.get(name)
        if value:
            out[name] = value
    return out


def _call(method: str, path: str, incoming, **kw):
    try:
        return requests.request(method, _base_url() + path, headers=_headers(incoming), **kw)
    except (requests.ConnectionError, requests.Timeout) as exc:
        raise AgentUnavailable(str(exc)) from exc


def chat_payload(body: dict, module_id: str | None = None) -> dict:
    """Body forwarded to agent_server ChatBody."""
    payload = {"message": (body.get("message") or "").strip()}
    cid = (body.get("conversation_id") or "").strip()
    if is_agent_conversation(cid):
        payload["conversation_id"] = cid
    for key in ("page", "model_alias"):
        if body.get(key) is not None:
            payload[key] = body[key]
    fallback = default_trigger(module_id) if module_id else DEFAULT_TRIGGER
    trigger = (body.get("trigger") or "").strip() or fallback
    payload["trigger"] = trigger
    return payload


def open_stream(module_id: str, body: dict, incoming):
    """POST the turn and return the streaming upstream response (caller closes it)."""
    headers_kw = {
        "json": chat_payload(body, module_id=module_id),
        "stream": True,
        "timeout": STREAM_TIMEOUT,
    }
    return _call("POST", f"/v1/modules/{module_id}/chat/stream", incoming, **headers_kw)


def resume_payload(body: dict) -> dict:
    """Body forwarded to agent_server ResumeBody."""
    payload: dict = {
        "conversation_id": (body.get("conversation_id") or "").strip(),
        "decisions": list(body.get("decisions") or []),
    }
    reply_id = (body.get("reply_id") or body.get("id") or "").strip()
    if reply_id:
        payload["reply_id"] = reply_id
    return payload


def open_resume_stream(module_id: str, body: dict, incoming):
    """POST HITL decisions and continue the SSE stream."""
    headers_kw = {
        "json": resume_payload(body),
        "stream": True,
        "timeout": STREAM_TIMEOUT,
    }
    return _call("POST", f"/v1/modules/{module_id}/chat/resume", incoming, **headers_kw)


def get_json(path: str, incoming, method: str = "GET"):
    """(status, json body) from agent_server. Raises AgentUnavailable."""
    res = _call(method, path, incoming, timeout=JSON_TIMEOUT)
    try:
        data = res.json()
    except ValueError:
        data = {"error": f"The assistant service answered HTTP {res.status_code}."}
    finally:
        res.close()
    return res.status_code, data


def error_body(res) -> dict:
    """The JSON error of a refused (non-2xx) upstream response, closing it."""
    try:
        data = res.json()
    except ValueError:
        data = None
    finally:
        res.close()
    if isinstance(data, dict) and data.get("error"):
        return {"error": data["error"]}
    detail = data.get("detail") if isinstance(data, dict) else None
    return {
        "error": str(detail)
        if detail
        else f"The assistant service answered HTTP {res.status_code}."
    }
