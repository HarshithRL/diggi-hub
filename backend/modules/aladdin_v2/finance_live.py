"""Live raw-material, manufacturing-mix and P&L lines for the cost-blocks page.

Two sources, both reconciled to the Delfzijl 2025 workbook to the cent:

* ``dbx_fact_product_costing_combined_actuals_period_end_closing`` (plant 7461):
  actual = SUM(``Measure Amount in EUR``) for reporting value type ``010`` over
  both debit and credit sides; target = value type ``030``. Raw materials are
  cost elements 6000000300/301 split by ``Bill Of Material Component`` through
  the plant's material-group list; packaging is 6000000310; labour, machine,
  electricity and gas are activity cost elements 9010000001/5/6/7.
* ``dbx_fact_copa_lineitem`` (company key 39, currency type 10): P&L lines are
  the named ``Measure Act`` columns summed over every record type. The workbook
  shows them with the opposite sign (cost positive).
"""

from __future__ import annotations

import logging
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from modules.aladdin_v2 import plants
from modules.aladdin_v2.cc_actuals import LiveUnavailable, auth_key, cached, run_query
from modules.aladdin_v2.plants import LiveScope

logger = logging.getLogger(__name__)

PC_TABLE = "`synapse-prd`.pbi.dbx_fact_product_costing_combined_actuals_period_end_closing"
COPA_TABLE = "`synapse-prd`.pbi.dbx_fact_copa_lineitem"
PC_LABEL = "dbx_fact_product_costing_combined_actuals_period_end_closing"
COPA_LABEL = "dbx_fact_copa_lineitem"

RAW_ELEMENTS = ("6000000300", "6000000301")
PACKAGING_ELEMENT = "6000000310"
ACTIVITY_ELEMENTS = {"9010000001": "Labour", "9010000005": "Machine",
                     "9010000006": "Electricity", "9010000007": "Gas"}

# Product-costing order variances (value type 070). Their sum equals Total Manufacturing Variance.
PC_VARIANCES = {
    "total": "Measure Total Manufacturing Variance in EUR",
    "scrap": "Measure Scrap Variance in EUR",
    "input_qty": "Measure Input Quantity Variance in EUR",
    "resource_usage": "Measure Resource Usage Variance in EUR",
    "input_price": "Measure Input Price Variance in EUR",
    "mixed_price": "Measure Mixed Price Variance in EUR",
    "remaining_input": "Measure Remaining Input Variance in EUR",
    "lot_size": "Measure Lot Size Variance in EUR",
    "output_price": "Measure Output Price Variance in EUR",
    "remaining": "Measure Remaining Variance in EUR",
}
# COPA columns the cockpit reads besides the P&L lines in the mapping file.
COPA_VARIANCES = ("Measure Act Scrap Variance", "Measure Act Input Qty Va Mat", "Measure Act Input Qty Va CC",
                  "Measure Act Resce Usag Var Mat", "Measure Act Resce Usag Var CC",
                  "Measure Act Input Price Var Mat", "Measure Act Input Price Var CC",
                  "Measure Act Mixed Price Variance", "Measure Act Remaing Variance")


def _m(plant: str) -> dict:
    return plants.mapping(plant)


def copa_columns(plant: str) -> list[str]:
    m = _m(plant)
    return sorted({*m.get("copa_outside", {}).values(),
                   *(c for cs in m.get("copa_blocks", {}).values() for c in cs), *COPA_VARIANCES})


def _pc_sql(s: LiveScope) -> str:
    elements = ", ".join(f"'{e}'" for e in (*RAW_ELEMENTS, PACKAGING_ELEMENT, *ACTIVITY_ELEMENTS))
    raw = ", ".join(f"'{e}'" for e in RAW_ELEMENTS)
    return f"""
SELECT `Fiscal Year Period` AS fyp,
       `Cost Element` AS ce,
       CASE WHEN `Cost Element` IN ({raw}) THEN LTRIM('0', `Bill Of Material Component`) END AS comp,
       SUM(CASE WHEN `Reporting Value Type` = '010' THEN `Measure Amount in EUR` ELSE 0 END) AS actual_eur,
       SUM(CASE WHEN `Reporting Value Type` = '030' THEN `Measure Amount in EUR` ELSE 0 END) AS target_eur
FROM {PC_TABLE}
WHERE Plant = '{s.pc_plant}'
  AND `Fiscal Year Period` LIKE '{s.fiscal_year}%'
  AND `Currency Type` = '{s.pc_currency_type}'
  AND `Cost Element` IN ({elements})
GROUP BY 1, 2, 3
"""


