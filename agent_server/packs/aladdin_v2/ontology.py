"""Cost module ontology: the vocabulary the agent reasons with.

What each entity is, how entities connect, how each metric is computed, where each number comes from
(lineage), what each page shows, and what the data cannot answer. Plain constants. Each entry names
the backend line it mirrors (`mirrors`) so drift is reviewable; this package never imports the
backend. `prompt_section(page_id)` renders the parts relevant to a page for the system prompt, and
`explain(term)` backs the explain_term tool.
"""

from __future__ import annotations

PLANTS = {
    "delfzijl": {"name": "Delfzijl (NL)", "live": True, "product": "Plasterboard", "division": "Building Performance",
                 "codes": {"sap_company": "7460", "product_costing_plant": "7461", "sfc_workcenter": "DE01",
                           "sfc_plant": "141"}},
    "kob": {"name": "KOB (BE)", "live": False, "product": "Fiber cement boards", "division": "Fiber Cement",
            "codes": {}},
}
DEFAULT_PLANT = "delfzijl"

SOURCES = {
    "databricks": "Live SQL on synapse-prd.pbi, run as the signed-in user",
    "workbook": "The plant's cost workbook (seed values, the baseline and fallback)",
    "mixed": "Part live, part workbook",
    "derived": "Computed on the server from live and workbook figures",
    "targets": "2026 plant targets (Target CPM Digital.xlsx, PlasterBoard (SFC))",
    "gap": "No source yet; the figure cannot be given",
}

# Copied from the backend so the agent can state them; a backend test checks the copies still match.
# mirrors backend/modules/aladdin_v2/cockpit.py DOWNTIME_GAP
DOWNTIME_GAP = ("No downtime series wired yet. dbx_fact_oee_downtime has no plant 7461 rows. SFC facts are keyed by "
                "work centre (Delfzijl = DE01), not Plant Key, so dbx_fact_sfc_downtime still has to be checked by "
                "DE01; dbx_manufacturing_losses_fact (Plant Key 4801) has monthly SFC T-code hours for 2025.")

