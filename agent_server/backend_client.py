"""The agent's only way to data: the Flask backend's page API, called over loopback as the user.

`GET /api/modules/<module>/dashboard/pages/<page>?plant=...` runs the same grant check, SQL and
10-minute cache as the dashboards, so the agent never sees numbers the user could not see on screen.
"""

from __future__ import annotations

import logging

import httpx

logger = logging.getLogger(__name__)

TOKEN_HEADER = "X-Forwarded-Access-Token"
STILL_LOADING = "The data is still loading on the server. Try again in a minute."


class BackendError(Exception):
    """The backend could not answer. The message is safe to show to the user."""

    code = "backend"


class BackendAuthError(BackendError):
    """The backend refused the user (expired token or no grant). Ends the turn."""

    code = "reauth"


class BackendClient:
    def __init__(self, base_url: str, *, timeout_s: float = 45.0, slow_timeout_s: float = 110.0,
                 transport: httpx.AsyncBaseTransport | None = None):
        self._client = httpx.AsyncClient(base_url=base_url, timeout=timeout_s, transport=transport)
        self._slow_timeout_s = slow_timeout_s

    async def page(self, module_id: str, page_id: str, *, token: str | None, params: dict | None = None,
                   slow: bool = False) -> dict:
        """One page payload. A timeout or 404 comes back as {"available": False, "error": ...}.

        `slow` is for pages that wait on a model call (about a minute when not cached)."""
        headers = {TOKEN_HEADER: token} if token else {}
        query = {k: v for k, v in (params or {}).items() if v not in (None, "")}
        timeout = self._slow_timeout_s if slow else httpx.USE_CLIENT_DEFAULT
        try:
            r = await self._client.get(f"/api/modules/{module_id}/dashboard/pages/{page_id}",
                                       params=query, headers=headers, timeout=timeout)
        except httpx.TimeoutException:
            return {"available": False, "error": STILL_LOADING}
        except httpx.HTTPError as exc:
            logger.warning("Backend unreachable for %s/%s: %s", module_id, page_id, type(exc).__name__)
            raise BackendError("The data service is not reachable right now.") from None
        if r.status_code == 401:
            raise BackendAuthError(_error(r) or "Your session has expired. Reload the page and sign in again.")
        if r.status_code == 404:
            return {"available": False, "error": _error(r) or "Not available for this plant."}
        if r.status_code >= 400:
            raise BackendError(f"The data service answered {r.status_code}.")
        return r.json()

    async def aclose(self) -> None:
        await self._client.aclose()


def _error(r: httpx.Response) -> str | None:
    try:
        body = r.json()
    except ValueError:
        return None
    return body.get("error") if isinstance(body, dict) else None
