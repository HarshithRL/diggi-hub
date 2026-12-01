"""Plant cost-blocks page payload.

Each plant has its own local block taxonomy, so payloads are kept per plant and
never summed across plants. The workbook seed (``seed/<plant>_blocks.json``) is
the baseline; where a live Databricks source reconciles (see ``cc_actuals``), its
values replace the seed item by item and every item records its source.
"""

from __future__ import annotations

import json
import logging

from modules.aladdin_v2 import cc_actuals, finance_live, plants
from platform_databricks import AuthError, read_forwarded_token

logger = logging.getLogger(__name__)

UNRECONCILED = "Unreconciled"


def _seed(plant: str) -> dict:
    return plants.seed(plant)


def _pct(part: float, total: float) -> float:
    return round(part / total * 100, 2) if total else 0.0


def _m(eur: float) -> str:
    return f"€{eur / 1e6:.2f}M"


def auth_from(headers) -> dict:
    token = read_forwarded_token(headers) if headers is not None else None
    return {"user": token} if token else {"app": "sp"}


def _apply_live(p: dict, plant: str, headers) -> None:
    if not plants.get(plant).live:
        return
    auth = auth_from(headers)
    live = []
    try:
        cc_actuals.overlay(p, plant, cc_actuals.fetch_cc_actuals(plant, auth))
        live.append("cost centres")
        finance_live.overlay(p, finance_live.fetch(plant, auth), plant)
        live.append("product costing and COPA")
    except AuthError:
        raise
    except cc_actuals.LiveUnavailable as exc:
        logger.warning("Cost blocks live data unavailable for %s: %s", plant, exc)
        p["source"]["live_error"] = str(exc)
    if not live:
        return
    rec = p["reconciliation"]
    all_live = all(b.get("source") == "databricks" for b in p["blocks"])
    p["source"].update({
        "kind": "databricks" if all_live else "mixed",
        "label": "live from synapse-prd.pbi: cost-centre actuals, product costing, COPA"
        if all_live else f"live from synapse-prd.pbi ({', '.join(live)}); rest from the workbook",
        "note": f"{rec['items_matched']} of {rec['items_mapped']} live figures equal the workbook to the cent. "
                "Differences are listed under What the blocks tell us.",
    })


def _restate_unreconciled(p: dict) -> None:
    total = p["total_cogs"]
    outside = [o for o in p["outside"] if o["name"] != UNRECONCILED]
    residual = round(total - sum(b["eur"] for b in p["blocks"]) - sum(o["eur"] for o in outside), 2)
    if abs(residual) >= 1:
        prior = next((o for o in p["outside"] if o["name"] == UNRECONCILED), {})
        outside.append({**prior, "name": UNRECONCILED, "eur": residual})
    p["outside"] = outside