ENTITIES = {
    "plant": {"label": "Plant", "desc": "A production site. Delfzijl is live; KOB is workbook-only.",
              "mirrors": "backend/modules/aladdin_v2/plants.py:54-75"},
    "live_scope": {"label": "Live scope", "desc": "Filters that reproduce the plant workbook from synapse-prd.pbi: "
                   "company key, controlling area, currency types (10 company-code, 20 group EUR), product-costing "
                   "plant 7461, fiscal year 2025, variant K4 (months 001-016).",
                   "mirrors": "backend/modules/aladdin_v2/plants.py:25-38"},
    "period": {"label": "Period", "desc": "Product costing / COPA use YYYYPPP (013-016 are special periods P13-P16); "
               "the workbook uses PPP.YYYY; SFC scrap uses YYYY-MM. One fiscal year per plant.",
               "mirrors": "backend/modules/aladdin_v2/cockpit.py:71-74"},
    "cost_block": {"label": "Cost block", "desc": "One of the 7 workbook cost blocks (b1 Raw materials and packaging, "
                   "b2 Gypsum preparation, b3 Production, b4 Additional work, b5 Indirect production charges, "
                   "b6 Logistic charges, b7 Miscellaneous var.) with € and % of COGS.",
                   "mirrors": "backend/modules/aladdin_v2/blocks.py:145-170"},
    "cost_item": {"label": "Cost item", "desc": "A line inside a cost block: a cost centre or material group with €, "
                  "% of COGS, target, variance and the gap to the workbook.",
                  "mirrors": "backend/modules/aladdin_v2/cc_actuals.py:216-288"},
    "outside_line": {"label": "Outside line", "desc": "COGS lines outside the blocks: transport to customers, "
                     "purchase price variance, occupation variance, allocation to inventory, technical claims, "
                     "unreconciled.", "mirrors": "backend/modules/aladdin_v2/blocks.py:67-74"},
    "cost_centre": {"label": "Cost centre", "desc": "SAP cost centre (e.g. 7460610311) with a hierarchy path.",
                    "mirrors": "backend/modules/aladdin_v2/cc_actuals.py:186-199"},
    "cost_element": {"label": "Cost element", "desc": "SAP cost element rolled up to an L3/L2 node (1000E*). "
                     "9010000* are activity credits, 903* assessments.",
                     "mirrors": "backend/modules/aladdin_v2/cc_actuals.py:62-95"},
    "material_group": {"label": "Material group", "desc": "BOM components grouped as synthetic gypsum, recycle "
                       "gypsum, paper, other raw materials, packaging.",
                       "mirrors": "backend/modules/aladdin_v2/finance_live.py:160-190"},
    "matrix_column": {"label": "Matrix column", "desc": "Cost type in the cost-centre matrix: labour, energy, "
                      "maintenance, depreciation and rent, services and fees, materials and consumables, other.",
                      "mirrors": "backend/modules/aladdin_v2/matrix.py:205-226"},
    "loss_series": {"label": "Loss series", "desc": "Monthly variance losses on the cockpit (loss is positive): "
                    "scrap, other order variances, occupation, miscellaneous, purchase price; raw materials vs "
                    "target is shown beside the stack.", "mirrors": "backend/modules/aladdin_v2/cockpit.py:105-125"},
    "alert": {"label": "Alert", "desc": "A loss series point compared with the mean and standard deviation of the "
              "earlier periods (z-score).", "mirrors": "backend/modules/aladdin_v2/cockpit.py:77-90"},
    "waste_reason": {"label": "Waste reason", "desc": "SFC Level 1 / Level 2 reason (key L1/L2) with a family: "
                     "TBS (to be sorted), dry, wet, paper waste.", "mirrors": "backend/modules/aladdin_v2/scrap.py:40-56"},
    "waste_comment": {"label": "Operator comment", "desc": "Free text operators add to SFC waste events, top 400 by m².",
                      "mirrors": "backend/modules/aladdin_v2/scrap.py:110-122"},
    "pco_rate": {"label": "PCO rate", "desc": "Average energy + raw-material cost per gross m² (workbook PCO data ÷ "
                 "gross m²).", "mirrors": "backend/modules/aladdin_v2/scrap.py:156-169"},
    "target": {"label": "Target", "desc": "The plant's 2026 target from the target sheet: BP before/after sorting, "
               "ME, CV, time-loss categories t2-t9, and the cost of 1% scrap / 1% ME / 1 h ME / 1 m² standard board.",
               "mirrors": "backend/modules/aladdin_v2/seed/targets_2026.json"},
    "benchmark": {"label": "Benchmark (best in class)", "desc": "The best 2026 BP-after target among the plants in "
                  "the sheet (lowest scrap target). The sheet has no plant actuals.",
                  "mirrors": "backend/modules/aladdin_v2/savings.py:benchmark"},
    "savings_opportunity": {"label": "Savings opportunity (A/B/C)", "desc": "A loss = against the plant's own target "
                            "(e.g. scrap above 4%). B loss = against the benchmark: below target but above the "
                            "best-in-class plant. C loss = innovation: out-of-the-box ideas with no reference figure.",
                            "mirrors": "backend/modules/aladdin_v2/savings.py"},
    "improvement_project": {"label": "Improvement project", "desc": "A candidate project. Deterministic ones target one "
                            "Level 2 waste cause and are worth its share of the A + B gap; AI ones group operator "
                            "comments into themes with server-computed savings.",
                            "mirrors": "backend/modules/aladdin_v2/savings.py, backend/modules/aladdin_v2/scrap_ai.py:113-145"},
    "reconciliation": {"label": "Reconciliation", "desc": "Ties and checks comparing two sources for one figure "
                       "(workbook vs Databricks, product costing vs COPA).",
                       "mirrors": "backend/modules/aladdin_v2/cockpit.py:132-160"},
    "source": {"label": "Source (lineage)", "desc": "Where a figure comes from: " + ", ".join(SOURCES) + ".",
               "mirrors": "every payload's source fields"},
}

RELATIONSHIPS = [
    "Plant has a live scope (Delfzijl only), one fiscal year of periods, 7 cost blocks, outside lines, a PCO rate "
    "and 2026 targets.",
    "Cost block contains cost items; a cost item maps to cost centres or a material group.",
    "Cost centre rolls up a hierarchy; cost element rolls up to a node; node feeds a matrix column; matrix rows tie "
    "back to cost blocks.",
    "Loss series derive from product-costing order variances and COPA columns; an alert flags a series in a period.",
    "Waste events have a waste reason; waste € = m² × €/m²; themes group operator comments; projects target "
    "waste reasons.",
    "Savings: A = actual vs target, B = min(actual, target) vs benchmark, C = ideas with no figure.",
    "Every figure has a source; reconciliation compares two sources for one figure.",
]

