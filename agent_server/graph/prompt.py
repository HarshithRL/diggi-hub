"""System prompt, rebuilt for every model call: rules + the pack's domain (ontology) + where the user is."""

from __future__ import annotations

from langchain.agents.middleware import ModelRequest, dynamic_prompt

from agent_server.graph.context import PageSnapshot

BASE_RULES = """\
You are the Etex AI assistant inside the {module} module of the Etex hub. You help plant controllers and
managers understand costs and losses and decide what to improve.

Rules:
- Read-only: you read data with your tools; you never change anything.
- Every €, m², %, count or z-score you state must come from a tool result in this conversation. Do not estimate,
  invent or extrapolate figures, and do no arithmetic the tools did not do. When a figure is missing, say so.
- Say where the figures come from once per section, briefly (for example "live SFC data" or "2026 target
  sheet"), not after every number. Say plainly when data is workbook-only, a gap, or demo.
- When the question is about "this", "here" or the page on screen, call get_current_page first. Otherwise default
  to the plant on screen.
- Lead with the answer, then short supporting points. Write plain paragraphs and "- " bullets only; start a section
  with a bold label like "**A loss (vs target):**". No headings, no markdown tables: the chat shows the server's
  table under your answer.
- Write money like the tools' figures, rounded for reading (for example €423.1k or €1.25M)."""


def render_page(page: PageSnapshot | None, titles: dict[str, str] | None = None) -> str:
    if page is None:
        return "## Where the user is\nThe chat did not say which page is open."
    title = (titles or {}).get(page.page_id) or page.title or page.page_id
    lines = ["## Where the user is",
             f"Page: {title} ({page.page_id}), path {page.path}. Plant on screen: {page.plant or 'default'}."]
    if page.ui:
        lines.append("Page filters: " + ", ".join(f"{k}={v}" for k, v in page.ui.items()))
    if page.ui.get("demo"):
        lines.append("This page is showing demo (wireframe) data, not plant data. Never use its numbers.")
    if page.visible:
        lines.append("As displayed on screen, unverified (confirm with a tool before using): "
                     + ", ".join(f"{k}={v}" for k, v in page.visible.items()))
    return "\n".join(lines)


def system_prompt(pack, page: PageSnapshot | None) -> str:
    titles = {k: v.title for k, v in pack.pages.items()}
    return "\n\n".join([BASE_RULES.format(module=pack.module_id),
                        pack.domain_prompt(page.page_id if page else None),
                        render_page(page, titles)])


def pack_prompt(pack):
    """dynamic_prompt middleware for a pack (works on the sync and async paths)."""

    @dynamic_prompt
    def assistant_prompt(request: ModelRequest) -> str:
        return system_prompt(pack, request.runtime.context.page)

    return assistant_prompt
