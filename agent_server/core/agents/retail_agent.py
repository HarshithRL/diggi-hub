"""Retail harness agents: page support + main expert (tools + skills)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph.state import CompiledStateGraph
from platform_models import ModelFactory, ModelSelectionMiddleware

from agent_server.core.agents.aladdin_agent import get_model_factory
from agent_server.core.config.loader import load_retail_config
from agent_server.core.harness.retail.middleware import RetailBriefMiddleware
from agent_server.core.harness.retail.tools import build_main_tools

_retail_page: CompiledStateGraph | None = None
_retail_main: CompiledStateGraph | None = None
_retail_checkpointer: MemorySaver | None = None

HARNESS_AGENTS_MD = (
    Path(__file__).resolve().parents[1] / "harness" / "retail" / "AGENTS.md"
)

# Side-effect tools that must pause for human review before running.
HITL_INTERRUPT_ON: dict[str, Any] = {
    "emit_artifact": {
        "allowed_decisions": ["approve", "edit", "reject"],
        "description": "Publishing an artifact to the chat requires approval.",
    },
}


@dataclass
class RetailContext:
    """Per-turn context for model selection + brief injection."""

    model_alias: str | None = None
    mode: str = "main"  # "page" | "main"
    role: str = "exec"
    page_brief: dict[str, Any] = field(default_factory=dict)


def _agent_cfg(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = cfg or load_retail_config()
    return cfg.get("agent") or {}


def _load_system_prompt() -> str:
    if HARNESS_AGENTS_MD.is_file():
        return HARNESS_AGENTS_MD.read_text(encoding="utf-8").strip()
    # Fallback if harness file is missing.
    return (
        "You are Diggibyte Assistant for Northvale Retain AI. "
        "Answer clearly. Scores are estimates on synthetic data."
    )


def get_retail_checkpointer() -> MemorySaver:
    """Shared in-memory checkpointer for Retail main agent HITL resumes."""
    global _retail_checkpointer
    if _retail_checkpointer is None:
        _retail_checkpointer = MemorySaver()
    return _retail_checkpointer


def _middleware(
    factory: ModelFactory,
    agent_cfg: dict[str, Any],
    *,
    hitl: bool = False,
) -> list[Any]:
    model_alias = agent_cfg.get("model_alias", "default")
    allowed = agent_cfg.get("allowed_aliases") or [
        "default",
        "haiku",
        "fast",
        "reasoning",
        "small",
    ]
    parts: list[Any] = [
        RetailBriefMiddleware(),
        ModelSelectionMiddleware(factory, allowed=allowed),
        factory.fallback_middleware(model_alias),
    ]
    if hitl:
        parts.append(
            HumanInTheLoopMiddleware(
                interrupt_on=HITL_INTERRUPT_ON,
                description_prefix="Tool execution pending approval",
            )
        )
    return [m for m in parts if m is not None]


def build_retail_page_agent(
    cfg: dict[str, Any] | None = None,
    *,
    factory: ModelFactory | None = None,
    checkpointer: MemorySaver | None = None,
) -> CompiledStateGraph:
    """Page dock agent: read + emit tools; HITL on emit_artifact.

    Prefer ``haiku`` (fast Claude) for the dock — ``small`` maps to gpt-oss-20b,
    which is not available on every workspace AI Gateway.
    """
    cfg = cfg or load_retail_config()
    agent_cfg = dict(_agent_cfg(cfg))
    page_alias = "haiku"
    agent_cfg["model_alias"] = page_alias
    model_factory = factory or get_model_factory()
    model = model_factory.chat(page_alias)
    return create_agent(
        model,
        tools=build_main_tools(),
        system_prompt=_load_system_prompt(),
        middleware=_middleware(model_factory, agent_cfg, hitl=True),
        context_schema=RetailContext,
        checkpointer=checkpointer or get_retail_checkpointer(),
        name="retail_page",
    )


def build_retail_main_agent(
    cfg: dict[str, Any] | None = None,
    *,
    factory: ModelFactory | None = None,
    checkpointer: MemorySaver | None = None,
) -> CompiledStateGraph:
    """Full Assistant: tools + skills via load_skill; HITL on write tools."""
    cfg = cfg or load_retail_config()
    agent_cfg = _agent_cfg(cfg)
    model_alias = agent_cfg.get("model_alias", "default")
    model_factory = factory or get_model_factory()
    model = model_factory.chat(model_alias)
    tools = build_main_tools()
    return create_agent(
        model,
        tools=tools,
        system_prompt=_load_system_prompt(),
        middleware=_middleware(model_factory, agent_cfg, hitl=True),
        context_schema=RetailContext,
        checkpointer=checkpointer or get_retail_checkpointer(),
        name=agent_cfg.get("name", "retail"),
    )


# Back-compat alias used by older imports / graph eager build.
def build_retail_chat_agent(
    cfg: dict[str, Any] | None = None,
    *,
    factory: ModelFactory | None = None,
) -> CompiledStateGraph:
    return build_retail_main_agent(cfg, factory=factory)


def get_retail_page_agent() -> CompiledStateGraph:
    global _retail_page
    if _retail_page is None:
        _retail_page = build_retail_page_agent(
            factory=get_model_factory(),
            checkpointer=get_retail_checkpointer(),
        )
    return _retail_page


def get_retail_main_agent() -> CompiledStateGraph:
    global _retail_main
    if _retail_main is None:
        _retail_main = build_retail_main_agent(
            factory=get_model_factory(),
            checkpointer=get_retail_checkpointer(),
        )
    return _retail_main


def get_retail_chat_agent() -> CompiledStateGraph:
    """Cached main Retail agent (legacy name)."""
    return get_retail_main_agent()


def allowed_aliases(cfg: dict[str, Any] | None = None) -> list[str]:
    agent_cfg = _agent_cfg(cfg)
    return list(
        agent_cfg.get("allowed_aliases")
        or ["default", "haiku", "fast", "reasoning", "small"]
    )
