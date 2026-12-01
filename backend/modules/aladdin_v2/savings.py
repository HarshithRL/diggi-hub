"""Savings opportunities for the cost module, split into the three loss categories used by the plants.

A loss  losses against the plant's own target (scrap above target)
B loss  losses against the benchmark (below target, above the best-in-class plant)
C loss  innovation: out-of-the-box opportunities with no reference figure

Scrap only for now. Targets are the 2026 plasterboard targets in ``seed/targets_2026.json``
(converted from Target CPM Digital.xlsx, sheet "PlasterBoard (SFC)"). The actual is the SFC waste
share of gross m² from the scrap page, so this reuses its cache. The benchmark is the best
BP-after target in the sheet: the sheet has no plant actuals. Every figure carries a source:
``databricks`` (live SQL), ``derived`` (computed from live and workbook data), ``targets`` (the
target sheet) or ``gap``.

Projects are deterministic, no model: one per top Level 2 waste cause, worth that cause's share of
the A + B gap. The AI themes and projects stay on the scrap_ai page.
"""

from __future__ import annotations

import json
from functools import lru_cache

from modules.aladdin_v2 import plants
from modules.aladdin_v2.scrap import scrap_payload

TARGETS_FILE = plants.SEED_DIR / "targets_2026.json"
TOP_CAUSES = 6

DEFINITIONS = {
    "A": "Loss against the plant's own target",
    "B": "Loss against the benchmark (best-in-class plant), below target",
    "C": "Innovation: out-of-the-box opportunities with no reference figure",
}


@lru_cache(maxsize=1)
def targets() -> dict:
    return json.loads(TARGETS_FILE.read_text(encoding="utf-8"))


def plant_targets(plant_id: str) -> dict | None:
    """The target row for a registry plant, matched on the product-costing (SAP) plant code."""
    entry = plants.get(plant_id)
    if entry.scope is None:
        return None
    for row in targets()["plants"]:
        if row["sap_plant_code"] == entry.scope.pc_plant:
            return row
    return None


def benchmark(doc: dict) -> dict:
    """Best BP-after target in the sheet (lowest scrap target)."""
    best = max((p for p in doc["plants"] if p["bp_after"] is not None), key=lambda p: p["bp_after"])
    return {"plant": best["plant_name"], "bp_after": best["bp_after"], "scrap_pct": round(1 - best["bp_after"], 6)}


def classify(actual_pct: float, *, target_pct: float, bic_pct: float, gross_m2: float, eur_m2: float) -> dict:
    """Split the scrap gap into A (actual above target) and B (target, or actual, down to benchmark).

    Percentages are fractions. Returns points (×100), m² and € for each category.
    """
    a = max(0.0, actual_pct - target_pct)
    b = max(0.0, min(actual_pct, target_pct) - bic_pct)

    def part(frac):
        m2 = frac * gross_m2
        return {"gap_pts": round(frac * 100, 4), "m2": round(m2), "eur": round(m2 * eur_m2, 2)}

    return {"a": part(a), "b": part(b)}


def _pct(v):
    return None if v is None else round(v * 100, 2)


def _unavailable(entry, detail: str, gaps: list | None = None) -> dict:
    return {
        "plant": {"id": entry.id, "name": entry.name}, "available": False, "area": "scrap",
        "definitions": DEFINITIONS, "categories": [], "projects": [], "references": [],
        "gaps": gaps or [{"name": "Savings targets", "status": "no data", "detail": detail}],
    }


def _leaves(level1: list[dict]) -> list[dict]:
    rows = [{**c, "l1": x["code"], "l1_name": x["name"], "family": x.get("family")}
            for x in level1 for c in x.get("children", [])]
    return sorted(rows, key=lambda c: -c["m2"])


