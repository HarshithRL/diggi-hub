"""Cost-centre x cost-type matrix (year to date) for the cost pages.

Rows are the Cost Blocks items of blocks 2 onward (cost-centre blocks), grouped by
block; columns are cost-element groups built from the L3 nodes of
``dbx_dim_cost_element_hierarchy`` (the workbook's ``1000E*`` nodes) as listed in the
plant mapping file. Every row total is checked against the same item in the Cost
Blocks payload, so the matrix plant total equals Cost Blocks blocks 2-7.

* Work centres (method ``act``): Cost Blocks counts minus the activity credits. The
  matrix shows the costs received by node; the small rest (over/under-absorption)
  goes to the "Credits & absorption" column.
* Other centres (method ``res``): the BW result. Any activity credit posted on them
  also lands in "Credits & absorption".
* Items that Cost Blocks derives from the P&L (no cost centre) sit in "Not on a cost
  centre".

``dbx_dim_costcenter_hierarchy`` adds a coverage check: cost centres with postings
under the same hierarchy nodes as a block that no item maps.
"""

from __future__ import annotations

import logging
from collections import defaultdict

from modules.aladdin_v2 import cc_actuals, plants
from modules.aladdin_v2.blocks import auth_from, blocks_payload
from platform_databricks import AuthError

logger = logging.getLogger(__name__)

CREDITS = "Credits & absorption"
OFF_CC = "Not on a cost centre"
GAPS = [
    {"name": "Loss types (breakdown, minor stop, changeover…)",
     "status": "no source yet",
     "detail": "Plant 7461 has no 2025 rows in dbx_fact_oee_downtime, dbx_fact_sfc_downtime or "
               "dbx_manufacturing_losses_stop_time_sfc_fact. Loss-type columns appear once a downtime source exists."},
    {"name": "€ per good m²",
     "status": "workbook only",
     "detail": "No production-volume rows for plant 7461 in dbx_fact_pp_order_confirmations or "
               "dbx_fact_sfc_sorted_declass_production; the workbook's Volume sheet is the only m² source."},
]


def _columns(plant: str) -> tuple[list[dict], dict[str, str | None]]:
    spec = {k: v for k, v in plants.mapping(plant).get("matrix_columns", {}).items() if not k.startswith("_")}
    node_col = {n: col for col, nodes in spec.items() for n in nodes if n != "*"}
    rest = next((col for col, nodes in spec.items() if "*" in nodes), None)
    cols = [{"id": col, "name": col, "nodes": [n for n in nodes if n != "*"], "source": "databricks"}
            for col, nodes in spec.items()]
    cols += [{"id": CREDITS, "name": CREDITS, "nodes": ["1000EACT"], "source": "derived"},
             {"id": OFF_CC, "name": OFF_CC, "nodes": [], "source": "derived"}]
    return cols, {"__rest__": rest, **node_col}


def _r(v: float) -> float:
    return round(v, 2)


