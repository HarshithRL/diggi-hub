"""Aladdin node: LangChain ``create_agent`` driven by ``aladdin_agent.yml``."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from langchain.agents import create_agent
from langgraph.graph.state import CompiledStateGraph
from platform_models import ModelFactory, ModelSelectionMiddleware

from agent_server.core.config.loader import load_aladdin_config, load_prompt_text

_aladdin: CompiledStateGraph | None = None
_factory: ModelFactory | None = None


@dataclass
class AladdinContext:
    """Per-turn context for ``ModelSelectionMiddleware``."""

    model_alias: str | None = None


def get_model_factory() -> ModelFactory:
    """Shared factory (built once)."""
    global _factory
    if _factory is None:
        cfg = load_aladdin_config()
        auth_mode = (cfg.get("agent") or {}).get("auth_mode", "user")
        _factory = ModelFactory.from_env(auth_mode=auth_mode)
    return _factory


def build_aladdin_agent(
    cfg: dict[str, Any] | None = None,
    *,
    factory: ModelFactory | None = None,
) -> CompiledStateGraph:
    """Build the Aladdin ``create_agent`` graph from YAML config."""
    cfg = cfg or load_aladdin_config()
    agent_cfg = cfg.get("agent") or {}
    model_alias = agent_cfg.get("model_alias", "default")
    allowed = agent_cfg.get("allowed_aliases") or [
        "default",
        "haiku",
        "fast",
        "reasoning",
        "small",
    ]
    tools = list(agent_cfg.get("tools") or [])
    name = agent_cfg.get("name", "aladdin")
    prompt = load_prompt_text(cfg)

    model_factory = factory or get_model_factory()
    model = model_factory.chat(model_alias)

    middleware = [
        m
        for m in (
            ModelSelectionMiddleware(model_factory, allowed=allowed),
            model_factory.fallback_middleware(model_alias),
        )
        if m is not None
    ]

    return create_agent(
        model,
        tools=tools,
        system_prompt=prompt,
        middleware=middleware,
        context_schema=AladdinContext,
        name=name,
    )


def get_aladdin_agent() -> CompiledStateGraph:
    """Cached Aladdin agent (built once per process)."""
    global _aladdin
    if _aladdin is None:
        _aladdin = build_aladdin_agent(factory=get_model_factory())
    return _aladdin


def allowed_aliases(cfg: dict[str, Any] | None = None) -> list[str]:
    cfg = cfg or load_aladdin_config()
    return list(
        (cfg.get("agent") or {}).get("allowed_aliases")
        or ["default", "haiku", "fast", "reasoning", "small"]
    )
