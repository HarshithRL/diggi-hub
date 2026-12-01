"""Extract the BLOCKS sheet of the EBP Delfzijl cost workbook into the
cost-blocks page payload (backend/modules/cost/seed/delfzijl_blocks.json).

Dev-time only: needs openpyxl, reads cached values (no recalculation).

    python -I extract_delfzijl_blocks.py "<workbook.xlsx>" delfzijl_blocks.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import openpyxl
from openpyxl.utils import column_index_from_string, get_column_letter

# Seven top-level blocks: value column (subtotal row 3, title row 4). Pct/code column = value col + 2.
BLOCK_COLS = [
    ("A", "ink", "Module: raw-material usage vs target (synthetic and recycled gypsum, paper, additives), packaging use."),
    ("E", "downtime", "Module: gypsum preparation (crushing, calcination) stops and energy per tonne."),
    ("I", "cure", "Module: plasterboard-line downtime and sorting loss (gross vs good m²)."),
    ("M", "scrap", "Module: lamination, recut and sorting-area rework."),
    ("Q", "other", "Indirect charges: overheads, quality, HSE, facilities and support functions."),
    ("U", "logistic", "Logistic charges: plant loading, harbour depots and supply-chain fees."),
    ("Y", "misc", "Miscellaneous variances: inventory differences, revaluation, scrapping, PPA depreciation."),
]
SUPPORT_COLS = ["A", "E", "I"]

# Denominator rows (labels in AC, values in AD) that sit outside the seven blocks:
# transport to customers, purchase price var., occupation var., allocation to inventory, technical claims.
OUTSIDE_ROWS = [14, 15, 16, 18, 21]

NA_FLAG = "#N/A in workbook: cost centre not found in the cost-centre report"


def num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def req(v) -> float:
    n = num(v)
    if n is None:
        raise ValueError(f"expected a number, got {v!r}")
    return n


def shift(col: str, n: int) -> str:
    return get_column_letter(column_index_from_string(col) + n)


def items_in(ws, col: str, first: int, last: int, default_code: str = ""):
    """Item layout: value at row r, label at row r+1, code two columns right of the label."""
    out = []
    for r in range(first, last + 1):
        v = ws[f"{col}{r}"].value
        label = ws[f"{col}{r + 1}"].value
        if label in (None, "") or num(label) is not None:
            continue
        if num(v) is None and v != "#N/A":
            continue
        code = ws[f"{shift(col, 2)}{r + 1}"].value
        name = str(label).strip()
        if name == "#N/A" and code in (None, "") and not num(v):
            continue  # empty lookup row in the workbook
        item = {
            "name": "Unresolved cost centre" if name == "#N/A" else name,
            "code": str(code).strip() if code not in (None, "") else default_code,
            "eur": round(num(v) or 0.0, 2),
            "cell": f"BLOCKS!{col}{r}",
        }
        if name == "#N/A" or v == "#N/A":
            item["flag"] = NA_FLAG
        out.append(item)
    return out


def material_groups(wb) -> dict[str, str]:
    """Plant-local component -> raw-material group list ('Raw materials' sheet, columns I:J)."""
    ws = wb["Raw materials"]
    out = {}
    for r in range(3, ws.max_row + 1):
        g, m = ws[f"I{r}"].value, ws[f"J{r}"].value
        if g and m and g != "Group":
            out[str(m).strip()] = str(g).strip()
    return out


def main(src: str, dst: str):
    wb = openpyxl.load_workbook(src, data_only=True)
    ws = wb["BLOCKS"]
    total = req(ws["AD22"].value)
    period = str(ws["A1"].value).rsplit("YTD", 1)[-1].strip()

    blocks = []
    for i, (col, tone, note) in enumerate(BLOCK_COLS, start=1):
        blocks.append({
            "id": f"b{i}",
            "step": f"BLOCK {i}",
            "name": str(ws[f"{col}4"].value).strip(),
            "eur": round(req(ws[f"{col}3"].value), 2),
            "cell": f"BLOCKS!{col}3",
            "tone": tone,
            "note": note,
            "items": items_in(ws, col, 6, 28, "material group" if col == "A" else ""),
        })

    outside = [{
        "name": str(ws[f"AC{r}"].value).strip(),
        "eur": round(req(ws[f"AD{r}"].value), 2),
        "cell": f"BLOCKS!AD{r}",
    } for r in OUTSIDE_ROWS]

    blocks_total = sum(b["eur"] for b in blocks)
    residual = round(total - blocks_total - sum(o["eur"] for o in outside), 2)
    if abs(residual) >= 1:
        outside.append({
            "name": "Unreconciled",
            "eur": residual,
            "cell": "BLOCKS!AD22 minus blocks and outside items",
            "flag": "Mostly the logistic block sitting EUR 1,500 below P&L logistic charges (CC 7460004209 missing from the cost-centre report).",
        })

    supporting = [{
        "name": str(ws[f"{col}33"].value).strip(),
        "eur": round(req(ws[f"{col}32"].value), 2),
        "items": items_in(ws, col, 34, 48),
    } for col in SUPPORT_COLS]

    months = [{
        "period": str(ws[f"AG{r}"].value),
        "gross_m2": round(req(ws[f"AH{r}"].value), 1),
        "good_m2": round(req(ws[f"AI{r}"].value), 1),
    } for r in range(9, 21)]
    gross, good = req(ws["AH21"].value), req(ws["AI21"].value)
    manufacturing = req(ws["AD12"].value)

    cc_codes = {
        it["code"] for b in blocks for it in b["items"]
        if it["code"].startswith("7460") and it["code"][4:].isdigit()
    }

    payload = {
        "plant": {"id": "delfzijl", "name": "Delfzijl (NL)", "company_code": "7460",
                  "division": "Building Performance", "product": "Plasterboard"},
        "title": "Plant cost blocks · Delfzijl",
        "period": f"YTD {period} · calendar 2025, periods 1–16 · EUR",
        "source": {
            "kind": "workbook",
            "label": 'source: 2025 Cost Analysis [blocks] - EBP Delfzijl, sheet "BLOCKS"',
            "note": "Cached SAP BW extract values; Databricks reconciliation pending.",
        },
        "currency": "EUR",
        "total_cogs": round(total, 2),
        "manufacturing_cost": round(manufacturing, 2),
        "blocks": blocks,
        "outside": outside,
        "supporting": supporting,
        "cost_centres": len(cc_codes),
        "production": {
            "gross_m2": round(gross, 1),
            "good_m2": round(good, 1),
            "sorting_loss_pct": round((1 - good / gross) * 100, 2),
            "manufacturing_cost_per_gross_m2": round(manufacturing / gross, 3),
            "manufacturing_cost_per_good_m2": round(manufacturing / good, 3),
            "months": months,
        },
        "cost_mix": [
            {"name": str(ws[f"AC{r}"].value).strip(), "eur": round(req(ws[f"AD{r}"].value), 2)}
            for r in range(7, 12)
        ],
        "material_groups": material_groups(wb),
        "checks": [
            {"name": "Raw materials: Blocks vs Pareto", "diff_eur": round(num(wb["CHECK"]["F5"].value) or 0, 2)},
            {"name": "Production cost: Blocks vs Pareto", "diff_eur": round(num(wb["CHECK"]["F9"].value) or 0, 2)},
        ],
    }
    Path(dst).write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"total={total:,.2f} blocks={blocks_total:,.2f} residual={residual:,.2f} ccs={len(cc_codes)}")
    for b in blocks:
        s = sum(i["eur"] for i in b["items"])
        print(f"  {b['name']:<32} {b['eur']:>14,.2f}  items={len(b['items'])}  item_sum={s:,.2f}")
    for o in outside:
        print(f"  outside {o['name']:<28} {o['eur']:>14,.2f}")
    for s in supporting:
        print(f"  memo {s['name']:<20} {s['eur']:>14,.2f} items={len(s['items'])} sum={sum(i['eur'] for i in s['items']):,.2f}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