def _live_matrix(plant: str, blocks: dict, auth: dict) -> dict:
    cols, node_col = _columns(plant)
    rest = node_col.pop("__rest__")
    nodes = cc_actuals.fetch_cc_nodes(plant, auth)
    by_cc: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    act_by_cc: dict[str, float] = defaultdict(float)
    node_names: dict[str, str] = {}
    for r in nodes:
        by_cc[r["cc"]][node_col.get(r["node"], rest)] += r["cost"]
        act_by_cc[r["cc"]] += r["activity_credit"]
        node_names[r["node"]] = r["node_name"]
    items_map = cc_actuals.cc_items(plant)
    try:
        parents = cc_actuals.fetch_cc_parents(plant, auth)
    except cc_actuals.LiveUnavailable as exc:  # coverage check is optional
        logger.warning("Cost-centre hierarchy unavailable for %s: %s", plant, exc)
        parents = {}

    out_blocks, mapped_ccs, findings = [], set(), []
    totals: dict[str, float] = defaultdict(float)
    for b in blocks["blocks"][1:]:
        rows = []
        for item in b["items"]:
            cell = item.get("cell", "").split("!")[-1]
            cells: dict[str, float] = defaultdict(float)
            ccs: list[str] = []
            if cell in items_map:
                method, patterns = items_map[cell]
                ccs = cc_actuals.item_ccs(patterns, by_cc.keys() | act_by_cc.keys())
                for c in ccs:
                    for col, v in by_cc[c].items():
                        cells[col] += v
                    if method == "res":
                        cells[CREDITS] += act_by_cc[c]
                if method == "act":
                    absorbed = -sum(act_by_cc[c] for c in ccs)
                    cells[CREDITS] += absorbed - sum(cells.values())
                mapped_ccs.update(ccs)
                source = "databricks"
            else:
                cells[OFF_CC] = item["eur"]
                source = item.get("source", "workbook")
            total = _r(sum(cells.values()))
            diff = _r(total - item["eur"])
            if abs(diff) >= 1:
                findings.append({"item": item["name"], "matrix_eur": total, "blocks_eur": item["eur"], "diff_eur": diff})
            for col, v in cells.items():
                totals[col] += v
            rows.append({
                "cell": cell, "name": item["name"], "code": item.get("code", ""), "cost_centres": ccs,
                "hierarchy": sorted({n for c in ccs for n in parents.get(c, {}).get("nodes", {})}),
                "cells": {k: _r(v) for k, v in cells.items() if abs(v) >= 0.005},
                "total": total, "blocks_eur": item["eur"], "diff_eur": diff,
                "workbook_eur": item.get("workbook_eur", item["eur"]),
                "workbook_diff_eur": _r(total - item.get("workbook_eur", item["eur"])),
                "source": source,
            })
        out_blocks.append({"id": b["id"], "name": b["name"], "tone": b.get("tone"), "step": b.get("step"),
                           "blocks_eur": b["eur"], "source": b.get("source"),
                           "total": _r(sum(r["total"] for r in rows)), "rows": rows})

    # Coverage: centres under the blocks' hierarchy nodes that carry cost but no item maps.
    block_nodes = {n for c in mapped_ccs for n in parents.get(c, {}).get("nodes", {})}
    unmapped = []
    for c, meta in parents.items():
        if c in mapped_ccs or not (set(meta["nodes"]) & block_nodes):
            continue
        cost = sum(by_cc[c].values())
        absorbed = -act_by_cc[c]
        if abs(cost) >= 1 or abs(absorbed) >= 1:
            unmapped.append({"cc": c, "name": meta["name"], "nodes": meta["nodes"],
                             "cost_eur": _r(cost), "activity_credit_eur": _r(act_by_cc[c])})
    for u in unmapped:  # a centre that carries a whole P&L line outside the blocks is not a gap
        line = next((o for o in blocks["outside"] if abs(o["eur"] - u["cost_eur"]) < 1), None)
        u["note"] = (f"Equals the '{line['name']}' line outside the blocks." if line else
                     "Posted under a block's hierarchy node but not mapped to any Cost Blocks item.")
        u["outside_line"] = line["name"] if line else None
    unmapped.sort(key=lambda u: (u["outside_line"] is not None, -abs(u["cost_eur"])))
    return {"columns": cols, "blocks": out_blocks, "totals": {k: _r(v) for k, v in totals.items()},
            "findings": findings, "unmapped": unmapped, "node_names": node_names,
            "hierarchy_live": bool(parents)}


def _seed_matrix(blocks: dict) -> dict:
    """No live scope: workbook item totals only, no cost-type split."""
    out_blocks = []
    for b in blocks["blocks"]:
        rows = [{"cell": i.get("cell", ""), "name": i["name"], "code": i.get("code", ""), "cost_centres": [],
                 "hierarchy": [], "cells": {}, "total": i["eur"], "blocks_eur": i["eur"], "diff_eur": 0.0,
                 "workbook_eur": i["eur"], "workbook_diff_eur": 0.0, "source": "workbook"} for i in b["items"]]
        out_blocks.append({"id": b["id"], "name": b["name"], "tone": b.get("tone"), "step": b.get("step"),
                           "blocks_eur": b["eur"], "source": "workbook",
                           "total": _r(sum(r["total"] for r in rows)), "rows": rows})
    return {"columns": [], "blocks": out_blocks, "totals": {}, "findings": [], "unmapped": [],
            "node_names": {}, "hierarchy_live": False}