def _pc_var_sql(s: LiveScope) -> str:
    """Order variances (value type 070) per period, all cost elements."""
    var = ",\n       ".join(f"SUM(`{c}`) AS var_{k}" for k, c in PC_VARIANCES.items())
    return f"""
SELECT `Fiscal Year Period` AS fyp,
       {var}
FROM {PC_TABLE}
WHERE Plant = '{s.pc_plant}'
  AND `Fiscal Year Period` LIKE '{s.fiscal_year}%'
  AND `Currency Type` = '{s.pc_currency_type}'
  AND `Reporting Value Type` = '070'
GROUP BY 1
"""


def _copa_sql(s: LiveScope, cols: list[str]) -> str:
    sums = ",\n       ".join(f"SUM(`{c}`) AS `{c}`" for c in cols)
    return f"""
SELECT `Period Year Month` AS period,
       {sums}
FROM {COPA_TABLE}
WHERE `Company Key` = {int(s.company_key)}
  AND `Fiscal Year` = '{s.fiscal_year}'
  AND `Currency Type` = '{s.currency_type}'
GROUP BY 1
"""


def fetch(plant: str, auth: dict) -> dict:
    """Product costing rows per period/element/component and COPA columns per period, plus totals."""
    p = plants.get(plant)
    if not p.live:
        raise LiveUnavailable(f"No live finance scope for plant '{plant}'")
    s = p.scope
    cols = copa_columns(plant)

    def load():
        with ThreadPoolExecutor(max_workers=3) as pool:
            jobs = [pool.submit(run_query, auth, q) for q in (_pc_sql(s), _pc_var_sql(s), _copa_sql(s, cols))]
            pc_rows, var_rows, copa_rows = (j.result() for j in jobs)
        pc = [{"period": r["fyp"], "ce": r["ce"], "comp": r["comp"],
               "actual": float(r["actual_eur"] or 0), "target": float(r["target_eur"] or 0)} for r in pc_rows]
        pc_var = {r["fyp"]: {k: float(r[f"var_{k}"] or 0) for k in PC_VARIANCES} for r in var_rows}
        copa_by_period = {r["period"]: {c: float(r[c] or 0) for c in cols} for r in copa_rows}
        totals = {c: sum(v[c] for v in copa_by_period.values()) for c in cols}
        return {"pc": pc, "pc_var": pc_var, "copa": totals, "copa_by_period": copa_by_period}

    return cached(f"finance:{plant}:{auth_key(auth)}", load)


def _set_live(item: dict, value: float, source: str, findings: list, block: str) -> None:
    value = round(value, 2)
    diff = round(value - item["eur"], 2)
    if abs(diff) >= 1:
        findings.append({"block": block, "item": item["name"], "cell": item.get("cell", ""),
                         "workbook_eur": item["eur"], "databricks_eur": value, "diff_eur": diff})
    item.update({"workbook_eur": item["eur"], "eur": value, "diff_eur": diff, "source": source})


def raw_group(groups: dict, comp: str | None) -> str:
    return groups.get(comp or "", "")


