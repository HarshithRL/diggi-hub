"""ASGI middleware that captures the Databricks Apps forwarded user token.

Works with FastAPI, Starlette and any ASGI framework, including streaming
responses: the token stays set for the whole lifetime of the request, and is
cleared afterwards. It is never stored on the request state, logged or cached.

    from fastapi import FastAPI
    from platform_models.asgi import ForwardedTokenMiddleware

    app = FastAPI()
    app.add_middleware(ForwardedTokenMiddleware)

This is a pure ASGI middleware (not Starlette's ``BaseHTTPMiddleware``), so
context variables propagate correctly into endpoint code and streaming bodies.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any

from platform_models.auth import FORWARDED_TOKEN_HEADER, forwarded_user_token

Scope = MutableMapping[str, Any]
ASGIApp = Callable[[Scope, Callable[..., Awaitable[Any]], Callable[..., Awaitable[Any]]], Awaitable[None]]


class ForwardedTokenMiddleware:
    def __init__(self, app: ASGIApp, header: str = FORWARDED_TOKEN_HEADER) -> None:
        self.app = app
        self._header = header.lower().encode("latin-1")

    async def __call__(self, scope: Scope, receive: Any, send: Any) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        token = None
        for name, value in scope.get("headers", ()):
            if name.lower() == self._header:
                token = value.decode("latin-1").strip() or None
                break
        with forwarded_user_token(token):
            await self.app(scope, receive, send)
