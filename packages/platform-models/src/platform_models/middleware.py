"""Runtime model selection for ``create_agent``.

This replaces ``init_chat_model(configurable_fields=...)``. The selector can
only return an *alias*, and every alias resolves through the registry. So a
request can choose between approved models but can never point the agent at
an arbitrary base_url or credential.

    from platform_models import ModelFactory, ModelSelectionMiddleware

    factory = ModelFactory.from_env()
    agent = create_agent(
        factory.chat("default"),
        tools,
        middleware=[
            ModelSelectionMiddleware(factory),          # per-request alias
            factory.fallback_middleware("default"),     # resilience
        ],
        context_schema=AppContext,                      # has `model_alias: str | None`
    )
    agent.invoke({"messages": [...]}, context=AppContext(model_alias="fast"))
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable, Collection
from typing import TYPE_CHECKING

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse

if TYPE_CHECKING:
    from platform_models.factory import ModelFactory

logger = logging.getLogger(__name__)

AliasSelector = Callable[[ModelRequest], "str | None"]


def context_alias_selector(field: str = "model_alias") -> AliasSelector:
    """Read the alias from ``runtime.context.<field>`` (dataclass, pydantic or dict)."""

    def select(request: ModelRequest) -> str | None:
        context = getattr(request.runtime, "context", None)
        if context is None:
            return None
        if isinstance(context, dict):
            return context.get(field)
        return getattr(context, field, None)

    return select


class ModelSelectionMiddleware(AgentMiddleware):
    """Swap the agent's model per call, based on an alias chosen by ``selector``.

    Args:
        factory: The model factory that resolves aliases.
        selector: Returns an alias, or ``None`` to keep the agent's default model.
            Defaults to reading ``runtime.context.model_alias``.
        allowed: Optional allow-list of aliases this agent may use. Anything
            else is rejected (logged, default model kept). Use it when the alias
            can come from end-user input.
    """

    def __init__(
        self,
        factory: ModelFactory,
        selector: AliasSelector | None = None,
        *,
        allowed: Collection[str] | None = None,
    ) -> None:
        super().__init__()
        self._factory = factory
        self._selector = selector or context_alias_selector()
        self._allowed = frozenset(allowed) if allowed is not None else None

    def _select(self, request: ModelRequest) -> ModelRequest:
        alias = self._selector(request)
        if not alias:
            return request
        if self._allowed is not None and alias not in self._allowed:
            logger.warning("model alias %r not allowed for this agent; keeping default", alias)
            return request
        return request.override(model=self._factory.chat(alias))

    def wrap_model_call(
        self, request: ModelRequest, handler: Callable[[ModelRequest], ModelResponse]
    ) -> ModelResponse:
        return handler(self._select(request))

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        return await handler(self._select(request))


__all__ = ["ModelSelectionMiddleware", "context_alias_selector"]
