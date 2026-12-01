"""The Aladdin V2 module's tool pack: tools, ontology prompt, per-page starters and follow-ups, step labels.

Starters mirror the chat dock's PAGES (frontend/src/pages/modules/aladdin-v2/assistant/ChatDock.jsx).
"""

from __future__ import annotations

from agent_server.graph.registry import PageSpec, ToolPack
from agent_server.packs.aladdin_v2 import ontology
from agent_server.packs.aladdin_v2.tools import TOOLS

SAVINGS_Q = "What are the A, B and C savings opportunities for scrap?"
PROJECT_Q = "Which scrap project should we do first?"

PAGES = {
    "cockpit": PageSpec("Cockpit",
                        starters=("Why is December's occupation variance so high?", SAVINGS_Q, PROJECT_Q),
                        followups=("Which losses grew the most?", SAVINGS_Q, PROJECT_Q)),
    "blocks": PageSpec("Cost blocks", starters=("Which cost centres drive it?", "Where does scrap cost sit?"),
                       followups=("Break down the largest block", SAVINGS_Q)),
    "matrix": PageSpec("Matrix", starters=("Which cost centres drive it?",),
                       followups=("Which cost type is largest?", "Does the matrix tie to the cost blocks?")),
    "scrap": PageSpec("Scrap", starters=(SAVINGS_Q, PROJECT_Q, "Where does scrap cost sit?"),
                      followups=(PROJECT_Q, "What do operators say about the top cause?", SAVINGS_Q)),
    "downtime": PageSpec("Downtime", starters=("What can you answer here?",),
                         followups=(SAVINGS_Q,)),
    "data": PageSpec("Data", starters=("What can you answer here?",), followups=(SAVINGS_Q,)),
}

_LABELS = {
    "get_current_page": "Reading the page you are on",
    "list_plants": "Listing plants",
    "get_cockpit": "Reading the cockpit for {plant}",
    "get_cost_blocks": "Reading cost blocks for {plant}",
    "get_cost_matrix": "Reading the cost-centre matrix for {plant}",
    "get_scrap_pareto": "Ranking scrap causes for {plant}",
    "get_scrap_comments": "Reading operator comments for {plant}",
    "get_savings_opportunities": "Splitting scrap losses into A, B and C for {plant}",
    "get_improvement_projects": "Grouping operator comments into projects (up to a minute)",
    "explain_term": "Looking up a definition",
}


def step_label(name: str, args: dict, default_plant: str | None) -> str:
    pid = (args or {}).get("plant") or default_plant or ontology.DEFAULT_PLANT
    plant = ontology.PLANTS.get(str(pid).lower(), {}).get("name", str(pid))
    if name == "get_savings_opportunities" and (args or {}).get("focus") == "projects":
        return f"Ranking improvement projects for {plant}"
    return _LABELS.get(name, f"Running {name}").format(plant=plant)


ALADDIN_V2_PACK = ToolPack(
    module_id="aladdin-v2",
    tools=TOOLS,
    pages=PAGES,
    domain_prompt=ontology.prompt_section,
    step_label=step_label,
)
