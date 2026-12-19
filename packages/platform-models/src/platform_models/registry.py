"""Typed, validated model registry.

The registry is the single source of truth for *which* models exist and *how*
to reach them. Application code never sees Unity Catalog service names; it
asks for a logical alias (``"default"``, ``"fast"``, ``"embeddings"``) and the
registry resolves it.

Everything here is pure data + validation: no network, no credentials.
"""

from __future__ import annotations

import os
import re
from enum import Enum
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from platform_models.errors import RegistryError, UnknownModelError

DEFAULT_REGISTRY_PATH = Path(__file__).with_name("models.yaml")

# Parameters a caller may override per request. Anything that changes *where*
# a request goes or *who* it authenticates as is deliberately excluded.
OVERRIDABLE_PARAMS: frozenset[str] = frozenset(
    {"temperature", "max_tokens", "timeout", "max_retries", "reasoning", "top_p", "stop"}
)


class ModelKind(str, Enum):
    CHAT = "chat"
    EMBEDDINGS = "embeddings"


class WireApi(str, Enum):
    """Which unified AI Gateway API a model is called through."""

    RESPONSES = "responses"  # /ai-gateway/mlflow/v1/responses  (Databricks-recommended)
    CHAT_COMPLETIONS = "chat_completions"  # /ai-gateway/mlflow/v1/chat/completions
    EMBEDDINGS = "embeddings"  # /ai-gateway/mlflow/v1/embeddings


class Capabilities(BaseModel):
    """What the factory must know to build a *correct* request for this model."""

    model_config = ConfigDict(extra="forbid")

    temperature: bool = True
    """False for reasoning models (e.g. GPT-5 family) that reject `temperature`."""

    structured_output_method: Literal["json_schema", "function_calling", "json_mode"] = (
        "function_calling"
    )
    """Default `method` for `with_structured_output()` when the caller passes none.

    `function_calling` is the safe default behind an OpenAI-compatible gateway:
    it only needs tool calling, which every chat model here supports.
    """


ENVIRONMENT_VAR = "MODEL_FACTORY_ENVIRONMENT"


class EnvironmentProfile(BaseModel):
    """Everything that differs between dev / acceptance / prod.

    One profile per environment; one switch (``MODEL_FACTORY_ENVIRONMENT``)
    picks it. Catalog and service-name token always move together, so a
    deployment can never mix dev models with a prod catalog.
    """

    model_config = ConfigDict(extra="forbid")

    catalog: str
    """Unity Catalog catalog holding this environment's model services."""

    service_env: str
    """The ``{env}`` token inside service names (``gw_<service_env>_...``)."""

    host: str | None = None
    """Workspace URL for this environment. When set, the factory refuses to
    start if DATABRICKS_HOST points at a different workspace."""

    gateway_host: str | None = None
    """Optional AI Gateway / MLflow host when it differs from ``host`` (e.g.
    custom workspace domain for CLI auth vs ``dbc-*.cloud.databricks.com``
    for ``/ai-gateway/mlflow/v1``). Used by ``ModelFactory.base_url``."""

    @field_validator("host", "gateway_host")
    @classmethod
    def _normalise_host(cls, v: str | None) -> str | None:
        return _normalise_host(v)


class NamingConvention(BaseModel):
    """Parts of a model service name that are the same in every environment.

    Diggibyte AI Gateway: ``system.ai.{name}`` (e.g. ``system.ai.claude-haiku-4-5``).
    ``schema`` / ``suffix`` remain for YAML compatibility when unused by the template.
    """

    model_config = ConfigDict(extra="forbid")

    template: str = "system.ai.{name}"
    schema_: str = Field(alias="schema")
    suffix: str

    def render(self, name: str, env: EnvironmentProfile) -> str:
        return self.template.format(
            catalog=env.catalog, schema=self.schema_, env=env.service_env, suffix=self.suffix, name=name
        )


def _normalise_host(v: str | None) -> str | None:
    if v is None:
        return None
    v = os.path.expandvars(v).strip()
    if not v or v.startswith("$"):
        return None  # unresolved ${VAR} → fall back to SDK auth
    if not v.startswith("http"):
        v = f"https://{v}"
    return v.rstrip("/")


