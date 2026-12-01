"""Scrap KPI page: SFC waste Pareto (m² and € at average PCO cost) for the plant's lines.

Sources (synapse-prd.pbi), filtered by the plant's SFC work centres (``mapping/<plant>.json``
``scrap.sfc_workcenters``). SFC facts are keyed by work centre: their ``Plant Key`` is empty
for most rows, so a Plant Key filter finds nothing.

* ``dbx_fact_sfc_waste`` - waste events: ``Quantity Waste in M2``, ``Waste Comment``.
* ``dbx_dim_sfc_waste_reasons`` - reason Level 1 / Level 2 (+ family: wet, dry, to-be-sorted,
  paper), joined on ``Waste Reasons Key``.
* ``dbx_fact_pp_scrap_reporting`` - SAP production scrap and total production m² (plant
  ``scope.pc_plant``), shown next to SFC as a cross-check.
* ``dbx_fact_sfc_sorted_declass_production`` - boards sorted / declassed (m²), context for the
  "to be sorted" family.

Cost: waste m² × average PCO cost per gross m². The rate is derived from the workbook "PCO data"
sheet (AC amount 2025 of every energy and raw-material input) divided by the workbook gross m²
(Volume sheet). Every figure carries its source and its difference from the workbook.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from modules.aladdin_v2 import finance_live, plants
from modules.aladdin_v2.blocks import auth_from
from modules.aladdin_v2.cc_actuals import LiveUnavailable, auth_key, cached, run_query
from platform_databricks import AuthError

logger = logging.getLogger(__name__)

WASTE = "`synapse-prd`.pbi.dbx_fact_sfc_waste"
REASONS = "`synapse-prd`.pbi.dbx_dim_sfc_waste_reasons"
PP_SCRAP = "`synapse-prd`.pbi.dbx_fact_pp_scrap_reporting"
DECLASS = "`synapse-prd`.pbi.dbx_fact_sfc_sorted_declass_production"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

# Dutch SFC reason texts (Delfzijl) -> English. Labels only; codes and figures are untouched.
EN = {
    "Nat afval": "Wet waste", "Droog afval": "Dry waste", "Sorteerplaten": "Boards to sort",
    "Kartonafval": "Paper (liner) waste", "Start / stop": "Start / stop", "Start/stop": "Start / stop",
    "Starten/Stop": "Start / stop", "Kantvorm": "Edge shape", "Optische geg": "Optical defects",
    "Zaagafval": "Saw waste", "Hechting": "Bonding", "snijverlies": "Cutting loss",
    "Afmetingen": "Dimensions", "Ombouw": "Changeover", "Kopse Kanten": "Board ends",
    "Kopse kanten": "Board ends", "Kopse kant": "Board ends", "Kwaliteit": "Quality",
    "Schade": "Damage", "Bedrukking": "Printing", "Fysische geg": "Physical properties",
    "Machine": "Machine", "Monster": "Samples", "Plak": "Sticking", "Overig": "Other",
    "Pak stapelen": "Bundle stacking", "Verschil DB": "Dry-balance difference",
    "NB verschil DB": "Wet-balance difference",
}


def _en(text: str | None) -> str:
    t = (text or "").strip()
    return EN.get(t, t or "Unmapped")


def _q(values) -> str:
    return ", ".join("'" + str(v).replace("'", "''") + "'" for v in values)


def _config(plant: str) -> tuple[plants.Plant, dict]:
    entry = plants.get(plant)
    cfg = plants.mapping(entry.id).get("scrap") or {}
    if not entry.live or not cfg.get("sfc_workcenters"):
        raise LiveUnavailable(f"No SFC work centres mapped for plant '{entry.id}'")
    return entry, cfg


def _year(entry: plants.Plant) -> int:
    return int(entry.scope.fiscal_year)  # K4 = calendar year


def _waste_sql(wcs, year: int) -> str:
    return f"""