def savings_payload(plant: str | None = None, headers=None) -> dict:
    entry = plants.get(plant)
    tgt = plant_targets(entry.id)
    if tgt is None or tgt.get("bp_after") is None:
        return _unavailable(entry, f"{entry.name} is not in the 2026 target sheet ({targets()['source']}).")

    scrap = scrap_payload(entry.id, headers=headers)
    if not scrap.get("live"):
        return _unavailable(entry, "Scrap actuals are not live for this plant.", scrap.get("gaps"))

    kpi = {k["id"]: k for k in scrap["kpis"]}
    waste_m2 = float(kpi["waste_m2"]["value"])
    gross_m2 = float(scrap["rate"]["gross_m2"])
    actual = waste_m2 / gross_m2 if gross_m2 else 0.0
    target = round(1 - tgt["bp_after"], 6)
    bic = benchmark(targets())
    if tgt.get("cost_m2_standard_board_eur"):
        eur_m2 = {"value": tgt["cost_m2_standard_board_eur"], "source": "targets",
                  "origin": "Target sheet: cost of 1 m² of standard board"}
    else:
        eur_m2 = {"value": scrap["rate"]["eur_per_m2"], "source": "derived",
                  "origin": "Average PCO cost per gross m² (scrap page)"}
    split = classify(actual, target_pct=target, bic_pct=bic["scrap_pct"], gross_m2=gross_m2, eur_m2=eur_m2["value"])

    categories = [
        {"category": "A", "definition": DEFINITIONS["A"], "compares": "SFC waste % vs plant target",
         "actual_pct": _pct(actual), "reference_pct": _pct(target),
         "reference": f"{entry.name.split(' (')[0]} 2026 target (BP after {tgt['bp_after'] * 100:.1f}%)",
         **split["a"], "source": "derived"},
        {"category": "B", "definition": DEFINITIONS["B"], "compares": "min(actual, target) vs best-in-class target",
         "actual_pct": _pct(min(actual, target)), "reference_pct": _pct(bic["scrap_pct"]),
         "reference": f"{bic['plant']} 2026 target (BP after {bic['bp_after'] * 100:.1f}%)",
         **split["b"], "source": "derived"},
        {"category": "C", "definition": DEFINITIONS["C"], "compares": "no reference: ideas from causes and comments",
         "actual_pct": None, "reference_pct": None, "reference": None, "gap_pts": None, "m2": None, "eur": None,
         "source": "gap"},
    ]

    total =sum(x["m2"] for x in scrap["level1"]) or 1.0
    projects = []
    for leaf in _leaves(scrap["level1"])[:TOP_CAUSES]:
        share = leaf["m2"] / total
        a_m2, b_m2 = share * split["a"]["m2"], share * split["b"]["m2"]
        projects.append({
            "title": f"Reduce {leaf['name'].lower()} ({leaf['l1_name']})",
            "cause_key": leaf["key"], "cause": leaf["name"], "level1": leaf["l1_name"], "family": leaf.get("family"),
            "category": "A" if a_m2 > 0 else "B", "share_pct": round(share * 100, 1),
            "saving_m2": round(a_m2 + b_m2), "saving_eur": round((a_m2 + b_m2) * eur_m2["value"], 2),
            "a_eur": round(a_m2 * eur_m2["value"], 2), "b_eur": round(b_m2 * eur_m2["value"], 2),
            "evidence": {"waste_m2": round(leaf["m2"]), "events": leaf.get("n", 0), "commented": leaf.get("n_comment", 0)},
            "source": "derived",
        })
    projects.sort(key=lambda p: -p["saving_eur"])
    for i, p in enumerate(projects, 1):
        p["rank"] = i

    references = [
        {"id": "me_target", "label": "Machine efficiency target", "value": _pct(tgt.get("me")), "unit": "%"},
        {"id": "cv_target", "label": "CV target", "value": _pct(tgt.get("cv")), "unit": "%"},
        {"id": "cost_1pct_me", "label": "Cost of 1% ME", "value": tgt.get("cost_1pct_me_eur"), "unit": "€"},
        {"id": "cost_1h_me", "label": "Cost of 1 h ME", "value": tgt.get("cost_1h_me_eur"), "unit": "€"},
        {"id": "cost_1pct_scrap", "label": "Cost of 1% scrap", "value": tgt.get("cost_1pct_scrap_eur"), "unit": "€"},
    ]
    references = [{**r, "source": "targets"} for r in references if r["value"] is not None]

    def eur(v):
        return "—" if v is None else f"€{v:,.0f}"

    def m2(v):
        return "—" if v is None else f"{v:,.0f} m²"

    def pct(v):
        return "—" if v is None else f"{v:.2f}%"

    return {
        "plant": {"id": entry.id, "name": entry.name}, "available": True, "area": "scrap",
        "period": scrap.get("period"), "definitions": DEFINITIONS,
        "actual": {"waste_m2": round(waste_m2), "gross_m2": round(gross_m2), "scrap_pct": _pct(actual),
                   "source": "derived", "origin": "SFC waste m² ÷ workbook gross m² (scrap page)"},
        "target": {"scrap_pct": _pct(target), "bp_after_pct": _pct(tgt["bp_after"]), "source": "targets"},
        "benchmark": {"plant": bic["plant"], "scrap_pct": _pct(bic["scrap_pct"]), "source": "targets"},
        "eur_per_m2": eur_m2,
        "categories": categories,
        "total_eur": round(split["a"]["eur"] + split["b"]["eur"], 2),
        "projects": projects,
        "references": references,
        "table": {"head": ["Category", "What it compares", "Actual", "Reference", "Gap (pts)", "Gap m²", "€ / year"],
                  "rows": [[c["category"], c["compares"], pct(c["actual_pct"]), c["reference"] or "—",
                            "—" if c["gap_pts"] is None else f"{c['gap_pts']:.2f}", m2(c["m2"]), eur(c["eur"])]
                           for c in categories]},
        "projects_table": {"head": ["Rank", "Project", "Category", "Saving m²", "€ / year", "Evidence"],
                           "rows": [[str(p["rank"]), p["title"], p["category"], m2(p["saving_m2"]), eur(p["saving_eur"]),
                                     f"{p['evidence']['events']} events · {p['share_pct']}% of waste"]
                                    for p in projects]},
        "assumptions": [
            f"Benchmark = best 2026 BP-after target in the sheet ({bic['plant']}); the sheet has no plant actuals.",
            "Actual scrap = SFC waste m² ÷ workbook gross m². SFC counts boards sent to sorting, part of which is "
            "recovered later, so it can overstate scrap.",
            f"€ per m² = {eur_m2['origin']} (€{eur_m2['value']:.2f}).",
            "Project savings split the A + B gap by each cause's share of waste m².",
        ],
        "source": {"targets": targets()["source"], "actuals": scrap["source"]["label"]},
        "gaps": [
            {"name": "Machine efficiency actuals", "status": "no source yet",
             "detail": "ME and time-loss (t2–t9) targets are shown as reference values only; there is no live ME "
                       "actual yet (Downtime has no source)."},
        ],
    }
