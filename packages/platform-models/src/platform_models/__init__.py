"""Enterprise model factory for LangChain agents over Databricks Unity AI Gateway."""

from platform_models.asgi import ForwardedTokenMiddleware
from platform_models.auth import (
    AuthError,
    DatabricksSdkTokenProvider,
    ForwardedUserTokenProvider,
    MissingUserTokenError,
    StaticTokenProvider,
    TokenProvider,
    current_user_token,
    forwarded_user_token,
)
from platform_models.builders import GatewayChatOpenAI
from platform_models.errors import (
    ForbiddenOverrideError,
    ModelFactoryError,
    ModelKindError,
    RegistryError,
    UnknownModelError,
)
from platform_models.factory import ModelFactory
from platform_models.middleware import ModelSelectionMiddleware, context_alias_selector
from platform_models.registry import ModelKind, ModelSpec, Registry, WireApi

__all__ = [
    "AuthError",
    "DatabricksSdkTokenProvider",
    "ForwardedTokenMiddleware",
    "ForwardedUserTokenProvider",
    "MissingUserTokenError",
    "current_user_token",
    "forwarded_user_token",
    "ForbiddenOverrideError",
    "GatewayChatOpenAI",
    "ModelFactory",
    "ModelFactoryError",
    "ModelKind",
    "ModelKindError",
    "ModelSelectionMiddleware",
    "ModelSpec",
    "Registry",
    "RegistryError",
    "StaticTokenProvider",
    "TokenProvider",
    "UnknownModelError",
    "WireApi",
    "context_alias_selector",
]
