"""AI layer for the Scrap page: comment themes and improvement-project suggestions.

The model only writes text and picks references; every figure on the page is computed here
from Databricks rows, never taken from the model:

* themes reference comment ids, so a theme's event count and m² are sums of those comments;
* projects reference Pareto reason keys (``L1/L2``) and a target reduction %, so their m² and
  € impact are the referenced causes × that %, valued at the page's average PCO rate.

Model: the ``summary`` alias in platform-models (Claude Sonnet on the Unity AI Gateway).
The call runs as the signed-in user, who needs EXECUTE on ``automation_*.ai_models``.
"""

from __future__ import annotations

import json
import logging
import time

from modules.aladdin_v2 import plants, scrap
from modules.aladdin_v2.blocks import auth_from
from modules.aladdin_v2.cc_actuals import LiveUnavailable, auth_key, cached
from platform_databricks import AuthError
from platform_databricks.auth import parse_auth

logger = logging.getLogger(__name__)

SUMMARY_ALIAS = "summary"
MAX_COMMENTS = 400

PROMPT = """You are a continuous-improvement engineer at a plasterboard plant ({plant}).
Below is the {year} SFC waste data of the board line: a Pareto of waste causes (Level 1 / Level 2
reason, m², € valued at the average PCO cost of €{rate:.3f}/m²) and the operators' shop-floor
comments (Dutch), each with an id, its reason key, how often it was entered and its m².

Tasks:
1. Group the informative comments into 4-8 themes (ignore bare entries such as "geteld" = counted,
   "//", initials). Write titles and summaries in English. Reference comments only by id.
2. Suggest 3-5 improvement projects that target the biggest € / m² causes, using the comment
   themes as evidence. For each, give the Pareto reason keys it addresses and a realistic target
   reduction % of those causes' waste. Do not state any m² or € figure yourself: they are computed
   from your keys and %.

Return ONLY a JSON object, no prose, in this shape:
{{"themes": [{{"title": str, "summary": str, "comment_ids": [int], "quote_ids": [int, int]}}],
  "projects": [{{"title": str, "cause_keys": ["L1/L2"], "theme_titles": [str], "rationale": str,
                "first_action": str, "target_reduction_pct": number}}]}}

PARETO (key | level 1 | level 2 | m2 | eur | share %):
{pareto}

COMMENTS (id | key | count | m2 | text):
{comments}
"""


# Reasoning models spend part of the budget thinking; 4000 cut the JSON reply off mid-way.
MAX_TOKENS = 12000


_factory = None


def _models():
    global _factory
    if _factory is None:
        from platform_models import ModelFactory

        _factory = ModelFactory.from_env()
    return _factory


def _service_name() -> str:
    factory = _models()
    spec = factory.registry.resolve(SUMMARY_ALIAS)
    return factory.registry.service_name(spec)


def _denied(exc: BaseException) -> bool:
    if type(exc).__name__ in {
        "PermissionDenied",
        "Unauthenticated",
        "PermissionDeniedError",
        "AuthenticationError",
        "MissingUserTokenError",
    }:
        return True
    return getattr(exc, "status_code", None) in (401, 403)


def _ask(auth: dict, prompt: str) -> str:
    from platform_models.auth import forwarded_user_token
    from platform_models.errors import ModelFactoryError

    kind, token = parse_auth(auth)
    try:
        with forwarded_user_token(token if kind == "user" else None):
            message = _models().chat(SUMMARY_ALIAS, max_tokens=MAX_TOKENS).invoke(prompt)
    except ModelFactoryError as exc:
        if _denied(exc):
            raise AuthError(
                "Re-authorize to use the AI summary. The app needs the ai-gateway scope, "
                "and this user needs EXECUTE on the AI Gateway models."
            ) from None
        raise LiveUnavailable(f"{_service_name()}: {exc}") from exc
    except Exception as exc:
        if _denied(exc):
            raise AuthError(
                "Re-authorize to use the AI summary. The app needs the ai-gateway scope, "
                "and this user needs EXECUTE on the AI Gateway models."
            ) from None
        raise LiveUnavailable(f"{_service_name()}: {exc}") from exc
    text = _text_of(getattr(message, "content", None))
    if not text.strip():
        raise LiveUnavailable(f"{_service_name()} returned no text")
    finish = str((getattr(message, "response_metadata", None) or {}).get("finish_reason") or "").lower()
    if finish in {"length", "max_tokens"}:
        raise LiveUnavailable(f"{_service_name()} stopped at the token limit before finishing the summary")
    return text