class ModelSpec(BaseModel):
    """One model entry in the registry."""

    model_config = ConfigDict(extra="forbid")

    id: str
    """Short, stable identifier used in config and logs, e.g. ``claude-sonnet-4-6``."""

    kind: ModelKind
    api: WireApi
    family: Literal["anthropic", "openai", "meta", "google", "databricks", "qwen", "other"]

    service_name: str | None = None
    """Explicit service name for models that don't follow the template. Must
    contain ``{catalog}`` (and may contain ``{env}``) so it still follows the
    active environment, e.g. ``"{catalog}.ai_models.legacy_llama"``."""

    @field_validator("service_name")
    @classmethod
    def _service_name_is_environment_aware(cls, v: str | None) -> str | None:
        if v is not None and "{catalog}" not in v:
            raise ValueError(
                f"service_name {v!r} must contain '{{catalog}}' so it switches with the "
                "environment; a hard-coded catalog would leak across dev/acc/prod"
            )
        return v

    params: dict[str, Any] = Field(default_factory=dict)
    """Default constructor params (temperature, max_tokens, timeout, ...)."""

    capabilities: Capabilities = Field(default_factory=Capabilities)

    profile: dict[str, Any] = Field(default_factory=dict)
    """LangChain ModelProfile data. Databricks service names are unknown to
    models.dev, so without this ``model.profile`` is ``None`` and middleware
    such as summarization and create_agent's structured-output strategy
    selection cannot reason about the model."""

    description: str = ""
    name: str | None = None
    publisher: str | None = None
    release_date: str | None = None
    endpoint_name: str | None = None
    is_active: bool = True
    local_only: bool = False
    local_base_url: str | None = None
    local_model: str | None = None

    @model_validator(mode="after")
    def _kind_matches_api(self) -> ModelSpec:
        if self.local_only and (not self.local_base_url or not self.local_model):
            raise ValueError(
                f"local-only model {self.id!r} requires local_base_url and local_model"
            )
        if (self.kind is ModelKind.EMBEDDINGS) != (self.api is WireApi.EMBEDDINGS):
            raise ValueError(
                f"model {self.id!r}: kind={self.kind.value} is incompatible with api={self.api.value}"
            )
        return self


class GatewayConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    host: str | None = None
    """Workspace URL. ``None`` → taken from Databricks SDK unified auth
    (DATABRICKS_HOST, ~/.databrickscfg profile, or notebook context)."""

    base_path: str = "/ai-gateway/mlflow/v1"
    default_headers: dict[str, str] = Field(default_factory=dict)

    @field_validator("host")
    @classmethod
    def _normalise_host(cls, v: str | None) -> str | None:
        return _normalise_host(v)


AUTH_MODE_VAR = "MODEL_FACTORY_AUTH_MODE"


class AuthConfig(BaseModel):
    """Whose identity model calls run as."""

    model_config = ConfigDict(extra="forbid")

    mode: Literal["user", "app"] = "user"
    """``user``: on-behalf-of the signed-in Databricks Apps user (forwarded token).
    ``app``: the app's service principal. Overridden by ``MODEL_FACTORY_AUTH_MODE``."""

    local_dev_fallback: bool = True
    """In ``user`` mode, outside Databricks Apps only: use your own Databricks
    SDK credentials (e.g. ``databricks auth login``) when no forwarded token is
    present. Never used inside Databricks Apps."""

    @model_validator(mode="after")
    def _env_override(self) -> AuthConfig:
        if value := os.environ.get(AUTH_MODE_VAR):
            if value not in ("user", "app"):
                raise ValueError(f"{AUTH_MODE_VAR} must be 'user' or 'app', got {value!r}")
            object.__setattr__(self, "mode", value)
        return self


class Defaults(BaseModel):
    model_config = ConfigDict(extra="forbid")

    timeout: float = 60.0
    max_retries: int = 3


_ALIAS_RE = re.compile(r"^[a-z][a-z0-9_\-]*$")


