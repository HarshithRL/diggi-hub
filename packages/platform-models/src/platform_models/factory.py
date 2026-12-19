"""Public entry point: ``ModelFactory``.

    factory = ModelFactory.from_env()
    model = factory.chat("default")                     # alias
    fast  = factory.chat("fast", temperature=0)         # allowed override
    emb   = factory.embeddings("embeddings")
    agent = create_agent(model, tools, middleware=[factory.fallback_middleware("default")])

Design rules
------------
* Callers speak in aliases; service names never leak into application code.
* Instances are cached per (model, overrides) and safe to share across threads.
  LangChain chat models are immutable config objects; ``bind_tools`` and
  ``with_structured_output`` return new runnables and never mutate the cache.
* Per-call overrides are restricted to ``OVERRIDABLE_PARAMS``. Connection and
  identity settings can never be overridden.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from typing import Any

import openai
from langchain.agents.middleware import ModelFallbackMiddleware
from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel

from platform_models.auth import (
    DatabricksSdkTokenProvider,
    ForwardedUserTokenProvider,
    GatewayBearerAuth,
    StaticTokenProvider,
    running_in_databricks_app,
    TokenProvider,
)
from platform_models.builders import build_chat_model, build_embeddings
from platform_models.errors import ForbiddenOverrideError, ModelFactoryError, ModelKindError
from platform_models.registry import (
    ENVIRONMENT_VAR,
    OVERRIDABLE_PARAMS,
    ModelKind,
    ModelSpec,
    Registry,
)

logger = logging.getLogger(__name__)


_API_KEY_PLACEHOLDER = "set-by-GatewayBearerAuth"


def _with_auth(client: Any, auth: GatewayBearerAuth) -> Any:
    if getattr(client, "_auth", None) is not None and not isinstance(
        client._auth, GatewayBearerAuth
    ):
        logger.warning("replacing existing auth on injected HTTP client with GatewayBearerAuth")
    client.auth = auth
    return client


def _provider_for(registry: Registry, host: str | None) -> TokenProvider:
    # Laptop PAT (matches Databricks playground OpenAI client). Prefer over CLI
    # profile OAuth when DATABRICKS_TOKEN is set — Apps OBO still wins when a
    # forwarded user token is present on the request.
    pat = (os.environ.get("DATABRICKS_TOKEN") or "").strip()
    if pat:
        local: TokenProvider | None = StaticTokenProvider(pat, host=host)
    else:
        local = DatabricksSdkTokenProvider(
            host=host, profile=os.environ.get("DATABRICKS_CONFIG_PROFILE")
        )
    if registry.auth.mode == "app":
        return local
    return ForwardedUserTokenProvider(
        host=host, local_dev_fallback=local if registry.auth.local_dev_fallback else None
    )


def _require_environment_when_host_is_set(*, environment: str | None) -> None:
    """A Databricks App always has DATABRICKS_HOST. Do not silently default to 'dev'.

    Laptop use without DATABRICKS_HOST in the environment still falls through to
    ``default_environment`` in the YAML. An explicit ``environment=`` argument
    (tests, one-off scripts) also skips this check.
    """
    if environment is not None:
        return
    configured = os.environ.get("DATABRICKS_HOST")
    if configured and not os.environ.get(ENVIRONMENT_VAR):
        raise ModelFactoryError(
            f"{ENVIRONMENT_VAR} is not set, but DATABRICKS_HOST={configured}. "
            "A Databricks App cannot default to 'dev'. "
            f"Set {ENVIRONMENT_VAR} to match this workspace (e.g. diggibyte)."
        )


def _check_workspace_matches_environment(registry: Registry) -> str | None:
    """Fail fast if the configured workspace contradicts the chosen environment.

    Guards against e.g. MODEL_FACTORY_ENVIRONMENT=prod while DATABRICKS_HOST
    still points at the dev workspace (or the reverse): the app would start,
    then fail on every call, or worse, call the wrong environment's models.
    """
    expected = registry.active_environment.host
    configured = os.environ.get("DATABRICKS_HOST")
    if expected and configured:
        if configured.rstrip("/").removeprefix("https://") != expected.removeprefix("https://"):
            raise ModelFactoryError(
                f"environment {registry.environment!r} expects workspace {expected}, "
                f"but DATABRICKS_HOST={configured}. Fix MODEL_FACTORY_ENVIRONMENT or DATABRICKS_HOST."
            )
    return expected or registry.gateway.host


class ModelFactory:
    def __init__(
        self,
        registry: Registry,
        token_provider: TokenProvider,
        *,
        http_client: Any | None = None,
        http_async_client: Any | None = None,
    ) -> None:
        """
        Args:
            registry: Validated model catalog.
            token_provider: Supplies bearer tokens (refreshed per request).
            http_client / http_async_client: Optional shared ``httpx2`` clients
                (the transport used by ``openai>=3``). Inject them to set a
                corporate proxy, a custom CA bundle for TLS-inspecting networks,
                or connection-pool limits. One pool is shared by all models.
        """
        self.registry = registry
        self._token_provider = token_provider
        auth = GatewayBearerAuth(token_provider)
        self._http_client = _with_auth(http_client or openai.DefaultHttpxClient(), auth)
        self._http_async_client = _with_auth(
            http_async_client or openai.DefaultAsyncHttpxClient(), auth
        )
        self._cache: dict[tuple[str, str], Any] = {}
        self._lock = threading.Lock()
        self._base_url: str | None = None
        env = registry.active_environment
        logger.info(
            "model factory environment=%s catalog=%s identity=%s",
            registry.environment,
            env.catalog,
            type(token_provider).__name__,
        )

    # ------------------------------------------------------------ construction

    @classmethod
    def from_env(
        cls,
        registry_path: str | None = None,
        *,
        environment: str | None = None,
        auth_mode: str | None = None,
        token_provider: TokenProvider | None = None,
        http_client: Any | None = None,
        http_async_client: Any | None = None,
    ) -> ModelFactory:
        """Production constructor: registry from YAML, auth from Databricks SDK.

        The environment comes from ``environment``, else ``MODEL_FACTORY_ENVIRONMENT``,
        else ``default_environment`` in the YAML. When ``DATABRICKS_HOST`` is set
        (Databricks Apps always set it), ``MODEL_FACTORY_ENVIRONMENT`` is required
        unless ``environment`` is passed explicitly. The identity comes from
        ``auth_mode``, else ``MODEL_FACTORY_AUTH_MODE``, else ``auth.mode``:

        * ``"user"``: on-behalf-of the Databricks Apps user (forwarded token).
        * ``"app"``: the app's service principal (background work).
        """
        _require_environment_when_host_is_set(environment=environment)
        registry = Registry.from_yaml(registry_path, environment=environment)
        if auth_mode:
            registry.auth.mode = auth_mode  # type: ignore[assignment]
        host = _check_workspace_matches_environment(registry)
        provider = token_provider or _provider_for(registry, host)
        return cls(
            registry, provider, http_client=http_client, http_async_client=http_async_client
        )

    # ------------------------------------------------------------------ public

    def chat(self, alias_or_id: str = "default", **overrides: Any) -> BaseChatModel:
        spec = self._resolve(alias_or_id, ModelKind.CHAT)
        local_alias = self.registry.local_chat_alias
        if local_alias and not spec.local_only and not running_in_databricks_app():
            spec = self._resolve(local_alias, ModelKind.CHAT)
        return self._get_or_build(spec, overrides)

    def embeddings(self, alias_or_id: str = "embeddings", **overrides: Any) -> Embeddings:
        spec = self._resolve(alias_or_id, ModelKind.EMBEDDINGS)
        return self._get_or_build(spec, overrides)

    def fallback_middleware(self, alias_or_id: str = "default") -> ModelFallbackMiddleware | None:
        """``ModelFallbackMiddleware`` for the alias's configured fallback chain.

        Returns ``None`` when no fallbacks are configured, so callers can write
        ``middleware=[m for m in (...,) if m]``.
        """
        if not running_in_databricks_app():
            return None
        chain = self.registry.fallback_chain(alias_or_id)
        if not chain:
            return None
        models = [self._get_or_build(spec, {}) for spec in chain]
        return ModelFallbackMiddleware(models[0], *models[1:])

    def describe(self) -> list[dict[str, Any]]:
        """Catalog listing for admin endpoints, startup logs and the healthcheck."""
        reverse: dict[str, list[str]] = {}
        for alias, target in self.registry.aliases.items():
            reverse.setdefault(target, []).append(alias)
        return [
            {
                "environment": self.registry.environment,
                "id": spec.id,
                "aliases": sorted(reverse.get(spec.id, [])),
                "kind": spec.kind.value,
                "api": spec.api.value,
                "family": spec.family,
                "description": spec.description,
                "service_name": self.registry.service_name(spec),
                "fallbacks": [s.id for s in self.registry.fallback_chain(spec.id)],
            }
            for spec in self.registry.models.values()
        ]

    @property
    def base_url(self) -> str:
        if self._base_url is None:
            env = self.registry.active_environment
            host = (
                env.gateway_host
                or env.host
                or self.registry.gateway.host
                or self._token_provider.host
            )
            if not host:
                raise ModelFactoryError(
                    "workspace host unknown: set DATABRICKS_HOST, gateway.host / "
                    "environments.*.gateway_host in the registry, or configure a "
                    "Databricks CLI profile"
                )
            self._base_url = host.rstrip("/") + self.registry.gateway.base_path
        return self._base_url

    def clear_cache(self) -> None:
        with self._lock:
            self._cache.clear()

    # ---------------------------------------------------------------- internal

    def _resolve(self, alias_or_id: str, kind: ModelKind) -> ModelSpec:
        spec = self.registry.resolve(alias_or_id)
        if spec.kind is not kind:
            raise ModelKindError(
                f"{alias_or_id!r} resolves to {spec.id!r}, a {spec.kind.value} model; "
                f"use factory.{'chat' if spec.kind is ModelKind.CHAT else 'embeddings'}()"
            )
        return spec

    def _get_or_build(self, spec: ModelSpec, overrides: dict[str, Any]) -> Any:
        forbidden = set(overrides) - OVERRIDABLE_PARAMS
        if forbidden:
            raise ForbiddenOverrideError(
                f"cannot override {sorted(forbidden)} for {spec.id!r}; "
                f"allowed: {sorted(OVERRIDABLE_PARAMS)}"
            )
        key = (spec.id, json.dumps(overrides, sort_keys=True, default=str))
        if (cached := self._cache.get(key)) is not None:
            return cached
        with self._lock:
            if (cached := self._cache.get(key)) is not None:
                return cached
            instance = self._build(spec, overrides)
            self._cache[key] = instance
            logger.info("built model %s (%s) overrides=%s", spec.id, spec.api.value, overrides)
            return instance

    def _build(self, spec: ModelSpec, overrides: dict[str, Any]) -> Any:
        params = {
            "timeout": self.registry.defaults.timeout,
            "max_retries": self.registry.defaults.max_retries,
            **spec.params,
            **overrides,
        }
        if spec.local_only and running_in_databricks_app():
            raise ModelFactoryError(
                f"model {spec.id!r} is local-only and cannot be used inside a Databricks App"
            )
        common = {
            "service_name": spec.local_model if spec.local_only else self.registry.service_name(spec),
            "base_url": spec.local_base_url if spec.local_only else self.base_url,
            # Auth is applied by GatewayBearerAuth on the HTTP clients; the SDK
            # requires *some* api_key, and this value is always overwritten.
            "api_key": _API_KEY_PLACEHOLDER,
            "params": params,
            "default_headers": self.registry.gateway.default_headers,
            "http_client": self._http_client,
            "http_async_client": self._http_async_client,
        }
        if spec.kind is ModelKind.CHAT:
            return build_chat_model(spec, **common)
        return build_embeddings(spec, **common)