def _text_of(content) -> str:
    """Reply text. Reasoning models return a list of blocks (reasoning, then text); only text blocks count."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text") or ""))
            elif isinstance(block, str):
                parts.append(block)
        return "".join(parts)
    return ""


def _json(text: str) -> dict:
    """The first complete JSON object in the reply. Text after it (a closing note, a code fence) is ignored."""
    start = text.find("{")
    if start < 0:
        raise LiveUnavailable("model reply had no JSON object")
    try:
        obj, _ = json.JSONDecoder().raw_decode(text, start)
    except json.JSONDecodeError as exc:
        raise LiveUnavailable(f"model reply was not valid JSON: {exc}") from exc
    if not isinstance(obj, dict):
        raise LiveUnavailable("model reply had no JSON object")
    return obj


def _generate(plant: str, auth: dict) -> dict:
    entry = plants.get(plant)
    rate = scrap.pco_rate(entry.id, plants.seed(entry.id))
    level1, _ = scrap.pareto_tree(scrap.fetch(entry.id, auth)["waste"], rate["eur_per_m2"])
    leaves = {c["key"]: {**c, "l1": x["name"]} for x in level1 for c in x["children"]}
    total_m2 = sum(c["m2"] for c in leaves.values()) or 1.0
    comments = scrap.fetch_comments(entry.id, auth, MAX_COMMENTS)

    pareto = "\n".join(f"{k} | {c['l1']} | {c['name']} | {c['m2']:.0f} | {c['eur']:.0f} | {c['m2'] / total_m2 * 100:.1f}"
                       for k, c in sorted(leaves.items(), key=lambda kv: -kv[1]["m2"]))
    lines = "\n".join(f"{i} | {c['l1']}/{c['l2']} | {c['n']} | {c['m2']:.0f} | {c['text'][:200]}"
                      for i, c in enumerate(comments))
    started = time.monotonic()
    raw = _json(_ask(auth, PROMPT.format(plant=entry.name, year=entry.scope.fiscal_year,
                                         rate=rate["eur_per_m2"], pareto=pareto, comments=lines)))

    themes = []
    for t in raw.get("themes") or []:
        ids = sorted({int(i) for i in t.get("comment_ids") or [] if str(i).isdigit() and int(i) < len(comments)})
        if not ids:
            continue
        quotes = [comments[int(i)]["text"] for i in (t.get("quote_ids") or [])[:2]
                  if str(i).isdigit() and int(i) < len(comments)]
        themes.append({"title": str(t.get("title", ""))[:120], "summary": str(t.get("summary", ""))[:600],
                       "events": sum(comments[i]["n"] for i in ids), "m2": round(sum(comments[i]["m2"] for i in ids)),
                       "eur": round(sum(comments[i]["m2"] for i in ids) * rate["eur_per_m2"], 2),
                       "keys": sorted({f"{comments[i]['l1']}/{comments[i]['l2']}" for i in ids}),
                       "quotes": quotes, "comments": len(ids)})
    themes.sort(key=lambda t: -t["m2"])

    projects = []
    for p in raw.get("projects") or []:
        keys = [k for k in p.get("cause_keys") or [] if k in leaves]
        try:
            pct = max(0.0, min(100.0, float(p.get("target_reduction_pct") or 0)))
        except (TypeError, ValueError):
            pct = 0.0
        if not keys:
            continue
        base_m2 = sum(leaves[k]["m2"] for k in keys)
        projects.append({"title": str(p.get("title", ""))[:140], "rationale": str(p.get("rationale", ""))[:700],
                         "first_action": str(p.get("first_action", ""))[:300],
                         "themes": [str(x)[:120] for x in p.get("theme_titles") or []][:4],
                         "causes": [{"key": k, "name": f"{leaves[k]['l1']} · {leaves[k]['name']}",
                                     "m2": leaves[k]["m2"], "eur": leaves[k]["eur"]} for k in keys],
                         "target_reduction_pct": round(pct, 1), "base_m2": round(base_m2),
                         "base_eur": round(base_m2 * rate["eur_per_m2"], 2),
                         "saving_m2": round(base_m2 * pct / 100), "saving_eur": round(base_m2 * pct / 100 * rate["eur_per_m2"], 2)})
    projects.sort(key=lambda p: -p["saving_eur"])

    return {"available": True, "model": _service_name(), "seconds": round(time.monotonic() - started, 1),
            "comments_sent": len(comments), "comment_events_sent": sum(c["n"] for c in comments),
            "rate_eur_per_m2": round(rate["eur_per_m2"], 4), "themes": themes, "projects": projects,
            "note": "AI suggestion: text by the model; every m² and € is computed from the SFC Pareto and the "
                    "average PCO rate (derived), not written by the model."}


def scrap_ai_payload(plant: str | None = None, headers=None) -> dict:
    entry = plants.get(plant)
    auth = auth_from(headers)
    try:
        body = cached(f"scrap-ai:{entry.id}:{auth_key(auth)}", lambda: _generate(entry.id, auth))
    except AuthError:
        raise
    except LiveUnavailable as exc:
        logger.warning("Scrap AI unavailable for %s: %s", entry.id, exc)
        body = {"available": False, "error": str(exc), "model": _service_name(), "themes": [], "projects": []}
    return {"plant": {"id": entry.id, "name": entry.name}, **body}