class Registry(BaseModel):
    """The full, validated catalog."""

    model_config = ConfigDict(extra="forbid")

    gateway: GatewayConfig = Field(default_factory=GatewayConfig)
    auth: AuthConfig = Field(default_factory=AuthConfig)
    naming: NamingConvention
    environments: dict[str, EnvironmentProfile]
    environment: str
    """Active environment. From ``MODEL_FACTORY_ENVIRONMENT`` if set, else
    ``default_environment`` in the YAML."""
    defaults: Defaults = Field(default_factory=Defaults)
    models: dict[str, ModelSpec]
    aliases: dict[str, str] = Field(default_factory=dict)
    fallbacks: dict[str, list[str]] = Field(default_factory=dict)
    local_chat_alias: str | None = None
    """Outside Databricks Apps, every chat request (except a ``local_only`` model asked for
    by name) uses this alias or model id. ``None`` keeps the requested alias."""

    @model_validator(mode="before")
    @classmethod
    def _inject_ids(cls, data: Any) -> Any:
        if isinstance(data, dict):
            data = dict(data)
            default = data.pop("default_environment", None)
            data.setdefault("environment", os.environ.get(ENVIRONMENT_VAR) or default)
        if isinstance(data, dict) and isinstance(data.get("models"), dict):
            data["models"] = {
                key: {"id": key, **(value or {})} for key, value in data["models"].items()
            }
        return data

    @model_validator(mode="after")
    def _check_references(self) -> Registry:
        problems: list[str] = []
        if self.environment not in self.environments:
            problems.append(
                f"environment {self.environment!r} is not defined; "
                f"choose one of {sorted(self.environments)} (set {ENVIRONMENT_VAR})"
            )
        # Same UC catalog (e.g. system.ai.*) is allowed across workspaces when
        # each environment has a distinct host. Same catalog + same/missing host
        # still fails so env labels cannot silently collide.
        by_catalog: dict[str, list[tuple[str, str | None]]] = {}
        for name, profile in self.environments.items():
            by_catalog.setdefault(profile.catalog, []).append((name, profile.host))
        for catalog, entries in by_catalog.items():
            if len(entries) < 2:
                continue
            hosts = [host for _, host in entries]
            if any(host is None for host in hosts) or len(set(hosts)) != len(hosts):
                problems.append(
                    f"two environments share catalog {catalog!r} without distinct "
                    "hosts; each must have its own catalog, or distinct hosts"
                )
        for alias, target in self.aliases.items():
            if not _ALIAS_RE.match(alias):
                problems.append(f"alias {alias!r} must be lowercase [a-z0-9_-]")
            if alias in self.models:
                problems.append(f"alias {alias!r} shadows a model id")
            if target not in self.models:
                problems.append(f"alias {alias!r} → unknown model {target!r}")
        if self.local_chat_alias is not None:
            local = self.models.get(self.aliases.get(self.local_chat_alias, self.local_chat_alias))
            if local is None:
                problems.append(f"local_chat_alias {self.local_chat_alias!r} is not a known alias or model")
            elif local.kind is not ModelKind.CHAT:
                problems.append(f"local_chat_alias {self.local_chat_alias!r} is not a chat model")
        for key, chain in self.fallbacks.items():
            primary = self.aliases.get(key, key)
            if primary not in self.models:
                problems.append(f"fallbacks key {key!r} is not a known alias or model")
                continue
            primary_kind = self.models[primary].kind
            for target in chain:
                resolved = self.aliases.get(target, target)
                if resolved not in self.models:
                    problems.append(f"fallback {key!r} → unknown model {target!r}")
                elif self.models[resolved].kind is not primary_kind:
                    problems.append(f"fallback {key!r} → {target!r} has a different kind")
                elif resolved == primary:
                    problems.append(f"fallback {key!r} lists its own primary {target!r}")
        if problems:
            raise ValueError("invalid model registry:\n  - " + "\n  - ".join(problems))
        return self

    # ------------------------------------------------------------------ lookup

    def resolve(self, alias_or_id: str) -> ModelSpec:
        model_id = self.aliases.get(alias_or_id, alias_or_id)
        try:
            return self.models[model_id]
        except KeyError:
            known = sorted({*self.aliases, *self.models})
            raise UnknownModelError(
                f"unknown model or alias {alias_or_id!r}; known: {', '.join(known)}"
            ) from None

    @property
    def active_environment(self) -> EnvironmentProfile:
        return self.environments[self.environment]

    def service_name(self, spec: ModelSpec) -> str:
        env = self.active_environment
        if spec.service_name:
            return spec.service_name.format(catalog=env.catalog, env=env.service_env)
        return self.naming.render(spec.id, env)

    def fallback_chain(self, alias_or_id: str) -> list[ModelSpec]:
        primary = self.resolve(alias_or_id)
        chain = self.fallbacks.get(alias_or_id) or self.fallbacks.get(primary.id) or []
        return [self.resolve(target) for target in chain]

    # ----------------------------------------------------------------- loading

    @classmethod
    def from_yaml(
        cls, path: str | os.PathLike[str] | None = None, *, environment: str | None = None
    ) -> Registry:
        """Load from ``path``, ``$MODEL_FACTORY_REGISTRY``, or the bundled file.

        ``environment`` overrides ``$MODEL_FACTORY_ENVIRONMENT`` and the YAML default.
        """
        resolved = Path(path or os.environ.get("MODEL_FACTORY_REGISTRY") or DEFAULT_REGISTRY_PATH)
        try:
            raw = yaml.safe_load(resolved.read_text())
            if environment:
                raw["environment"] = environment
        except FileNotFoundError as exc:
            raise RegistryError(f"registry file not found: {resolved}") from exc
        try:
            return cls.model_validate(raw)
        except ValueError as exc:  # pydantic.ValidationError subclasses ValueError
            raise RegistryError(f"{resolved}: {exc}") from exc
