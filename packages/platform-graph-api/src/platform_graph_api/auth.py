"""Auth for Microsoft Graph (M2M app-only + U2M placeholder).

The package never reads requests for tokens; caller supplies values or a provider.
`acquire_token()` must return a bearer token string. No secrets appear in repr,
logs or exception messages (only short error codes).
"""

from __future__ import annotations

import os

try:
    import msal
except ImportError:  # boundary allows; tests use fake
    msal = None

from .errors import GraphAuthError


GRAPH_TENANT_ENV = "GRAPH_TENANT_ID"
GRAPH_CLIENT_ENV = "GRAPH_CLIENT_ID"
GRAPH_SECRET_ENV = "GRAPH_CLIENT_SECRET"
GRAPH_USER_TOKEN_ENV = "SSO_USER_ACCESS_TOKEN"


class GraphTokenProvider:
    """Token provider for Graph calls. Any object with acquire_token() -> str works."""

    def __init__(
        self,
        tenant_id: str | None = None,
        client_id: str | None = None,
        client_secret: str | None = None,
        user_token: str | None = None,
    ):
        self._tenant = tenant_id or os.getenv(GRAPH_TENANT_ENV)
        self._client = client_id or os.getenv(GRAPH_CLIENT_ENV)
        self._secret = client_secret or os.getenv(GRAPH_SECRET_ENV)
        self._user_token = user_token or os.getenv(GRAPH_USER_TOKEN_ENV)
        self._mode = (
            "m2m"
            if (self._client and self._secret)
            else ("u2m" if self._user_token else None)
        )
        if not self._mode:
            raise GraphAuthError(
                "missing Graph credentials (set GRAPH_* env or pass to provider)"
            )

    @classmethod
    def from_env(cls) -> GraphTokenProvider:
        """Build provider from GRAPH_TENANT_ID / GRAPH_CLIENT_ID / GRAPH_CLIENT_SECRET."""
        return cls()

    @classmethod
    def from_m2m(
        cls,
        *,
        tenant_id: str,
        client_id: str,
        client_secret: str,
    ) -> GraphTokenProvider:
        """Build M2M provider from already-resolved credentials (never log these)."""
        return cls(tenant_id=tenant_id, client_id=client_id, client_secret=client_secret)

    def acquire_token(self) -> str:
        """Return bearer token. Raises GraphAuthError on failure (safe message only)."""
        if self._mode == "u2m" and self._user_token:
            return self._user_token
        if self._mode == "m2m" and msal is not None:
            try:
                app = msal.ConfidentialClientApplication(
                    self._client,
                    authority=f"https://login.microsoftonline.com/{self._tenant}",
                    client_credential=self._secret,
                )
                result = app.acquire_token_for_client(
                    scopes=["https://graph.microsoft.com/.default"]
                )
                if "access_token" in result:
                    return result["access_token"]
                err = result.get("error", "unknown")
                raise GraphAuthError(f"token acquire failed: {err}")
            except GraphAuthError:
                raise
            except Exception as exc:  # noqa: BLE001
                raise GraphAuthError(f"token acquire failed: {type(exc).__name__}") from None
        raise GraphAuthError("no valid token mode configured")

    def __repr__(self) -> str:
        mode = self._mode or "unconfigured"
        return f"GraphTokenProvider(mode={mode})"  # never includes secrets
