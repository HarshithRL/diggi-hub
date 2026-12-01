"""Page payload -> what the model reads. Pure functions, no I/O.

Each summarizer returns (content, artifact). `content` is compact JSON for the model, capped at
MAX_CHARS. `artifact` never reaches the model: it carries the sources and the table the chat shows,
both built here from data, so the model never authors a figure on screen. Lineage (`source`) is kept
on every figure.
"""

from __future__ import annotations

import json

MAX_CHARS = 6000
# Artifacts may carry "table_priority" (default 1); the chat shows the highest-priority table of the turn,
# the latest one on a tie.


def dumps(obj) -> str:
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False, default=str)


def compact(obj: dict, limit: int = MAX_CHARS) -> str:
    """JSON under `limit` characters: halve the longest lists until it fits, and say so."""
    text = dumps(obj)
    if len(text) <= limit:
        return text
    obj = json.loads(text)
    obj["truncated"] = True
    for _ in range(40):
        lists = _lists(obj)
        if not lists:
            break
        parent, key, items = max(lists, key=lambda t: len(dumps(t[2])))
        if len(items) <= 1:
            break
        parent[key] = items[: max(1, len(items) // 2)]
        text = dumps(obj)
        if len(text) <= limit:
            return text
    return text[:limit]


def _lists(node, out=None):
    out = [] if out is None else out
    if isinstance(node, dict):
        for k, v in node.items():
            if isinstance(v, list):
                out.append((node, k, v))
            _lists(v, out)
    elif isinstance(node, list):
        for v in node:
            _lists(v, out)
    return out


def eur(v) -> str:
    if v is None:
        return "—"
    v = float(v)
    sign = "−" if v < 0 else ""
    a = abs(v)
    if a >= 1e6:
        return f"{sign}€{a / 1e6:,.2f}M"
    if a >= 1e3:
        return f"{sign}€{a / 1e3:,.1f}k"
    return f"{sign}€{a:,.0f}"


def num(v, unit="") -> str:
    if v is None:
        return "—"
    return f"{float(v):,.0f}{unit}"


def pct(v) -> str:
    return "—" if v is None else f"{float(v):.2f}%"


def _plant(p: dict) -> dict:
    plant = p.get("plant") or {}
    return {"id": plant.get("id"), "name": plant.get("name")}


def _source(p: dict) -> dict:
    s = p.get("source") or {}
    if isinstance(s, dict):
        return {k: s.get(k) for k in ("kind", "label", "live_error") if s.get(k)}
    return {"label": s}


def _link(label: str, path: str, p: dict) -> dict:
    pid = _plant(p)["id"]
    name = (_plant(p)["name"] or "").split(" (")[0]
    return {"label": f"{label} · {name}" if name else label, "to": f"{path}?plant={pid}" if pid else path}


def _gaps(p: dict) -> list:
    return [{"name": g.get("name"), "status": g.get("status"), "detail": g.get("detail")} for g in p.get("gaps") or []]


def unavailable(p: dict, label: str, path: str) -> tuple[str, dict]:
    body = {"available": False, "plant": _plant(p), "error": p.get("error"), "source": _source(p), "gaps": _gaps(p)}
    return compact(body), {"sources": [_link(label, path, p)], "table": None}


# --- cockpit ---------------------------------------------------------------------------------------

RANGES = {"latest": 1, "3": 3, "year": None}


def cockpit(p: dict, period_range: str = "year") -> tuple[str, dict]:
    if not p.get("live"):
        return unavailable(p, "Cockpit", "/aladdin-v2")
    periods = p.get("periods") or []
    n = RANGES.get(period_range, None)
    chosen = periods[-n:] if n else periods
    ids = [x["id"] for x in chosen]
    label = {x["id"]: x["label"] for x in periods}
    alerts = [{"title": a.get("title"), "severity": a.get("sev"), "series": a.get("series"), "period": a.get("label"),
               "value_eur": a.get("value"), "mean_eur": a.get("mean"), "limit_eur": a.get("limit"), "z": a.get("z")}
              for a in (p.get("alerts") or [])[:4]]
    ties = p.get("ties") or []
    body = {
        "plant": _plant(p), "period": p.get("period"), "source": _source(p), "range": period_range,
        "periods_shown": [label[i] for i in ids],
        "kpis": [{k: kpi.get(k) for k in ("label", "value", "delta", "sub", "source")} for kpi in p.get("kpis") or []],
        "series": [{"id": s["id"], "name": s["name"], "source": s.get("source"), "ytd_eur": s.get("ytd"),
                    "by_period_eur": {label[i]: s["values"].get(i) for i in ids}} for s in p.get("series") or []],
        "raw_materials_vs_target": {"ytd_eur": sum((p.get("raw") or {}).get("values", {}).values()) if p.get("raw")
                                    else None,
                                    "groups": [{"name": g["name"], "ytd_eur": g["ytd"]}
                                               for g in (p.get("raw") or {}).get("groups", [])],
                                    "source": (p.get("raw") or {}).get("source")},
        "alerts": alerts, "alerts_scanned": p.get("scanned"), "alerts_flagged": p.get("flagged"),
        "top_losses": [{k: t.get(k) for k in ("rank", "name", "type", "eur", "trend_eur")} for t in p.get("top") or []],
        "ties_to_cost_blocks": {"count": len(ties),
                                "within_1_eur": sum(1 for t in ties if t.get("diff_eur") is not None
                                                    and abs(t["diff_eur"]) < 1),
                                "largest_gaps": sorted(({"series": t["series"], "diff_eur": t["diff_eur"]}
                                                        for t in ties if t.get("diff_eur") is not None),
                                                       key=lambda t: -abs(t["diff_eur"]))[:3]},
        "checks": [{k: c.get(k) for k in ("name", "reconciles", "diff_eur", "note")} for c in p.get("checks") or []],
        "conversion_cost_eur": p.get("conversion_cost"), "total_cogs_eur": p.get("total_cogs"), "gaps": _gaps(p),
    }
    if alerts:
        table = {"head": ["Alert", "Period", "Value", "Mean, earlier", "3σ limit", "z"],
                 "rows": [[a["title"] or "", a["period"] or "", eur(a["value_eur"]), eur(a["mean_eur"]),
                           eur(a["limit_eur"]), "—" if a["z"] is None else f"{a['z']:.1f}"] for a in alerts]}
    else:
        table = {"head": ["Rank", "Loss", "Type", "YTD", "Trend"],
                 "rows": [[str(t.get("rank")), t.get("name") or "", t.get("type") or "", eur(t.get("eur")),
                           eur(t.get("trend_eur"))] for t in p.get("top") or []]} if p.get("top") else None
    return compact(body), {"sources": [_link("Cockpit", "/aladdin-v2", p)], "table": table}


# --- cost blocks -----------------------------------------------------------------------------------

def blocks(p: dict, block_id: str | None = None) -> tuple[str, dict]:
    base = {"plant": _plant(p), "period": p.get("period"), "source": _source(p), "currency": p.get("currency", "EUR"),
            "total_cogs_eur": p.get("total_cogs")}
    if block_id:
        block = next((b for b in p.get("blocks") or [] if b.get("id") == block_id), None)
        if block is None:
            known = ", ".join(f"{b['id']} {b['name']}" for b in p.get("blocks") or [])
            raise ValueError(f"Unknown cost block {block_id!r}. Known blocks: {known}.")
        items = sorted(block.get("items") or [], key=lambda i: -abs(i.get("eur") or 0))[:25]
        body = {**base, "block": {k: block.get(k) for k in ("id", "step", "name", "eur", "pct", "source", "note")},
                "items": [{k: i.get(k) for k in ("name", "code", "eur", "pct", "source", "target_eur", "variance_eur",
                                                 "diff_eur", "flag") if i.get(k) is not None} for i in items]}
        table = {"head": ["Item", "Code", "€", "% COGS", "Source"],
                 "rows": [[i.get("name") or "", str(i.get("code") or ""), eur(i.get("eur")), pct(i.get("pct")),
                           i.get("source") or ""] for i in items]}
    else:
        rec = p.get("reconciliation") or {}
        prod = p.get("production") or {}
        body = {**base,
                "blocks": [{"id": b["id"], "name": b["name"], "eur": b.get("eur"), "pct": b.get("pct"),
                            "source": b.get("source"), "items": len(b.get("items") or [])} for b in p.get("blocks") or []],
                "outside": [{k: o.get(k) for k in ("name", "eur", "pct", "source")} for o in p.get("outside") or []],
                "production": {k: prod.get(k) for k in ("gross_m2", "good_m2", "sorting_loss_pct",
                                                         "manufacturing_cost_per_gross_m2",
                                                         "manufacturing_cost_per_good_m2") if prod.get(k) is not None},
                "reconciliation": {"items_mapped": rec.get("items_mapped"), "items_matched": rec.get("items_matched"),
                                   "findings": (rec.get("findings") or [])[:5]} if rec else None,
                "insights": [f"{i.get('lead', '')}{i.get('rest', '')}" for i in (p.get("insights") or [])[:3]]}
        table = {"head": ["Block", "€", "% COGS", "Source"],
                 "rows": [[f"{b.get('step', '')} {b['name']}".strip(), eur(b.get("eur")), pct(b.get("pct")),
                           b.get("source") or ""] for b in p.get("blocks") or []]}
    return compact(body), {"sources": [_link("Cost blocks", "/aladdin-v2/blocks", p)], "table": table}


# --- matrix ----------------------------------------------------------------------------------------

def matrix(p: dict, block_id: str | None = None) -> tuple[str, dict]:
    cols = [{"id": c["id"], "name": c["name"], "source": c.get("source")} for c in p.get("columns") or []]
    names = {c["id"]: c["name"] for c in cols}
    base = {"plant": _plant(p), "period": p.get("period"), "source": _source(p), "columns": cols,
            "totals_eur": {names.get(k, k): v for k, v in (p.get("totals") or {}).items()},
            "tie_to_cost_blocks": p.get("tie"), "kpis": [{k: x.get(k) for k in ("label", "value", "sub", "source")}
                                                        for x in p.get("kpis") or []], "gaps": _gaps(p)}
    blocks_ = p.get("blocks") or []
    if block_id:
        block = next((b for b in blocks_ if b.get("id") == block_id), None)
        if block is None:
            raise ValueError(f"Unknown cost block {block_id!r}. Known blocks: {', '.join(b['id'] for b in blocks_)}.")
        rows = sorted(block.get("rows") or [], key=lambda r: -abs(r.get("total") or 0))[:20]
        body = {**base, "block": {k: block.get(k) for k in ("id", "name", "total", "pct_plant", "source")},
                "rows": [{"name": r.get("name"), "code": r.get("code"), "total_eur": r.get("total"),
                          "source": r.get("source"),
                          "by_type_eur": {names.get(k, k): v for k, v in (r.get("cells") or {}).items() if v}}
                         for r in rows]}
        table = {"head": ["Row", "Code", "Total", "Source"],
                 "rows": [[r.get("name") or "", str(r.get("code") or ""), eur(r.get("total")), r.get("source") or ""]
                          for r in rows]}
    else:
        body = {**base, "blocks": [{k: b.get(k) for k in ("id", "name", "total", "pct_plant", "source")}
                                   for b in blocks_]}
        table = {"head": ["Block", "Total", "% of plant", "Source"],
                 "rows": [[b.get("name") or "", eur(b.get("total")), pct(b.get("pct_plant")), b.get("source") or ""]
                          for b in blocks_]}
    return compact(body), {"sources": [_link("Matrix", "/aladdin-v2/matrix", p)], "table": table}


# --- scrap -----------------------------------------------------------------------------------------

def scrap(p: dict, level1: str | None = None) -> tuple[str, dict]:
    if not p.get("live"):
        return unavailable(p, "Scrap", "/aladdin-v2/scrap")
    nodes = p.get("level1") or []
    rate = p.get("rate") or {}
    base = {"plant": _plant(p), "period": p.get("period"), "source": _source(p),
            "kpis": [{k: x.get(k) for k in ("id", "label", "value", "unit", "source", "workbook", "workbook_label",
                                             "diff")} for x in p.get("kpis") or []],
            "rate": {k: rate.get(k) for k in ("eur_per_m2", "source", "origin")},
            "events": p.get("events"), "commented_events": p.get("commented"),
            "pc_scrap_variance": p.get("pc_scrap_variance"),
            "recon": [{k: r.get(k) for k in ("name", "m2", "source", "diff")} for r in p.get("recon") or []],
            "gaps": _gaps(p)}

    def row(x, key="code"):
        return {key: x.get(key), "name": x.get("name"), "family": x.get("family"), "m2": x.get("m2"),
                "eur": x.get("eur"), "pct": x.get("pct"), "cum_pct": x.get("cum_pct"), "events": x.get("n"),
                "commented": x.get("n_comment")}

    if level1:
        node = next((x for x in nodes if x.get("code") == level1), None)
        if node is None:
            raise ValueError(f"Unknown Level 1 code {level1!r}. Known: {', '.join(x['code'] for x in nodes)}.")
        children = (node.get("children") or [])[:15]
        body = {**base, "level1": row(node), "level2": [row(c, "key") for c in children]}
        table = {"head": ["Cause (L1/L2)", "m²", "€", "% of L1", "Events"],
                 "rows": [[f"{c.get('key')} {c.get('name')}", num(c.get("m2")), eur(c.get("eur")), pct(c.get("pct")),
                           num(c.get("n"))] for c in children]}
    else:
        top = nodes[:10]
        body = {**base, "level1": [row(x) for x in top], "top_level2": p.get("top_l2")}
        table = {"head": ["Cause (L1)", "Family", "m²", "€", "%", "Cum %"],
                 "rows": [[f"{x.get('code')} {x.get('name')}", x.get("family") or "", num(x.get("m2")),
                           eur(x.get("eur")), pct(x.get("pct")), pct(x.get("cum_pct"))] for x in top]}
    return compact(body), {"sources": [_link("Scrap", "/aladdin-v2/scrap", p)], "table": table}


def comments(p: dict) -> tuple[str, dict]:
    if not p.get("available"):
        return unavailable(p, "Scrap", "/aladdin-v2/scrap")
    body = {"plant": _plant(p), "level1": p.get("level1"), "level2": p.get("level2"), "matched": p.get("matched"),
            "source": p.get("source"), "comments": [{k: c.get(k) for k in ("l1", "l2", "text", "n", "m2")}
                                                    for c in p.get("comments") or []]}
    return compact(body), {"sources": [_link("Scrap · operator comments", "/aladdin-v2/scrap", p)], "table": None}


# --- savings ---------------------------------------------------------------------------------------

def savings(p: dict, focus: str = "categories") -> tuple[str, dict]:
    if not p.get("available"):
        return unavailable(p, "Scrap · savings", "/aladdin-v2/scrap")
    projects = p.get("projects") or []
    body = {"plant": _plant(p), "period": p.get("period"), "area": p.get("area"), "definitions": p.get("definitions"),
            "actual": p.get("actual"), "target": p.get("target"), "benchmark": p.get("benchmark"),
            "eur_per_m2": p.get("eur_per_m2"),
            "categories": [{k: c.get(k) for k in ("category", "compares", "actual_pct", "reference_pct", "reference",
                                                  "gap_pts", "m2", "eur", "source")} for c in p.get("categories") or []],
            "total_a_plus_b_eur": p.get("total_eur"),
            "projects": [{k: x.get(k) for k in ("rank", "title", "cause_key", "category", "share_pct", "saving_m2",
                                                "saving_eur", "a_eur", "b_eur", "evidence", "source")}
                         for x in (projects if focus == "projects" else projects[:3])],
            "references": p.get("references"), "assumptions": p.get("assumptions"), "gaps": _gaps(p)}
    table = p.get("projects_table") if focus == "projects" else p.get("table")
    sources = [_link("Scrap", "/aladdin-v2/scrap", p),
               {"label": "Targets 2026 · PlasterBoard (SFC)", "to": f"/aladdin-v2/scrap?plant={_plant(p)['id']}"}]
    # The savings table answers the demo questions, so it wins over tables from drill-down tools.
    return compact(body), {"sources": sources, "table": table, "table_priority": 2}


def improvement_projects(p: dict) -> tuple[str, dict]:
    if not p.get("available"):
        return unavailable(p, "Scrap · AI themes", "/aladdin-v2/scrap")
    body = {"plant": _plant(p), "model_note": p.get("note"), "rate_eur_per_m2": p.get("rate_eur_per_m2"),
            "themes": [{"title": t.get("title"), "summary": (t.get("summary") or "")[:300], "events": t.get("events"),
                        "m2": t.get("m2"), "eur": t.get("eur"), "keys": t.get("keys")}
                       for t in (p.get("themes") or [])[:6]],
            "projects": [{"title": x.get("title"), "rationale": (x.get("rationale") or "")[:300],
                          "first_action": (x.get("first_action") or "")[:200],
                          "cause_keys": [c.get("key") for c in x.get("causes") or []],
                          "target_reduction_pct": x.get("target_reduction_pct"), "saving_m2": x.get("saving_m2"),
                          "saving_eur": x.get("saving_eur")} for x in (p.get("projects") or [])[:5]],
            "source": "derived: text by a model, every m² and € computed on the server"}
    return compact(body), {"sources": [_link("Scrap · AI themes", "/aladdin-v2/scrap", p)], "table": None}