SELECT date_format(w.`Waste Datetime`, 'yyyy-MM') AS ym,
       COALESCE(r.`Waste Level 1 Family KPI Description`, 'Unmapped') AS fam,
       COALESCE(r.`Waste Reason Level 1`, '?') AS l1, MAX(r.`Description L1`) AS d1,
       COALESCE(r.`Waste Reason Level 2`, '?') AS l2, MAX(r.`Description L2`) AS d2,
       COUNT(*) AS n,
       SUM(w.`Quantity Waste in M2`) AS m2,
       SUM(CASE WHEN TRIM(COALESCE(w.`Waste Comment`, '')) <> '' THEN 1 ELSE 0 END) AS n_comment
FROM {WASTE} w
LEFT JOIN {REASONS} r ON r.`SFC Waste Reasons Key` = w.`Waste Reasons Key`
WHERE w.`SFC Workcenter code` IN ({_q(wcs)})
  AND year(w.`Waste Datetime`) = {int(year)}
GROUP BY 1, 2, 3, 5
"""


def _sap_sql(pc_plant: str, year: int) -> str:
    return f"""
SELECT `Transaction Type ID` AS id, MAX(`Transaction Type Description`) AS name,
       SUM(`Quantity In Reporting UoM`) AS m2
FROM {PP_SCRAP}
WHERE `Plant` = '{pc_plant}' AND year(`Date Key`) = {int(year)} AND `Reporting UoM` = 'M2'
GROUP BY 1
"""


def _declass_sql(wcs, year: int) -> str:
    return f"""
SELECT COUNT(*) AS n, SUM(`Quantity In M2`) AS m2
FROM {DECLASS}
WHERE `SFC Work Center code` IN ({_q(wcs)}) AND year(`SFC Entry Date`) = {int(year)}
"""


def _comments_sql(wcs, year: int, limit: int) -> str:
    return f"""
SELECT COALESCE(r.`Waste Reason Level 1`, '?') AS l1, COALESCE(r.`Waste Reason Level 2`, '?') AS l2,
       LOWER(TRIM(w.`Waste Comment`)) AS c, COUNT(*) AS n, SUM(w.`Quantity Waste in M2`) AS m2
FROM {WASTE} w
LEFT JOIN {REASONS} r ON r.`SFC Waste Reasons Key` = w.`Waste Reasons Key`
WHERE w.`SFC Workcenter code` IN ({_q(wcs)})
  AND year(w.`Waste Datetime`) = {int(year)}
  AND TRIM(COALESCE(w.`Waste Comment`, '')) <> ''
