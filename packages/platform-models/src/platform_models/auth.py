"""Credentials for the AI Gateway.

Two identities, matching Databricks Apps terminology:

* **user** (on-behalf-of-user): each request uses the signed-in user's
  downscoped token, forwarded by Databricks Apps in the
  ``x-forwarded-access-token`` header. Unity Catalog permissions, per-user
  rate limits and usage attribution all apply to the real user. The token is
  short-lived and per-request: it is held in a ``ContextVar`` for the duration
  of one request and never stored, cached or logged.
* **app**: the app's own service principal, via Databricks SDK unified auth.
  For background jobs and other work with no user in the loop.

How the token reaches the wire
------------------------------
The bearer token is attached by an ``httpx2.Auth`` hook on the HTTP clients,
*not* through ``ChatOpenAI(api_key=callable)``. For async calls
langchain-openai runs a sync key callable via ``loop.run_in_executor``, which
does **not** propagate context variables, so a per-request user token would be
invisible there. The auth hook runs inside the caller's own task/thread, so
the identity of the current request is always the one sent.

App identity via the SDK (resolved in this order by the SDK itself):
  * PAT                      DATABRICKS_HOST + DATABRICKS_TOKEN
  * OAuth M2M (service principal)  DATABRICKS_CLIENT_ID + DATABRICKS_CLIENT_SECRET
  * Azure service principal / managed identity  ARM_* / AZURE_* variables
  * Databricks CLI profile   DATABRICKS_CONFIG_PROFILE / ~/.databrickscfg
  * Notebook / Databricks Apps / Model Serving runtime credentials
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import threading
from collections.abc import AsyncGenerator, Generator, Iterator
from contextvars import ContextVar
from typing import TYPE_CHECKING, Protocol, runtime_checkable

import httpx2

from platform_models.errors import ModelFactoryError

logger = logging.getLogger(__name__)

FORWARDED_TOKEN_HEADER = "x-forwarded-access-token"

_forwarded_token: ContextVar[str | None] = ContextVar("model_factory_forwarded_token", default=None)

if TYPE_CHECKING:
    from databricks.sdk.core import Config


class AuthError(ModelFactoryError):
    """Credentials could not be obtained."""


class MissingUserTokenError(AuthError):
    """A model was called in user mode outside a request carrying a forwarded token.

    Raised before any network call. It never falls back to the app identity
    inside Databricks Apps, because silently switching identity would bypass
    the user's permissions.
    """


# ─────────────────────────────────────────────────── request-scoped user token

@contextlib.contextmanager
def forwarded_user_token(token: str | None) -> Iterator[None]:
    """Make ``token`` the current request's user token for the enclosed block.

    ``ForwardedTokenMiddleware`` does this for ASGI apps. Use it directly in
    other frameworks or when bridging from MLflow AgentServer::

        with forwarded_user_token(request.headers.get("x-forwarded-access-token")):
            return agent.invoke(...)
    """
    reset = _forwarded_token.set(token or None)
    try:
        yield
    finally:
        _forwarded_token.reset(reset)


def current_user_token() -> str | None:
    return _forwarded_token.get()


def running_in_databricks_app() -> bool:
    """True inside a Databricks Apps container (the runtime sets these variables)."""
    return bool(os.environ.get("DATABRICKS_APP_NAME") or os.environ.get("DATABRICKS_APP_PORT"))


@runtime_checkable
class TokenProvider(Protocol):
    """Anything that can produce a current bearer token and a workspace host."""

    def __call__(self) -> str: ...

    @property
    def host(self) -> str | None: ...

    blocking: bool
    """True if ``__call__`` may do network I/O (e.g. OAuth refresh). Async
    callers then run it in a worker thread so the event loop isn't blocked."""