def _delfzijl_insights(p: dict) -> list[dict]:
    total = p["total_cogs"]
    by_name = {b["name"]: b for b in p["blocks"]}
    raw = by_name["Raw materials and packaging"]
    gypsum = next(i for i in raw["items"] if i["name"] == "Synthetic gypsum")
    paper = next(i for i in raw["items"] if i["name"] == "Paper")
    mix = {c["name"]: c["eur"] for c in p.get("cost_mix", [])}
    utilities = next((s for s in p.get("supporting", []) if s["name"] == "Utilities"), None)
    prod = p.get("production") or {}
    out = [{
        "lead": f"Raw materials and packaging are {_pct(raw['eur'], total):.1f}% of COGS",
        "rest": f": synthetic gypsum {_m(gypsum['eur'])} and paper {_m(paper['eur'])} are most of it.",
    }]
    if "Gas" in mix:
        out.append({
            "lead": f"Gas ({_m(mix['Gas'])}) is the single largest cost",
            "rest": f", {_pct(mix['Gas'], total):.1f}% of COGS. It is booked on the Utilities supporting centre"
            + (f" ({_m(utilities['eur'])} in total)" if utilities else "")
            + " and redistributed into Gypsum preparation and Production.",
        })
    if prod:
        out.append({
            "lead": f"Sorting loss is {prod['sorting_loss_pct']:.1f}% of gross m²",
            "rest": f" ({prod['gross_m2'] / 1e6:.2f}M gross vs {prod['good_m2'] / 1e6:.2f}M good m²)."
            f" Manufacturing cost is €{prod['manufacturing_cost_per_good_m2']:.2f} per good m².",
        })

    raw_var = [i for i in raw["items"] if "variance_eur" in i]
    if raw_var:
        v = sum(i["variance_eur"] for i in raw_var)
        worst = min(raw_var, key=lambda i: i["variance_eur"]) if v < 0 else max(raw_var, key=lambda i: i["variance_eur"])
        out.append({
            "lead": f"Raw materials and packaging ran €{abs(v) / 1e3:,.0f}k {'below' if v < 0 else 'above'} target cost",
            "rest": f" (actual vs order target cost); {worst['name'].lower()} accounts for €{abs(worst['variance_eur']) / 1e3:,.0f}k of it.",
        })

    rec = p.get("reconciliation")
    if rec:
        live_blocks = [b["name"] for b in p["blocks"] if b.get("source") == "databricks"]
        out.append({
            "lead": f"{len(live_blocks)} of {len(p['blocks'])} blocks are live from Databricks",
            "rest": f": {rec['items_matched']} of {rec['items_mapped']} live figures equal the workbook to the cent"
            + (f", and total COGS reproduces at {_m(p['total_cogs'])}." if p.get("workbook_total_cogs") else "."),
        })
        for f in rec["findings"]:
            out.append({
                "lead": f"{f['item']}: €{f['databricks_eur']:,.0f} in Databricks vs €{f['workbook_eur']:,.0f} in the workbook.",
                "rest": " " + (
                    "The workbook's cost-centre report missed this centre (#N/A); Databricks closes the logistics gap."
                    if f["cell"] == "U22" else
                    "Posted on cost centres the workbook's report did not include; the residual Other Miscellaneous line absorbs it."
                    if f["cell"] in ("Y22", "Y7") else
                    "Order activity cost in product costing is slightly above the cost-centre credit; check late postings."
                    if f["item"] == "Machine" else
                    "Check the posting scope with finance."
                ),
            })
    else:
        unrec = next((o for o in p["outside"] if o["name"] == UNRECONCILED), None)
        out.append({
            "lead": "To check with finance:",
            "rest": " Logistic charges in Blocks are"
            + (f" €{unrec['eur']:,.0f}" if unrec else "")
            + " below the P&L figure because cost centre 7460004209 is not in the cost-centre report (#N/A).",
        })
    return out


def blocks_payload(plant: str | None = None, headers=None) -> dict:
    plant = plants.get(plant).id  # KeyError for an unknown plant
    p = json.loads(json.dumps(_seed(plant)))  # deep copy; seed stays immutable
    for b in p["blocks"]:
        b.setdefault("source", "workbook")
    _apply_live(p, plant, headers)
    _restate_unreconciled(p)

    total = p["total_cogs"]
    blocks_total = sum(b["eur"] for b in p["blocks"])
    outside_total = sum(o["eur"] for o in p["outside"])
    for b in p["blocks"]:
        b["pct"] = _pct(b["eur"], total)
        for i in b["items"]:
            i["pct"] = _pct(i["eur"], total)
    for o in p["outside"]:
        o["pct"] = _pct(o["eur"], total)
    p["blocks_total"] = round(blocks_total, 2)
    p["blocks_pct"] = _pct(blocks_total, total)
    p["outside_total"] = round(outside_total, 2)
    p["outside_pct"] = _pct(outside_total, total)
    p["plants"] = plants.plant_list()
    if plant == "delfzijl":
        p.setdefault("insights", _delfzijl_insights(p))
        p.setdefault("ask_cta", "Ask: what is a 1% cut in sorting loss worth in each block? →")
    return p
