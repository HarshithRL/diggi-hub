"""Page-brief validation and trimming for the Retail harness."""

from __future__ import annotations

import json
from typing import Any

ALLOWED_ROLES = frozenset({"exec", "kam", "lead", "ds"})
MAX_BRIEF_CHARS = 1200
MAX_KPIS = 6
MAX_ATTENTION = 5
KEEP_KEYS = ("page_id", "title", "role", "thr", "filters", "selection", "kpis", "attention")


def _clean_str(value: Any, *, max_len: int = 80) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    return text[:max_len]


def normalize_brief(raw: dict[str, Any] | None) -> dict[str, Any]:
    """Keep only known keys and coerce types. Unknown keys are dropped."""
    src = raw if isinstance(raw, dict) else {}
    role = _clean_str(src.get("role"), max_len=16) or "exec"
    if role not in ALLOWED_ROLES:
        role = "exec"

    out: dict[str, Any] = {
        "page_id": _clean_str(src.get("page_id"), max_len=40) or "command",
        "title": _clean_str(src.get("title"), max_len=60) or "Retail AI",
        "role": role,
    }

    thr = src.get("thr")
    if thr is not None and thr != "":
        try:
            out["thr"] = round(float(thr), 4)
        except (TypeError, ValueError):
            pass

    filters = src.get("filters")
    if isinstance(filters, dict):
        cleaned = {
            str(k)[:32]: _clean_str(v, max_len=40)
            for k, v in filters.items()
            if _clean_str(v, max_len=40) is not None
        }
        if cleaned:
            out["filters"] = cleaned

    selection = src.get("selection")
    if isinstance(selection, dict):
        sel_id = _clean_str(selection.get("id"), max_len=40)
        if sel_id:
            out["selection"] = {
                "id": sel_id,
                "name": _clean_str(selection.get("name"), max_len=60) or sel_id,
            }

    kpis: list[dict[str, str]] = []
    for item in src.get("kpis") or []:
        if not isinstance(item, dict):
            continue
        label = _clean_str(item.get("label"), max_len=40)
        value = _clean_str(item.get("value"), max_len=32)
        if not label or value is None:
            continue
        row = {"label": label, "value": value}
        baseline = _clean_str(item.get("baseline"), max_len=40)
        if baseline:
            row["baseline"] = baseline
        kpis.append(row)
        if len(kpis) >= MAX_KPIS:
            break
    if kpis:
        out["kpis"] = kpis

    attention: list[dict[str, str]] = []
    for item in src.get("attention") or []:
        if not isinstance(item, dict):
            continue
        label = _clean_str(item.get("label") or item.get("id"), max_len=48)
        if not label:
            continue
        row: dict[str, str] = {"label": label}
        item_id = _clean_str(item.get("id"), max_len=40)
        if item_id:
            row["id"] = item_id
        reason = _clean_str(item.get("reason"), max_len=24)
        if reason:
            row["reason"] = reason
        attention.append(row)
        if len(attention) >= MAX_ATTENTION:
            break
    if attention:
        out["attention"] = attention

    return out


def trim_brief(raw: dict[str, Any] | None, *, max_chars: int = MAX_BRIEF_CHARS) -> tuple[dict[str, Any], bool]:
    """Normalize then shrink until JSON fits ``max_chars``.

    Drop order: ``attention`` first, then ``kpis``. Never drop ``page_id``,
    ``role``, or ``selection``.
    """
    brief = normalize_brief(raw)
    truncated = False

    def encoded_len(payload: dict[str, Any]) -> int:
        return len(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))

    while encoded_len(brief) > max_chars:
        truncated = True
        if brief.get("attention"):
            brief["attention"] = brief["attention"][:-1]
            if not brief["attention"]:
                brief.pop("attention", None)
            continue
        if brief.get("kpis"):
            brief["kpis"] = brief["kpis"][:-1]
            if not brief["kpis"]:
                brief.pop("kpis", None)
            continue
        if brief.get("filters"):
            brief.pop("filters", None)
            continue
        if "title" in brief and brief["title"] != brief["page_id"]:
            brief["title"] = brief["page_id"]
            continue
        if "thr" in brief:
            brief.pop("thr", None)
            continue
        break

    # Final hard clip of optional string fields if still too large.
    if encoded_len(brief) > max_chars and "title" in brief:
        brief["title"] = str(brief["title"])[:12]
        truncated = True

    return brief, truncated


def brief_chars(brief: dict[str, Any] | None) -> int:
    return len(json.dumps(brief or {}, ensure_ascii=False, separators=(",", ":")))
