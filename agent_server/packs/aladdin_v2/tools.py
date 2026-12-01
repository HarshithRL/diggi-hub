"""Aladdin V2 module tools. Read-only; every figure comes from the backend page API as the signed-in user.

Each tool returns (content, artifact): content is the compact JSON the model reads; the artifact holds
the sources and the server-built table the chat shows. `runtime.context` is the turn's AgentContext.
"""

from __future__ import annotations

from typing import Literal

from langchain.tools import ToolRuntime, tool

from agent_server.graph.context import AgentContext
from agent_server.packs.aladdin_v2 import ontology, summarize

MODULE = "aladdin-v2"


def _ctx(runtime: ToolRuntime) -> AgentContext:
    return runtime.context


def resolve_plant(ctx: AgentContext, plant: str | None) -> str:
    p = (plant or "").strip().lower() or ((ctx.page.plant if ctx.page else None) or ontology.DEFAULT_PLANT)
    if p not in ontology.PLANTS:
        raise ValueError(f"Unknown plant {plant!r}. Known plants: {', '.join(ontology.PLANTS)}.")
    return p


async def _page(ctx: AgentContext, page_id: str, plant: str, params: dict | None = None, *, slow=False) -> dict:
    return await ctx.backend.page(MODULE, page_id, token=ctx.token, params={"plant": plant, **(params or {})},
                                  slow=slow)


@tool(response_format="content_and_artifact")
async def get_current_page(runtime: ToolRuntime[AgentContext]) -> tuple[str, dict]:
    """Read the page the user is looking at right now, rebuilt on the server (never the screen's numbers).

    Call this first when the question is about "this", "here", "the page" or what the user sees.
    """
    ctx = _ctx(runtime)
    page = ctx.page
    if page is None:
        return summarize.dumps({"available": False, "error": "The chat did not say which page is open."}), {
            "sources": [], "table": None}
    spec = ontology.PAGES.get(page.page_id) or {}
    plant = resolve_plant(ctx, page.plant)
    if page.ui.get("demo"):
        return summarize.dumps({"available": False, "page": page.page_id, "plant": plant,
                                "error": "This page is showing demo (wireframe) data, because live data did not "
                                         "load or does not exist. Do not use its numbers."}), {"sources": [],
                                                                                              "table": None}
    if not spec.get("server_page"):
        return summarize.dumps({"available": False, "page": page.page_id, "title": spec.get("title"),
                                "error": spec.get("gap")}), {"sources": [], "table": None}
    payload = await _page(ctx, spec["server_page"], plant)
    if page.page_id == "cockpit":
        rng = str(page.ui.get("range") or "year")
        return summarize.cockpit(payload, rng if rng in summarize.RANGES else "year")
    if page.page_id == "blocks":
        return summarize.blocks(payload)
    if page.page_id == "matrix":
        return summarize.matrix(payload)
    sel = page.ui.get("sel")
    return summarize.scrap(payload, str(sel) if sel else None)


@tool(response_format="content_and_artifact")
async def list_plants(runtime: ToolRuntime[AgentContext]) -> tuple[str, dict]:
    """List the plants in the cost module and whether each has live data."""
    rows = [{"id": k, "name": v["name"], "live": v["live"], "product": v["product"]} for k, v in ontology.PLANTS.items()]
    return summarize.dumps({"plants": rows}), {"sources": [], "table": None}


@tool(response_format="content_and_artifact")
async def get_cockpit(runtime: ToolRuntime[AgentContext], plant: str | None = None,
                      period_range: Literal["latest", "3", "year"] = "year") -> tuple[str, dict]:
    """Loss cockpit: monthly variance losses (scrap, other order variances, occupation, miscellaneous, purchase
    price), KPIs, 3-sigma alerts, top 5 losses, raw materials vs target, and ties to the cost blocks.

    Args:
        plant: plant id (delfzijl or kob). Defaults to the plant on screen.
        period_range: "latest" period, last "3" periods, or the whole "year".
    """
    ctx = _ctx(runtime)
    p = resolve_plant(ctx, plant)
    return summarize.cockpit(await _page(ctx, "cockpit", p), period_range)


@tool(response_format="content_and_artifact")
async def get_cost_blocks(runtime: ToolRuntime[AgentContext], plant: str | None = None, block_id: str | None = None) -> tuple[str, dict]:
    """Cost of goods sold split into the 7 workbook cost blocks and the outside lines, with % of COGS and source.
    Give block_id (b1..b7) to list that block's items.

    Args:
        plant: plant id (delfzijl or kob). Defaults to the plant on screen.
        block_id: optional cost block id, b1..b7.
    """
    ctx = _ctx(runtime)
    p = resolve_plant(ctx, plant)
    return summarize.blocks(await _page(ctx, "blocks", p), block_id)