METRICS = {
    "total_cogs": {"label": "Total COGS", "formula": "Σ blocks + Σ outside lines (excluding unreconciled)",
                   "unit": "EUR", "mirrors": "backend/modules/aladdin_v2/finance_live.py:238-246"},
    "manufacturing_cost": {"label": "Manufacturing cost", "formula": "Σ blocks b1-b4", "unit": "EUR",
                           "mirrors": "backend/modules/aladdin_v2/finance_live.py:238-246"},
    "conversion_cost": {"label": "Conversion cost", "formula": "total COGS − block 1 (raw materials and packaging)",
                        "unit": "EUR", "mirrors": "backend/modules/aladdin_v2/cockpit.py:168"},
    "pct_of_cogs": {"label": "% of COGS", "formula": "€ ÷ total COGS × 100", "unit": "%",
                    "mirrors": "backend/modules/aladdin_v2/blocks.py:67-74"},
    "cost_per_m2": {"label": "Cost per gross / good m²", "formula": "manufacturing cost ÷ m²", "unit": "EUR/m²",
                    "mirrors": "backend/modules/aladdin_v2/cockpit.py:241-246"},
    "sorting_loss_pct": {"label": "Sorting loss %", "formula": "(gross − good m²) ÷ gross m² × 100", "unit": "%",
                         "mirrors": "backend/modules/aladdin_v2/cockpit.py:241-246"},
    "raw_variance": {"label": "Raw materials vs target", "formula": "actual (value type 010) − target (030) per "
                     "material group", "unit": "EUR", "mirrors": "backend/modules/aladdin_v2/finance_live.py:160-190"},
    "annualised_loss": {"label": "Annualised loss", "formula": "YTD loss × 12 ÷ periods (≤ 12), shown as % of "
                        "conversion cost", "unit": "EUR", "mirrors": "backend/modules/aladdin_v2/cockpit.py:163-190"},
    "z_score": {"label": "Abnormality (z)", "formula": "z = (value − mean of earlier periods) ÷ their standard "
                "deviation, from the 5th period on; abnormal above mean + 3σ, watch when z > 1.5", "unit": "",
                "mirrors": "backend/modules/aladdin_v2/cockpit.py:77-90"},
    "trend": {"label": "Trend", "formula": "mean of the last 3 periods − mean of the 3 before", "unit": "EUR",
              "mirrors": "backend/modules/aladdin_v2/cockpit.py:219-236"},
    "waste_pct": {"label": "Waste % of gross", "formula": "SFC waste m² ÷ gross m² × 100", "unit": "%",
                  "mirrors": "backend/modules/aladdin_v2/scrap.py:205-209"},
    "waste_eur": {"label": "Waste cost", "formula": "waste m² × €/m²", "unit": "EUR",
                  "mirrors": "backend/modules/aladdin_v2/scrap.py:172-239"},
    "pareto_share": {"label": "Pareto share", "formula": "cause m² ÷ all waste m² × 100, cumulative in rank order",
                     "unit": "%", "mirrors": "backend/modules/aladdin_v2/scrap.py:172-181"},
    "scrap_target_pct": {"label": "Scrap target %", "formula": "1 − BP after sorting target", "unit": "%",
                         "mirrors": "backend/modules/aladdin_v2/savings.py"},
    "a_loss": {"label": "A loss", "formula": "max(0, actual − target scrap %) × gross m² × €/m²", "unit": "EUR/year",
               "mirrors": "backend/modules/aladdin_v2/savings.py:classify"},
    "b_loss": {"label": "B loss", "formula": "max(0, min(actual, target) − benchmark scrap %) × gross m² × €/m²",
               "unit": "EUR/year", "mirrors": "backend/modules/aladdin_v2/savings.py:classify"},
    "project_saving": {"label": "Project saving", "formula": "cause share of waste m² × (A + B gap m²) × €/m²",
                       "unit": "EUR/year", "mirrors": "backend/modules/aladdin_v2/savings.py"},
}

PAGES = {
    "cockpit": {"title": "Cockpit", "server_page": "cockpit", "tool": "get_cockpit",
                "shows": "monthly variance losses, KPIs, 3σ alerts, top 5 losses, raw materials vs target, ties",
                "metrics": ["annualised_loss", "z_score", "trend", "conversion_cost", "raw_variance"]},
    "blocks": {"title": "Cost blocks", "server_page": "blocks", "tool": "get_cost_blocks",
               "shows": "COGS split into 7 workbook blocks and outside lines, items per block, reconciliation",
               "metrics": ["total_cogs", "manufacturing_cost", "pct_of_cogs", "cost_per_m2"]},
    "matrix": {"title": "Matrix", "server_page": "matrix", "tool": "get_cost_matrix",
               "shows": "cost centres by cost type, tie back to cost blocks",
               "metrics": ["total_cogs", "conversion_cost"]},
    "scrap": {"title": "Scrap", "server_page": "scrap", "tool": "get_scrap_pareto",
              "shows": "SFC waste Pareto by Level 1/2 reason, monthly m², waste cost, reconciliation, AI themes",
              "metrics": ["waste_pct", "waste_eur", "pareto_share", "a_loss", "b_loss", "project_saving"]},
    "downtime": {"title": "Downtime", "server_page": None, "tool": None, "gap": DOWNTIME_GAP,
                 "shows": "a wireframe with demo data; there is no live downtime source", "metrics": []},
    "data": {"title": "Data", "server_page": None, "tool": None,
             "gap": "The Data page describes the data architecture; it has no figures.",
             "shows": "the data architecture", "metrics": []},
}