GROUP BY 1, 2, 3
ORDER BY m2 DESC
LIMIT {int(limit)}
"""


def fetch(plant: str, auth: dict) -> dict:
    entry, cfg = _config(plant)
    wcs, year = cfg["sfc_workcenters"], _year(entry)

    def load():
        with ThreadPoolExecutor(max_workers=3) as pool:
            jobs = [pool.submit(run_query, auth, q) for q in
                    (_waste_sql(wcs, year), _sap_sql(entry.scope.pc_plant, year), _declass_sql(wcs, year))]
            waste, sap, declass = (j.result() for j in jobs)
        return {
            "waste": [{**r, "n": int(r["n"] or 0), "n_comment": int(r["n_comment"] or 0),
                       "m2": float(r["m2"] or 0)} for r in waste],
            "sap": {r["id"]: {"name": r["name"], "m2": float(r["m2"] or 0)} for r in sap},
            "declass": {"n": int(declass[0]["n"] or 0), "m2": float(declass[0]["m2"] or 0)} if declass else None,
        }

    return cached(f"scrap:{entry.id}:{auth_key(auth)}", load)


def fetch_comments(plant: str, auth: dict, limit: int = 400) -> list[dict]:
    entry, cfg = _config(plant)
    sql = _comments_sql(cfg["sfc_workcenters"], _year(entry), limit)
    rows = cached(f"scrap-comments:{entry.id}:{auth_key(auth)}", lambda: run_query(auth, sql))
    return [{"l1": r["l1"], "l2": r["l2"], "text": r["c"], "n": int(r["n"] or 0), "m2": float(r["m2"] or 0)}
            for r in rows]


def comments_payload(plant: str | None = None, headers=None, params=None) -> dict:
    """Operator comments for one waste reason, for the assistant. Filters run in Python on the cached rows,
    so request input never reaches SQL."""
    params = params or {}
    entry = plants.get(plant)
    try:
        limit = max(1, min(int(params.get("limit") or 25), 50))
    except (TypeError, ValueError):
        limit = 25
    l1, l2 = (params.get("level1") or "").strip(), (params.get("level2") or "").strip()
    try:
        rows = fetch_comments(entry.id, auth_from(headers))
    except AuthError:
        raise
    except LiveUnavailable as exc:
        return {"plant": {"id": entry.id, "name": entry.name}, "available": False, "error": str(exc),
                "comments": [], "source": "gap"}
    rows = [r for r in rows if (not l1 or r["l1"] == l1) and (not l2 or r["l2"] == l2)]
    return {"plant": {"id": entry.id, "name": entry.name}, "available": True, "level1": l1 or None,
            "level2": l2 or None, "comments": [{**r, "text": r["text"][:200]} for r in rows[:limit]],
            "matched": len(rows), "source": "databricks", "origin": "dbx_fact_sfc_waste comments, top 400 by m²"}


def _r(v: float, d: int = 2) -> float:
    return round(v, d)


def pco_rate(plant: str, seed: dict) -> dict:
    """Average PCO cost per gross m² from the workbook PCO data sheet and Volume sheet."""
    inputs = (plants.mapping(plant).get("scrap") or {}).get("pco_inputs") or []
    gross = float(seed["production"]["gross_m2"])
    total = sum(i["eur"] for i in inputs)
    materials = sum(i["eur"] for i in inputs if i["kind"] == "material")
    return {
        "eur_per_m2": total / gross if gross else 0.0,
        "materials_eur_per_m2": materials / gross if gross else 0.0,
        "inputs_eur": _r(total), "materials_eur": _r(materials), "energy_eur": _r(total - materials),
        "gross_m2": gross, "inputs": inputs, "source": "derived",
        "origin": "workbook 'PCO data' AC amounts 2025 (energy + raw materials) ÷ workbook gross m² (Volume)",
        "manufacturing_eur_per_m2": seed["production"].get("manufacturing_cost_per_gross_m2"),
    }


def _pareto(nodes: list[dict], rate: float) -> list[dict]:
    nodes = sorted(nodes, key=lambda x: -x["m2"])
    total = sum(x["m2"] for x in nodes) or 1.0
    cum = 0.0
    for x in nodes:
        cum += x["m2"]
        x.update({"m2": _r(x["m2"], 0), "eur": _r(x["m2"] * rate), "pct": _r(x["m2"] / total * 100, 1),
                  "cum_pct": _r(cum / total * 100, 1)})
    return nodes


def pareto_tree(waste_rows: list[dict], eur_m2: float) -> tuple[list[dict], dict]:
    """Level 1 Pareto (each node with its Level 2 ``children``) and m² per month × Level 1."""
    l1: dict[str, dict] = {}
    months: dict[str, dict] = defaultdict(lambda: defaultdict(float))
    for r in waste_rows:
        node = l1.setdefault(r["l1"], {"code": r["l1"], "name": _en(r["d1"]), "local": (r["d1"] or "").strip(),
                                       "family": r["fam"], "m2": 0.0, "n": 0, "n_comment": 0, "l2": {}})
        node["m2"] += r["m2"]
        node["n"] += r["n"]
        node["n_comment"] += r["n_comment"]
        leaf = node["l2"].setdefault(r["l2"], {"code": r["l2"], "key": f"{r['l1']}/{r['l2']}", "name": _en(r["d2"]),
                                               "local": (r["d2"] or "").strip(), "m2": 0.0, "n": 0, "n_comment": 0})
        leaf["m2"] += r["m2"]
        leaf["n"] += r["n"]
        leaf["n_comment"] += r["n_comment"]
        months[r["ym"]][r["l1"]] += r["m2"]

    for node in l1.values():
        node["children"] = _pareto(list(node.pop("l2").values()), eur_m2)
    return _pareto(list(l1.values()), eur_m2), months


def _build(plant: str, data: dict, seed: dict, rate: dict, auth: dict) -> dict:
    eur_m2 = rate["eur_per_m2"]
    level1, months = pareto_tree(data["waste"], eur_m2)
    waste_m2 = sum(x["m2"] for x in level1)
    events = sum(x["n"] for x in level1)
    commented = sum(x["n_comment"] for x in level1)
    prod = seed["production"]
    wb_loss = float(prod["gross_m2"]) - float(prod["good_m2"])
    sap_scrap = (data["sap"].get("L11") or {}).get("m2")
    sap_total = (data["sap"].get("P0") or {}).get("m2")
    waste_eur = waste_m2 * eur_m2
    top = level1[0] if level1 else None
    top_l2 = max((c for x in level1 for c in x["children"]), key=lambda c: c["m2"], default=None)

    def diff(v, ref):
        return None if v is None or ref is None else _r(v - ref, 0)

    kpis = [
        {"id": "waste_m2", "label": "SFC waste", "value": _r(waste_m2, 0), "unit": "m²", "source": "databricks",
         "origin": "dbx_fact_sfc_waste, work centre " + ", ".join(plants.mapping(plant)["scrap"]["sfc_workcenters"]),
         "workbook": _r(wb_loss, 0), "workbook_label": "workbook sorting loss (gross − good m²)",
         "diff": diff(waste_m2, wb_loss)},
        {"id": "waste_pct", "label": "Waste % of gross m²", "value": _r(waste_m2 / prod["gross_m2"] * 100, 2),
         "unit": "%", "source": "derived", "origin": "SFC waste m² ÷ workbook gross m²",
         "workbook": prod.get("sorting_loss_pct"), "workbook_label": "workbook sorting loss %",
         "diff": None if prod.get("sorting_loss_pct") is None
         else _r(waste_m2 / prod["gross_m2"] * 100 - prod["sorting_loss_pct"], 2)},
        {"id": "waste_eur", "label": "Waste cost at avg PCO", "value": _r(waste_eur), "unit": "€", "source": "derived",
         "origin": f"SFC waste m² × €{eur_m2:.3f}/m² (avg PCO per gross m²)",
         "workbook": None, "workbook_label": "no workbook figure", "diff": None},
        {"id": "sap_scrap", "label": "SAP production scrap", "value": None if sap_scrap is None else _r(sap_scrap, 0),
         "unit": "m²", "source": "databricks" if sap_scrap is not None else "gap",
         "origin": f"dbx_fact_pp_scrap_reporting, plant {plants.get(plant).scope.pc_plant}, transaction L11",
         "workbook": _r(waste_m2, 0), "workbook_label": "vs SFC waste", "diff": diff(sap_scrap, waste_m2)},
    ]

    # Product-costing scrap variance (the Cockpit's scrap series) as a € cross-check.
    pc_scrap = None
    try:
        fin = finance_live.fetch(plant, auth)
        pc_scrap = -sum(v.get("scrap", 0.0) for v in fin["pc_var"].values())
    except (LiveUnavailable, KeyError) as exc:
        logger.warning("Scrap page: product-costing scrap variance unavailable for %s: %s", plant, exc)

    year = str(_year(plants.get(plant)))
    periods = [{"id": f"{year}-{m:02d}", "label": MONTHS[m - 1]} for m in range(1, 13)]
    monthly = [{"code": x["code"], "name": x["name"], "family": x["family"],
                "values": {p["id"]: _r(months[p["id"]].get(x["code"], 0.0), 0) for p in periods}}
               for x in level1]

    recon = [
        {"name": "SFC waste (all reasons)", "m2": _r(waste_m2, 0), "source": "databricks",
         "origin": "dbx_fact_sfc_waste"},
        {"name": "Workbook sorting loss (gross − good)", "m2": _r(wb_loss, 0), "source": "workbook",
         "origin": "Volume sheet", "diff": diff(wb_loss, waste_m2)},
        {"name": "SAP production scrap", "m2": None if sap_scrap is None else _r(sap_scrap, 0),
         "source": "databricks", "origin": "dbx_fact_pp_scrap_reporting L11", "diff": diff(sap_scrap, waste_m2)},
        {"name": "SFC sorted / declassed boards", "m2": None if not data["declass"] else _r(data["declass"]["m2"], 0),
         "source": "databricks", "origin": "dbx_fact_sfc_sorted_declass_production",
         "diff": None if not data["declass"] else diff(data["declass"]["m2"], waste_m2)},
        {"name": "Gross production, workbook", "m2": _r(prod["gross_m2"], 0), "source": "workbook",
         "origin": "Volume sheet"},
        {"name": "Total production, SAP", "m2": None if sap_total is None else _r(sap_total, 0),
         "source": "databricks", "origin": "dbx_fact_pp_scrap_reporting P0", "diff": diff(sap_total, prod["gross_m2"])},
    ]

    return {
        "live": True, "kpis": kpis, "level1": level1, "periods": periods, "monthly": monthly,
        "events": events, "commented": commented, "top": top and {"name": top["name"], "pct": top["pct"]},
        "top_l2": top_l2 and {"key": top_l2["key"], "name": top_l2["name"], "m2": top_l2["m2"]},
        "rate": {k: (_r(v, 4) if isinstance(v, float) and k.endswith("per_m2") else v) for k, v in rate.items()},
        "recon": recon,
        "pc_scrap_variance": None if pc_scrap is None else {
            "eur": _r(pc_scrap), "source": "databricks",
            "origin": "product costing value type 070, Measure Scrap Variance (= COPA scrap variance, Cockpit)",
            "diff_vs_waste_cost": _r(waste_eur - pc_scrap)},
        "gaps": [
            {"name": "Workbook waste-reason Pareto", "status": "no source yet",
             "detail": "The workbook has no waste-by-reason sheet (its PARETO sheet ranks cost drivers), so the "
                       "reason split is compared on the total only."},
            {"name": "SFC vs workbook m²", "status": "not reconciled",
             "detail": "SFC records boards sent to sorting (to-be-sorted family) at the time of the event; part of "
                       "them is recovered as good later, which likely explains SFC > workbook sorting loss. "
                       "Not confirmed with the plant."},
        ],
    }


def _seed_scrap(error: str | None) -> dict:
    return {"live": False, "kpis": [], "level1": [], "periods": [], "monthly": [], "recon": [],
            "gaps": [{"name": "SFC waste", "status": "no live scope yet",
                      "detail": error or "No SFC work centres mapped for this plant (mapping scrap.sfc_workcenters)."}]}


def scrap_payload(plant: str | None = None, headers=None) -> dict:
    entry = plants.get(plant)
    seed = plants.seed(entry.id)
    error = None
    try:
        auth = auth_from(headers)
        body = _build(entry.id, fetch(entry.id, auth), seed, pco_rate(entry.id, seed), auth)
    except AuthError:
        raise
    except LiveUnavailable as exc:
        logger.warning("Scrap live data unavailable for %s: %s", entry.id, exc)
        error, body = str(exc), _seed_scrap(str(exc))
    return {
        "plant": {**seed["plant"], "id": entry.id}, "plants": plants.plant_list(),
        "title": f"Scrap · {entry.name.split(' (')[0]}",
        "period": f"calendar {entry.scope.fiscal_year}" if entry.scope else seed.get("period"),
        "source": {"kind": "databricks" if body["live"] else "workbook",
                   "label": "live from synapse-prd.pbi: SFC waste + SAP scrap reporting" if body["live"]
                   else "no live SFC scope", "live_error": error},
        **body,
    }