@tool(response_format="content_and_artifact")
async def get_cost_matrix(runtime: ToolRuntime[AgentContext], plant: str | None = None, block_id: str | None = None) -> tuple[str, dict]:
    """Cost-centre matrix: cost by cost type (labour, energy, maintenance, ...) per block, and its tie to the cost
    blocks. Give block_id (b1..b7) for that block's cost-centre rows.

    Args:
        plant: plant id (delfzijl or kob). Defaults to the plant on screen.
        block_id: optional cost block id, b1..b7.
    """
    ctx = _ctx(runtime)
    p = resolve_plant(ctx, plant)
    return summarize.matrix(await _page(ctx, "matrix", p), block_id)


@tool(response_format="content_and_artifact")
async def get_scrap_pareto(runtime: ToolRuntime[AgentContext], plant: str | None = None,
                           level1_code: str | None = None) -> tuple[str, dict]:
    """SFC waste Pareto: waste m² and € by Level 1 reason (or the Level 2 causes under one Level 1 code), waste
    KPIs, the €/m² rate and the reconciliation with SAP and the workbook.

    Args:
        plant: plant id. Defaults to the plant on screen.
        level1_code: optional Level 1 reason code to list its Level 2 causes.
    """
    ctx = _ctx(runtime)
    p = resolve_plant(ctx, plant)
    return summarize.scrap(await _page(ctx, "scrap", p), level1_code)


@tool(response_format="content_and_artifact")
async def get_scrap_comments(runtime: ToolRuntime[AgentContext], level1_code: str, level2_code: str | None = None,
                             plant: str | None = None, limit: int = 15) -> tuple[str, dict]:
    """Operator comments on waste events for one Level 1 reason (optionally one Level 2 cause), most m² first.
    Use them as evidence for causes and innovation ideas.

    Args:
        level1_code: Level 1 reason code (from get_scrap_pareto).
        level2_code: optional Level 2 code.
        plant: plant id. Defaults to the plant on screen.
        limit: number of comments, 1-25.
    """
    ctx = _ctx(runtime)
    p = resolve_plant(ctx, plant)
    params = {"level1": level1_code, "level2": level2_code, "limit": max(1, min(int(limit), 25))}
    return summarize.comments(await _page(ctx, "scrap_comments", p, params))


@tool(response_format="content_and_artifact")
async def get_savings_opportunities(runtime: ToolRuntime[AgentContext], plant: str | None = None,
                                    focus: Literal["categories", "projects"] = "categories") -> tuple[str, dict]:
    """Scrap savings opportunities split into A loss (vs the plant's 2026 target), B loss (vs the best-in-class
    benchmark) and C loss (innovation, no figure), in € per year, with assumptions. Also ranks deterministic
    improvement projects, one per top waste cause, by € per year.

    Args:
        plant: plant id. Defaults to the plant on screen.
        focus: "categories" for the A/B/C split, "projects" to compare and rank projects.
    """
    ctx = _ctx(runtime)
    p = resolve_plant(ctx, plant)
    return summarize.savings(await _page(ctx, "savings", p), focus)


@tool(response_format="content_and_artifact")
async def get_improvement_projects(runtime: ToolRuntime[AgentContext], plant: str | None = None) -> tuple[str, dict]:
    """AI themes and improvement projects grouped from operator comments, each with a first action. Every m² and €
    is computed on the server. Can take up to a minute when not cached.

    Args:
        plant: plant id. Defaults to the plant on screen.
    """
    ctx = _ctx(runtime)
    p = resolve_plant(ctx, plant)
    return summarize.improvement_projects(await _page(ctx, "scrap_ai", p, slow=True))


@tool(response_format="content_and_artifact")
async def explain_term(runtime: ToolRuntime[AgentContext], term: str) -> tuple[str, dict]:
    """Define a cost term, metric or source (for example "conversion cost", "B loss", "PCO rate", "derived").

    Args:
        term: the word or id to explain.
    """
    hit = ontology.explain(term)
    body = hit or {"error": f"No definition for {term!r}.", "known": sorted(ontology.METRICS)}
    return summarize.dumps(body), {"sources": [], "table": None}


TOOLS = (get_current_page, list_plants, get_cockpit, get_cost_blocks, get_cost_matrix, get_scrap_pareto,
         get_scrap_comments, get_savings_opportunities, get_improvement_projects, explain_term)