class DatabricksSdkTokenProvider:
    """Bearer tokens from Databricks SDK unified auth.

    The SDK ``Config`` is created lazily and once; ``authenticate()`` returns
    fresh headers, refreshing OAuth tokens internally when they near expiry.
    Thread-safe: concurrent agent runs share one provider.
    """

    blocking = True

    def __init__(self, *, host: str | None = None, profile: str | None = None) -> None:
        self._host_hint = host
        self._profile = profile
        self._config: Config | None = None
        self._lock = threading.Lock()

    def _get_config(self) -> Config:
        if self._config is None:
            with self._lock:
                if self._config is None:
                    from databricks.sdk.core import Config

                    try:
                        self._config = Config(host=self._host_hint, profile=self._profile)
                    except Exception as exc:  # SDK raises ValueError on bad/missing config
                        raise AuthError(f"Databricks auth could not be configured: {exc}") from exc
        return self._config

    @property
    def host(self) -> str | None:
        host = self._get_config().host
        return host.rstrip("/") if host else None

    def __call__(self) -> str:
        try:
            headers = self._get_config().authenticate()
        except AuthError:
            raise
        except Exception as exc:
            raise AuthError(f"failed to obtain Databricks token: {exc}") from exc
        value = headers.get("Authorization", "")
        scheme, _, token = value.partition(" ")
        if scheme.lower() != "bearer" or not token:
            raise AuthError(
                "Databricks auth did not produce a bearer token "
                f"(got scheme {scheme or 'none'!r}); the AI Gateway requires bearer auth"
            )
        return token

    def __repr__(self) -> str:  # never leak tokens into logs/traces
        return f"{type(self).__name__}(host={self._host_hint!r}, profile={self._profile!r})"


class StaticTokenProvider:
    """Fixed token. For tests and local scripts only — not for production."""

    blocking = False

    def __init__(self, token: str, host: str | None = None) -> None:
        if not token:
            raise AuthError("StaticTokenProvider requires a non-empty token")
        self._token = token
        self._host = host.rstrip("/") if host else None

    @property
    def host(self) -> str | None:
        return self._host

    def __call__(self) -> str:
        return self._token

    def __repr__(self) -> str:
        return f"{type(self).__name__}(host={self._host!r}, token=***)"


class ForwardedUserTokenProvider:
    """On-behalf-of-user tokens from the current request.

    Args:
        host: Workspace URL. Inside Databricks Apps this comes from the
            ``DATABRICKS_HOST`` the runtime sets.
        local_dev_fallback: Provider used when no forwarded token is present
            and the process is *not* running in Databricks Apps, so the same
            code runs on a laptop with ``databricks auth login``. It is ignored
            inside Databricks Apps: a missing user token there is a bug, and
            it fails closed.
    """

    def __init__(
        self, *, host: str | None = None, local_dev_fallback: TokenProvider | None = None
    ) -> None:
        self._host = (host or os.environ.get("DATABRICKS_HOST") or "").rstrip("/") or None
        self._fallback = local_dev_fallback

    @property
    def host(self) -> str | None:
        if self._host:
            return self._host if self._host.startswith("http") else f"https://{self._host}"
        return self._fallback.host if self._fallback else None

    def _fallback_allowed(self) -> bool:
        return self._fallback is not None and not running_in_databricks_app()

    @property
    def blocking(self) -> bool:  # type: ignore[override]
        # Only the local-dev fallback (Databricks SDK) can block.
        return current_user_token() is None and self._fallback_allowed() and self._fallback.blocking

    def __call__(self) -> str:
        if token := current_user_token():
            return token
        if self._fallback_allowed():
            return self._fallback()
        raise MissingUserTokenError(
            "no forwarded user token for this model call. In user (on-behalf-of) mode "
            "every call must happen inside a request handled by ForwardedTokenMiddleware "
            "(or within `forwarded_user_token(...)`). For background work, use a factory "
            "built with auth mode 'app'."
        )

    def __repr__(self) -> str:
        return f"{type(self).__name__}(host={self._host!r}, local_dev_fallback={self._fallback!r})"


# ─────────────────────────────────────────────────── HTTP-layer auth hook

class GatewayBearerAuth(httpx2.Auth):
    """Sets ``Authorization: Bearer <token>`` on every outgoing gateway request.

    Runs in the caller's task or thread, so context variables (the current
    user's token) are visible in both sync and async code paths.
    """

    def __init__(self, provider: TokenProvider) -> None:
        self._provider = provider

    def auth_flow(self, request: httpx2.Request) -> Generator[httpx2.Request, httpx2.Response, None]:
        request.headers["Authorization"] = f"Bearer {self._provider()}"
        yield request

    async def async_auth_flow(
        self, request: httpx2.Request
    ) -> AsyncGenerator[httpx2.Request, httpx2.Response]:
        if getattr(self._provider, "blocking", False):
            token = await asyncio.to_thread(self._provider)  # to_thread copies contextvars
        else:
            token = self._provider()
        request.headers["Authorization"] = f"Bearer {token}"
        yield request

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self._provider!r})"