def overlay(p: dict, data: dict, plant: str) -> dict:
    m = _m(plant)
    raw_item_group = m.get("raw_item_groups", {})
    raw_other_cell, packaging_cell = m.get("raw_other_cell"), m.get("packaging_cell")
    copa_blocks, copa_outside = m.get("copa_blocks", {}), m.get("copa_outside", {})
    groups = p.get("material_groups", {})
    rec = p.setdefault("reconciliation", {"items_mapped": 0, "items_matched": 0, "findings": []})
    findings = rec["findings"]
    before = len(findings)
    mapped = 0

    # --- product costing: raw materials by group, packaging, activity mix
    by_group: dict[str, float] = defaultdict(float)
    target_by_group: dict[str, float] = defaultdict(float)
    by_element: dict[str, float] = defaultdict(float)
    target_by_element: dict[str, float] = defaultdict(float)
    for r in data["pc"]:
        by_element[r["ce"]] += r["actual"]
        target_by_element[r["ce"]] += r["target"]
        if r["ce"] in RAW_ELEMENTS:
            g = raw_group(groups, r["comp"])
            by_group[g] += r["actual"]
            target_by_group[g] += r["target"]

    raw_block = next(b for b in p["blocks"] if b["id"] == "b1")
    named = set(raw_item_group.values())
    for item in raw_block["items"]:
        cell = item.get("cell", "").split("!")[-1]
        if cell in raw_item_group:
            g = raw_item_group[cell]
            value, target = by_group[g], target_by_group[g]
        elif cell == raw_other_cell:
            value = sum(v for g, v in by_group.items() if g not in named)
            target = sum(v for g, v in target_by_group.items() if g not in named)
        elif cell == packaging_cell:
            value, target = by_element[PACKAGING_ELEMENT], target_by_element[PACKAGING_ELEMENT]
        else:
            continue
        _set_live(item, value, "databricks", findings, raw_block["name"])
        item["target_eur"] = round(target, 2)
        item["variance_eur"] = round(value - target, 2)
        mapped += 1
    if all(i.get("source") == "databricks" for i in raw_block["items"]):
        raw_block["workbook_eur"] = raw_block["eur"]
        raw_block["eur"] = round(sum(i["eur"] for i in raw_block["items"]), 2)
        raw_block["source"] = "databricks"

    mix = {c["name"]: c for c in p.get("cost_mix", [])}
    raw_total = sum(by_element[e] for e in RAW_ELEMENTS) + by_element[PACKAGING_ELEMENT]
    live_mix = {"Raw materials + packaging": raw_total,
                **{name: by_element[ce] for ce, name in ACTIVITY_ELEMENTS.items()}}
    for name, value in live_mix.items():
        if name in mix:
            _set_live(mix[name], value, "databricks", findings, "Manufacturing cost mix")
            mapped += 1

    # --- COPA: P&L block totals and outside lines (workbook sign = minus COPA)
    copa = data["copa"]
    for block in p["blocks"]:
        cols = copa_blocks.get(block["name"])
        if not cols:
            continue
        value = -sum(copa.get(c, 0.0) for c in cols)
        block["pnl_eur"] = round(value, 2)
        mapped += 1
        if block["name"] == "Miscellaneous var.":
            _set_live(block, value, block.get("source", "mixed"), findings, "P&L")
            residual = next((i for i in block["items"] if i.get("source") == "derived"), None)
            if residual is not None:
                others = sum(i["eur"] for i in block["items"] if i is not residual)
                residual["eur"] = round(block["eur"] - others, 2)
                residual["diff_eur"] = round(residual["eur"] - residual.get("workbook_eur", residual["eur"]), 2)
                residual["source"] = "databricks"
                block["source"] = "databricks"
        elif abs(block["eur"] - value) >= 1:
            findings.append({"block": block["name"], "item": f"{block['name']} (P&L check)", "cell": "",
                             "workbook_eur": block["eur"], "databricks_eur": round(value, 2),
                             "diff_eur": round(value - block["eur"], 2)})
    for o in p["outside"]:
        col = copa_outside.get(o["name"])
        if col:
            _set_live(o, -copa.get(col, 0.0), "databricks", findings, "Outside the blocks")
            mapped += 1

    rec["items_mapped"] += mapped
    rec["items_matched"] += mapped - (len(findings) - before)
    rec.setdefault("sources", []).extend([PC_LABEL, COPA_LABEL])

    # Denominator and production ratios follow the live numbers.
    p["workbook_total_cogs"] = p["total_cogs"]
    p["total_cogs"] = round(sum(b["eur"] for b in p["blocks"])
                            + sum(o["eur"] for o in p["outside"] if o["name"] != "Unreconciled"), 2)
    manufacturing = round(sum(b["eur"] for b in p["blocks"][:4]), 2)
    p["manufacturing_cost"] = manufacturing
    prod = p.get("production")
    if prod:
        prod["manufacturing_cost_per_gross_m2"] = round(manufacturing / prod["gross_m2"], 3)
        prod["manufacturing_cost_per_good_m2"] = round(manufacturing / prod["good_m2"], 3)
    return p