def matrix_payload(plant: str | None = None, headers=None) -> dict:
    entry = plants.get(plant)
    blocks = blocks_payload(entry.id, headers=headers)  # same sources, same caches: the tie is exact
    live = entry.live and blocks["source"]["kind"] != "workbook"
    error = None
    if live:
        try:
            m = _live_matrix(entry.id, blocks, auth_from(headers))
        except AuthError:
            raise
        except cc_actuals.LiveUnavailable as exc:
            logger.warning("Matrix live data unavailable for %s: %s", entry.id, exc)
            error, live, m = str(exc), False, _seed_matrix(blocks)
    else:
        m = _seed_matrix(blocks)

    plant_total = _r(sum(b["total"] for b in m["blocks"]))
    blocks_ref = _r(sum(b["eur"] for b in (blocks["blocks"][1:] if live else blocks["blocks"])))
    conversion = _r(blocks["total_cogs"] - blocks["blocks"][0]["eur"]) if live else None
    for b in m["blocks"]:
        b["pct_plant"] = round(b["total"] / plant_total * 100, 2) if plant_total else 0.0
        for r in b["rows"]:
            r["pct_plant"] = round(r["total"] / plant_total * 100, 2) if plant_total else 0.0
            r["pct_cogs"] = round(r["total"] / blocks["total_cogs"] * 100, 2)

    all_rows = [r for b in m["blocks"] for r in b["rows"]]
    biggest = max(all_rows, key=lambda r: r["total"]) if all_rows else None
    cost_cols = [c for c in m["columns"] if c["source"] == "databricks"]
    biggest_col = max(cost_cols, key=lambda c: m["totals"].get(c["id"], 0), default=None)
    kpis = [
        {"label": "Cost-centre blocks · YTD", "value": plant_total,
         "sub": f"Cost Blocks {'2–' + str(len(blocks['blocks'])) if live else 'all blocks'}: "
                f"{'ties to the cent' if abs(plant_total - blocks_ref) < 1 else 'differs by €' + format(plant_total - blocks_ref, ',.0f')}",
         "source": "databricks" if live else "workbook"},
        {"label": "Share of COGS", "value_pct": round(plant_total / blocks["total_cogs"] * 100, 1),
         "sub": f"of total COGS €{blocks['total_cogs'] / 1e6:.2f}M", "source": "derived"},
    ]
    if biggest:
        kpis.append({"label": "Biggest row", "text": biggest["name"],
                     "sub": f"{biggest['pct_plant']:.1f}% of the matrix", "value": biggest["total"],
                     "source": biggest["source"]})
    if biggest_col:
        kpis.append({"label": "Biggest cost type", "text": biggest_col["name"],
                     "value": m["totals"].get(biggest_col["id"], 0.0),
                     "sub": f"{m['totals'].get(biggest_col['id'], 0) / plant_total * 100:.1f}% of the matrix",
                     "source": "databricks"})

    return {
        "plant": blocks["plant"], "plants": blocks["plants"], "period": blocks["period"],
        "title": f"Cost-centre matrix · {blocks['plant']['name'].split(' (')[0]}",
        "source": {
            "kind": "databricks" if live else "workbook",
            "label": ("live from synapse-prd.pbi: cost-centre actuals × cost-element hierarchy"
                      if live else blocks["source"]["label"]),
            "live_error": error or blocks["source"].get("live_error"),
        },
        **m,
        "plant_total": plant_total,
        "tie": {"matrix_eur": plant_total, "blocks_eur": blocks_ref, "diff_eur": _r(plant_total - blocks_ref),
                "blocks_scope": f"Cost Blocks {'2–' + str(len(blocks['blocks'])) if live else '1–' + str(len(blocks['blocks']))}"},
        "total_cogs": blocks["total_cogs"],
        "conversion_cost": conversion,
        "volume": ({"good_m2": blocks["production"]["good_m2"], "gross_m2": blocks["production"]["gross_m2"],
                    "source": "workbook", "note": "Workbook Volume sheet; no Databricks volume source for this plant yet."}
                   if blocks.get("production") else None),
        "kpis": kpis,
        "gaps": GAPS if live else [{"name": "Cost-type split", "status": "no live scope yet",
                                    "detail": "This plant has no reconciled Databricks scope in plants.py; rows are workbook totals."}],
    }
