"""Loss cockpit: monthly loss series for the plant, from the sources Cost Blocks uses.

Sign convention: loss = positive (unfavourable), as in the workbook (cost positive).
Product-costing variance measures and COPA columns are negative when unfavourable,
so they are negated.

Series, per fiscal period of the plant's year:

* ``scrap`` - product-costing scrap variance (value type 070). Equals COPA
  ``Measure Act Scrap Variance`` period by period.
* ``other_mfg`` - the rest of the product-costing Total Manufacturing Variance
  (price, quantity, resource usage, remaining...). Its components add up to the total
  exactly; the total does not reconcile to COPA's variance columns, which the page says.
* ``ppv``, ``occupation``, ``misc`` - COPA P&L variances; their year totals are the
  Cost Blocks "Purchase price var.", "Occupation var." and "Miscellaneous var." figures.
* ``raw`` - raw materials and packaging, actual minus order target (value types 010 vs
  030), by material group. Its year total is the Cost Blocks variance. It overlaps the
  order variances above, so it is shown beside the stack, not added to it.

Sorting loss (gross vs good m²) comes from the workbook's Volume sheet; downtime has no
source yet. Abnormalities: a period is flagged when it is above mean + 3σ of the
earlier periods (at least four of them).
"""

from __future__ import annotations

import logging
import statistics
from collections import defaultdict

from modules.aladdin_v2 import cc_actuals, finance_live, plants
from modules.aladdin_v2.blocks import auth_from, blocks_payload
from platform_databricks import AuthError

logger = logging.getLogger(__name__)

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
STACK = [
    {"id": "scrap", "name": "Scrap variance", "tone": "scrap", "source": "databricks",
     "origin": "product costing, value type 070 · = COPA scrap variance"},
    {"id": "other_mfg", "name": "Other order variances", "tone": "downtime", "source": "databricks",
     "origin": "product costing: total manufacturing variance minus scrap"},
    {"id": "occupation", "name": "Occupation variance", "tone": "occupation", "source": "databricks",
     "origin": "COPA Measure Act Occupation Variance"},
    {"id": "misc", "name": "Miscellaneous variance", "tone": "misc", "source": "databricks",
     "origin": "COPA Measure Act Miscellaneous Varian"},
    {"id": "ppv", "name": "Purchase price variance", "tone": "ppv", "source": "databricks",
     "origin": "COPA Measure Act Price Related Var"},
]
COPA_SERIES = {"ppv": "Measure Act Price Related Var", "occupation": "Measure Act Occupation Variance",
               "misc": "Measure Act Miscellaneous Varian"}
BLOCKS_TIE = {"ppv": ("outside", "Purchase price var."), "occupation": ("outside", "Occupation var."),
              "misc": ("block", "Miscellaneous var.")}
PC_COMPONENTS = {
    "input_price": "Input price variance", "input_qty": "Input quantity variance",
    "resource_usage": "Resource usage variance", "scrap": "Scrap variance",
    "mixed_price": "Mixed price variance", "remaining_input": "Remaining input variance",
    "lot_size": "Lot size variance", "output_price": "Output price variance", "remaining": "Remaining variance",
}
DOWNTIME_GAP = ("No downtime series wired yet. dbx_fact_oee_downtime has no plant 7461 rows. SFC facts are keyed by "
                "work centre (Delfzijl = DE01), not Plant Key, so dbx_fact_sfc_downtime still has to be checked by "
                "DE01; dbx_manufacturing_losses_fact (Plant Key 4801) has monthly SFC T-code hours for 2025.")
VOLUME_GAP = ("Volumes below are the workbook's Volume sheet. SAP dbx_fact_pp_scrap_reporting (plant 7461) and SFC "
              "waste for work centre DE01 are compared on the Scrap page.")


def _r(v: float) -> float:
    return round(v, 2)


def _label(period: str) -> str:
    """'2025003' -> 'Mar'; special periods 013-016 -> 'P13'…"""
    n = int(period[-3:])
    return MONTHS[n - 1] if 1 <= n <= 12 else f"P{n}"


def _abnormal(series: dict, periods: list[str], sid: str, name: str, unit: str = "€", labels=None) -> list[dict]:
    label = labels.get if labels else _label
    vals = [series.get(p, 0.0) for p in periods]
    out = []
    for i in range(4, len(vals)):
        base = vals[:i]
        mean, sd = statistics.mean(base), statistics.pstdev(base)
        if sd <= 0:
            continue
        z = (vals[i] - mean) / sd
        out.append({"series": sid, "name": name, "period": periods[i], "label": label(periods[i]),
                    "value": _r(vals[i]), "mean": _r(mean), "sigma": _r(sd), "z": round(z, 2),
                    "limit": _r(mean + 3 * sd), "abnormal": vals[i] > mean + 3 * sd, "unit": unit})
    return out


