"""Build one compiled LangGraph agent per tool pack with LangChain's create_agent."""

from __future__ import annotations

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware, ToolCallLimitMiddleware

from agent_server.graph.context import AgentContext
from agent_server.graph.middleware import PatchDanglingToolCalls, SafeToolErrors
from agent_server.graph.prompt import pack_prompt
from agent_server.graph.registry import ToolPack

# Aliases a request may ask for (platform-models registry); anything else keeps the default model.
ALLOWED_ALIASES = frozenset({"default", "haiku", "fast", "reasoning", "small"})


def build_agent(pack: ToolPack, *, model, checkpointer, factory=None):
    """`factory` is a platform_models.ModelFactory; without it (tests) the model is used as given."""
    middleware = []
    if factory is not None:
        from platform_models import ModelSelectionMiddleware

        middleware.append(ModelSelectionMiddleware(factory, allowed=ALLOWED_ALIASES))
        fallback = factory.fallback_middleware("default")
        if fallback is not None:
            middleware.append(fallback)
    middleware += [
        pack_prompt(pack),
        PatchDanglingToolCalls(),
        ModelCallLimitMiddleware(run_limit=8, exit_behavior="end"),
        ToolCallLimitMiddleware(run_limit=12, exit_behavior="continue"),
        SafeToolErrors(),
    ]
    return create_agent(model, tools=list(pack.tools), middleware=middleware, context_schema=AgentContext,
                        checkpointer=checkpointer, name=f"{pack.module_id}_assistant")