LIMITS = [
    "One fiscal year per plant (Delfzijl: calendar 2025, periods 1-16); there is no period filter.",
    "KOB is workbook-only: no live cockpit, matrix or scrap data, and it is not in the 2026 target sheet.",
    "Downtime and machine efficiency have no live source yet; ME targets are reference values only.",
    "All money is EUR. Product costing vs COPA total manufacturing variance is known not to reconcile.",
    "Each payload lists its own gaps; quote them rather than guessing.",
]

SAVINGS_ANSWER = """\
When the question is about savings, losses against target or benchmark, or A/B/C losses:
call get_savings_opportunities first, then get_scrap_pareto for what drives the gap, and get_scrap_comments for
the top cause when you need evidence for ideas. Answer in this structure, short:
1. Headline: one line with the total quantified opportunity (A + B) per year.
2. **A loss (vs target)**: the figure, actual vs target scrap %, and the top causes driving it.
3. **B loss (vs benchmark)**: the figure and the gap to the best-in-class plant (name it).
4. **C loss (innovation)**: 2-3 out-of-the-box ideas grounded in the causes and operator comments. Say they have
   no € figure.
5. Assumptions and gaps, in one or two bullets (benchmark basis, €/m² basis, no ME actuals).
The table under your answer is built by the server; refer to it instead of repeating every row."""

PROJECT_ANSWER = """\
When the question is which project is better or what to do first:
call get_savings_opportunities with focus="projects", and get_improvement_projects for AI themes (it can take
up to a minute). Pick ONE project using these rules, in order:
1. Highest € per year first.
2. When two are within 20% of each other, prefer A over B over C (A misses the plant's own target).
3. Prefer evidence from live data (source databricks/derived, many events) over workbook-only or AI-only ideas.
4. Say when the top options are close.
Answer in this structure:
1. **Recommended project**: name, category, € / year and m², and why it wins (cite the rules).
2. **Runner-ups**: one line each for the next two; the server table lists them all.
3. **First action**: the AI project's first action when one matches the cause; otherwise "confirm the root cause
   of <cause> with the line team".
4. Assumptions in one bullet."""


def _page(page_id: str | None) -> dict | None:
    return PAGES.get(page_id or "")


def prompt_section(page_id: str | None) -> str:
    """Domain text for the system prompt: entities, metrics and rules relevant to the page."""
    page = _page(page_id)
    metric_ids = set(page["metrics"]) if page else set()
    metric_ids |= {"total_cogs", "conversion_cost", "waste_pct", "a_loss", "b_loss"}
    lines = ["## Cost module ontology",
             "Plants: " + "; ".join(f"{k} = {v['name']}{'' if v['live'] else ' (workbook only)'}"
                                    for k, v in PLANTS.items()) + f". Default plant: {DEFAULT_PLANT}.",
             "Sources (lineage): " + "; ".join(f"{k} = {v}" for k, v in SOURCES.items()) + ".",
             "Entities:"]
    lines += [f"- {e['label']}: {e['desc']}" for e in ENTITIES.values()]
    lines.append("Relationships:")
    lines += [f"- {r}" for r in RELATIONSHIPS]
    lines.append("Metrics:")
    lines += [f"- {m['label']}: {m['formula']}" for k, m in METRICS.items() if k in metric_ids]
    lines.append("Pages: " + "; ".join(f"{k} ({v['title']}): {v['shows']}" for k, v in PAGES.items()) + ".")
    lines.append("Limits (state them, never guess):")
    lines += [f"- {x}" for x in LIMITS]
    lines += ["", SAVINGS_ANSWER, "", PROJECT_ANSWER]
    return "\n".join(lines)


def explain(term: str) -> dict | None:
    """Definition for an entity, metric or source, matched by id or label (case-insensitive)."""
    t = (term or "").strip().lower().replace("-", "_").replace(" ", "_")
    if not t:
        return None
    for kind, table in (("metric", METRICS), ("entity", ENTITIES)):
        for key, item in table.items():
            if t in (key, item["label"].lower().replace(" ", "_")):
                return {"kind": kind, "id": key, **item}
    if t in SOURCES:
        return {"kind": "source", "id": t, "label": t, "desc": SOURCES[t]}
    for kind, table in (("metric", METRICS), ("entity", ENTITIES)):
        for key, item in table.items():
            if t in key or t in item["label"].lower().replace(" ", "_"):
                return {"kind": kind, "id": key, **item}
    return None