def _seed_cockpit(blocks: dict, error: str | None) -> dict:
    return {"live": False, "periods": [], "series": [], "kpis": [], "alerts": [], "top": [],
            "gaps": [{"name": "Monthly loss series", "status": "no live scope yet",
                      "detail": error or "This plant has no reconciled Databricks scope in plants.py."}]}


def _live_cockpit(plant: str, blocks: dict, auth: dict) -> dict:
    data = finance_live.fetch(plant, auth)
    groups = blocks.get("material_groups", {})
    m = plants.mapping(plant)
    named = list(m.get("raw_item_groups", {}).values())

    periods = sorted({*data["pc_var"], *data["copa_by_period"], *(r["period"] for r in data["pc"])})
    values: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for p, v in data["pc_var"].items():
        values["scrap"][p] = -v["scrap"]
        values["other_mfg"][p] = -(v["total"] - v["scrap"])
    for p, cols in data["copa_by_period"].items():
        for sid, col in COPA_SERIES.items():
            values[sid][p] = -cols.get(col, 0.0)
        values["copa_scrap"][p] = -cols.get("Measure Act Scrap Variance", 0.0)
    raw_groups: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for r in data["pc"]:
        if r["ce"] in finance_live.RAW_ELEMENTS:
            g = finance_live.raw_group(groups, r["comp"])
            g = g if g in named else "Other raw materials"
        elif r["ce"] == finance_live.PACKAGING_ELEMENT:
            g = "Packaging"
        else:
            continue
        diff = r["actual"] - r["target"]
        raw_groups[g][r["period"]] += diff
        values["raw"][r["period"]] += diff

    # Only periods with postings in at least one stacked series are charted.
    periods = [p for p in periods if any(abs(values[s["id"]].get(p, 0)) >= 1 for s in STACK)]
    total = {p: sum(values[s["id"]].get(p, 0.0) for s in STACK) for p in periods}

    # --- ties back to Cost Blocks
    ties = []
    by_name = {b["name"]: b for b in blocks["blocks"]}
    outside = {o["name"]: o for o in blocks["outside"]}
    for sid, (kind, name) in BLOCKS_TIE.items():
        ref = (outside.get(name) if kind == "outside" else by_name.get(name)) or {}
        ytd = sum(values[sid].values())
        ties.append({"series": sid, "cost_blocks": name, "cockpit_eur": _r(ytd), "blocks_eur": ref.get("eur"),
                     "diff_eur": _r(ytd - ref["eur"]) if ref else None})
    raw_block = blocks["blocks"][0]
    raw_ref = sum(i.get("variance_eur", 0.0) for i in raw_block["items"])
    ties.append({"series": "raw", "cost_blocks": f"{raw_block['name']} (actual − target)",
                 "cockpit_eur": _r(sum(values["raw"].values())), "blocks_eur": _r(raw_ref),
                 "diff_eur": _r(sum(values["raw"].values()) - raw_ref)})
    scrap_copa = sum(values["copa_scrap"].values())
    scrap_pc = sum(values["scrap"].values())
    tmv = -sum(v["total"] for v in data["pc_var"].values())
    copa_mfg = -sum(data["copa"].get(c, 0.0) for c in finance_live.COPA_VARIANCES)
    checks = [
        {"name": "Scrap variance: product costing vs COPA", "a_eur": _r(scrap_pc), "b_eur": _r(scrap_copa),
         "diff_eur": _r(scrap_pc - scrap_copa), "reconciles": abs(scrap_pc - scrap_copa) < 1},
        {"name": "Total manufacturing variance: product costing vs COPA variance columns", "a_eur": _r(tmv),
         "b_eur": _r(copa_mfg), "diff_eur": _r(tmv - copa_mfg), "reconciles": abs(tmv - copa_mfg) < 1,
         "note": "Does not reconcile. Input-quantity and resource-usage variances match COPA only under "
                 "product-costing currency type 70; the rest is still open with finance."},
        {"name": "Order variance components add up to the total", "a_eur": _r(tmv),
         "b_eur": _r(-sum(v[k] for v in data["pc_var"].values() for k in PC_COMPONENTS)),
         "diff_eur": _r(tmv + sum(v[k] for v in data["pc_var"].values() for k in PC_COMPONENTS)),
         "reconciles": abs(tmv + sum(v[k] for v in data["pc_var"].values() for k in PC_COMPONENTS)) < 1},
    ]

    # --- KPIs
    last, prev = periods[-1], periods[-4:-1]
    prev_avg = statistics.mean(total[p] for p in prev) if prev else 0.0
    ytd = sum(total.values())
    n = len([p for p in periods if int(p[-3:]) <= 12])
    annual = ytd * 12 / n if n else ytd
    conversion = blocks["total_cogs"] - raw_block["eur"]
    delta = total[last] - prev_avg if prev else None
    kpis = [
        {"label": f"Net variance loss · {_label(last)}", "value": _r(total[last]),
         "delta": (f"{'+' if delta >= 0 else '−'}€{abs(delta) / 1e3:,.0f}k vs 3-period avg "
                   f"({'−' if prev_avg < 0 else ''}€{abs(prev_avg) / 1e3:,.0f}k)" if delta is not None else ""),
         "tone": "up" if delta and delta > 0 else "down", "sub": "Order variances + P&L variances",
         "source": "databricks"},
        {"label": "Year to date", "value": _r(ytd), "delta": f"{len(periods)} periods",
         "tone": "mute", "sub": f"Scrap €{scrap_pc / 1e3:,.0f}k · PPV €{sum(values['ppv'].values()) / 1e3:,.0f}k",
         "source": "databricks"},
        {"label": "Scrap variance · YTD", "value": _r(scrap_pc), "series": "scrap",
         "delta": (f"= COPA (€{abs(checks[0]['diff_eur']):.2f} apart)" if checks[0]["reconciles"]
                   else f"COPA differs €{checks[0]['diff_eur']:,.0f}"),
         "tone": "mute", "sub": "Product costing, value type 070", "source": "databricks"},
        {"label": "Raw materials vs target · YTD", "value": _r(sum(values["raw"].values())), "series": "material",
         "delta": "below target" if sum(values["raw"].values()) < 0 else "above target",
         "tone": "down" if sum(values["raw"].values()) < 0 else "up",
         "sub": "Ties to Cost Blocks · overlaps order variances", "source": "databricks"},
        {"label": "Annualised loss", "value": _r(annual),
         "delta": f"{annual / conversion * 100:.1f}% of conversion cost", "tone": "mute",
         "sub": f"Conversion cost €{conversion / 1e6:.2f}M = COGS − block 1 (Cost Blocks)", "source": "derived"},
    ]

    # --- abnormalities
    scans = []
    for s in STACK:
        scans += _abnormal(values[s["id"]], periods, s["id"], s["name"])
    for g, series in raw_groups.items():
        scans += _abnormal(series, periods, "raw", f"Raw materials · {g}")
    flagged = [a for a in scans if a["abnormal"]]
    watch = sorted((a for a in scans if not a["abnormal"] and a["z"] > 1.5), key=lambda a: -a["z"])
    alerts = []
    for a in sorted(flagged, key=lambda a: -a["z"]):
        alerts.append({**a, "tone": "high", "sev": "Abnormal · above 3σ",
                       "title": f"{a['name']} in {a['label']}",
                       "body": f"€{a['value'] / 1e3:,.0f}k vs mean €{a['mean'] / 1e3:,.0f}k of the earlier periods "
                               f"(limit €{a['limit'] / 1e3:,.0f}k, z = {a['z']:.1f})."})
    seen = {a["series"] + a["name"] for a in alerts}
    for a in watch:
        if len(alerts) >= 4:
            break
        if a["series"] + a["name"] in seen:
            continue
        seen.add(a["series"] + a["name"])
        alerts.append({**a, "tone": "watch", "sev": f"Watch · z = {a['z']:.1f}, below 3σ",
                       "title": f"{a['name']} in {a['label']}",
                       "body": f"€{a['value'] / 1e3:,.0f}k vs mean €{a['mean'] / 1e3:,.0f}k "
                               f"(3σ limit €{a['limit'] / 1e3:,.0f}k). Not abnormal yet."})

    # --- top losses YTD (non-overlapping causes that sum to the stack total)
    causes = [{"name": label, "type": "Order variance", "series": "scrap" if k == "scrap" else "downtime",
               "by_period": {p: -v.get(k, 0.0) for p, v in data["pc_var"].items()}}
              for k, label in PC_COMPONENTS.items()]
    causes += [{"name": s["name"], "type": "P&L variance", "series": s["tone"], "by_period": dict(values[s["id"]])}
               for s in STACK if s["id"] in COPA_SERIES]
    top = []
    for c in causes:
        eur = sum(c["by_period"].values())
        recent = [c["by_period"].get(p, 0.0) for p in periods[-3:]]
        before = [c["by_period"].get(p, 0.0) for p in periods[-6:-3]]
        trend = statistics.mean(recent) - statistics.mean(before) if before else 0.0
        top.append({"name": c["name"], "type": c["type"], "series": c["series"], "eur": _r(eur),
                    "trend_eur": _r(trend)})
    top = sorted((t for t in top if t["eur"] > 0), key=lambda t: -t["eur"])[:5]
    peak = max((t["eur"] for t in top), default=1)
    for i, t in enumerate(top, 1):
        t["rank"] = i
        t["pct"] = round(t["eur"] / peak * 100)

    sorting = None
    prod = blocks.get("production")
    if prod and prod.get("months"):
        sorting = {"source": "workbook", "note": VOLUME_GAP, "months": [
            {"period": mo["period"], "label": MONTHS[int(mo["period"][:3]) - 1] if int(mo["period"][:3]) <= 12
             else mo["period"][:3],
             "gross_m2": mo["gross_m2"], "good_m2": mo["good_m2"],
             "loss_pct": round((mo["gross_m2"] - mo["good_m2"]) / mo["gross_m2"] * 100, 2) if mo["gross_m2"] else 0}
            for mo in prod["months"]]}
        sorting["abnormal"] = _abnormal({mo["period"]: mo["loss_pct"] for mo in sorting["months"]},
                                        [mo["period"] for mo in sorting["months"]], "sorting", "Sorting loss", "%",
                                        labels={mo["period"]: mo["label"] for mo in sorting["months"]})

    return {
        "live": True,
        "periods": [{"id": p, "label": _label(p), "year_end": int(p[-3:]) > 12} for p in periods],
        "series": [{**s, "values": {p: _r(values[s["id"]].get(p, 0.0)) for p in periods},
                    "ytd": _r(sum(values[s["id"]].get(p, 0.0) for p in periods))} for s in STACK],
        "total": {p: _r(v) for p, v in total.items()},
        "raw": {"source": "databricks", "origin": "product costing 010 − 030, cost elements 6000000300/301/310",
                "values": {p: _r(values["raw"].get(p, 0.0)) for p in periods},
                "groups": [{"name": g, "values": {p: _r(v.get(p, 0.0)) for p in periods}, "ytd": _r(sum(v.values()))}
                           for g, v in sorted(raw_groups.items(), key=lambda kv: sum(kv[1].values()))]},
        "sorting": sorting,
        "kpis": kpis, "alerts": alerts, "scanned": len(scans), "flagged": len(flagged),
        "top": top, "ties": ties, "checks": checks,
        "conversion_cost": _r(conversion),
        "gaps": [
            {"name": "Downtime", "status": "no source yet", "detail": DOWNTIME_GAP},
            {"name": "Sorting loss (gross vs good m²)", "status": "workbook only", "detail": VOLUME_GAP},
        ],
    }


def cockpit_payload(plant: str | None = None, headers=None) -> dict:
    entry = plants.get(plant)
    blocks = blocks_payload(entry.id, headers=headers)
    error = blocks["source"].get("live_error")
    if entry.live and not error:
        try:
            c = _live_cockpit(entry.id, blocks, auth_from(headers))
        except AuthError:
            raise
        except cc_actuals.LiveUnavailable as exc:
            logger.warning("Cockpit live data unavailable for %s: %s", entry.id, exc)
            error, c = str(exc), _seed_cockpit(blocks, str(exc))
    else:
        c = _seed_cockpit(blocks, error)
    return {
        "plant": blocks["plant"], "plants": blocks["plants"],
        "title": f"Loss cockpit · {blocks['plant']['name'].split(' (')[0]}",
        "period": blocks["period"],
        "source": {"kind": "databricks" if c["live"] else "workbook",
                   "label": ("live from synapse-prd.pbi: product costing (plant "
                             f"{entry.scope.pc_plant}) and COPA, monthly" if c["live"] else blocks["source"]["label"]),
                   "live_error": error},
        "total_cogs": blocks["total_cogs"],
        **c,
    }
