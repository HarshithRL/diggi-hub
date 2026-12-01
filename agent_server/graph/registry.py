"""Tool packs: everything module-specific the harness needs, one pack per module.

A pack holds the tools, the domain prompt (ontology), per-page starters and follow-ups, and the step
labels the chat shows while a tool runs. `mcp_servers` is the slot for MCP tools (for example a
Databricks managed MCP server); it is empty in v1.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Literal, Mapping


@dataclass(frozen=True)
class McpServerSpec:
    name: str
    url_env: str  # env var holding the server URL
    auth: Literal["user", "app"] = "user"


@dataclass(frozen=True)
class PageSpec:
    title: str
    starters: tuple[str, ...] = ()
    followups: tuple[str, ...] = ()


@dataclass(frozen=True)
class ToolPack:
    module_id: str
    tools: tuple
    pages: Mapping[str, PageSpec]
    domain_prompt: Callable[[str | None], str]  # page_id -> ontology + answer rules for that page
    step_label: Callable[[str, dict, str | None], str]  # (tool name, args, default plant) -> label
    mcp_servers: tuple[McpServerSpec, ...] = field(default=())

    def followups(self, page_id: str | None) -> list[str]:
        spec = self.pages.get(page_id or "")
        return list(spec.followups) if spec else []


def get_pack(module_id: str) -> ToolPack | None:
    """The module's pack, or None when the module has no agent (it keeps the demo chat)."""
    if module_id == "aladdin-v2":
        from agent_server.packs.aladdin_v2.pack import ALADDIN_V2_PACK

        return ALADDIN_V2_PACK
    return None
