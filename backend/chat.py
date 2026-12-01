"""In-memory demo chat (conversations + streamed replies)."""

from __future__ import annotations

import json
import random
import time
import uuid
from datetime import datetime, timedelta, timezone

from hub import MODULES

MODULES_BY_ID = {m["id"]: m for m in MODULES}

REPLY_BANK = {
    "aladdin": {
        "intro": [
            "Here’s a concise take based on the module’s connected sources.",
            "I checked the open PO register and quote inbox for this.",
        ],
        "body": [
            "Three vendors remain in play for PO-4418. ThermoShield leads on unit price; Apex lags on promised date.",
            "Four open purchase orders are past their promised date. The oldest is PO-3902 (12 days late).",
            "I can draft an RFQ pack or a side-by-side quote matrix next — say which you prefer.",
        ],
        "sources": ["Vendor master", "Quote inbox", "Open PO register"],
        "followups": [
            "Draft a comparison matrix",
            "Which vendors still owe a reply?",
            "Show late purchase orders",
        ],
    },
    "aladdin-v2": {
        "intro": [
            "Here’s a plant-cost take from the cost blocks and loss cockpit.",
            "I checked the plant workbook against synapse-prd.pbi where it reconciles.",
        ],
        "body": [
            "Conversion cost sits in the cost-centre blocks after raw materials; the cockpit tracks scrap and other manufacturing variance month by month.",
            "Scrap is valued at average PCO cost per m² from waste Pareto reasons; cross-check it against product-costing scrap variance on the cockpit.",
            "Cost blocks overlay live cost-centre actuals, product costing and COPA when the plant’s Databricks scope is reconciled.",
        ],
        "sources": ["synapse-prd.pbi", "Plant workbook", "Cost blocks"],
        "followups": [
            "Open the Delfzijl cost blocks",
            "Which scrap reasons cost the most?",
            "How does the matrix split by cost type?",
        ],
    },
}


def _now():
    return datetime.now(timezone.utc).isoformat()


def _ago(**kwargs):
    return (datetime.now(timezone.utc) - timedelta(**kwargs)).isoformat()


def _seed_conversations():
    convs = {}
    titles = {
        "aladdin": [
            "Insulation vendor shortlist",
            "Quote compare PO-4418",
            "Late open purchase orders",
        ],
        "aladdin-v2": [
            "Delfzijl conversion cost",
            "Scrap Pareto drivers",
            "Cost blocks vs P&L",
        ],
    }
    for mid, ts in titles.items():
        module = MODULES_BY_ID.get(mid)
        if not module:
            continue
        bank = REPLY_BANK[mid]
        starters = module.get("starters") or ts
        for i, title in enumerate(ts):
            cid = f"c_{mid[:4]}_{i}"
            q = starters[i % len(starters)]
            convs[cid] = {
                "id": cid,
                "module_id": mid,
                "title": title,
                "updated_at": _ago(hours=random.randint(2, 200)),
                "messages": [
                    {
                        "id": uuid.uuid4().hex[:8],
                        "role": "user",
                        "content": q,
                        "created_at": _ago(hours=3),
                    },
                    {
                        "id": uuid.uuid4().hex[:8],
                        "role": "assistant",
                        "content": bank["intro"][0] + "\n\n" + bank["body"][i % len(bank["body"])],
                        "sources": bank["sources"],
                        "followups": bank["followups"],
                        "meta": {"model": "demo", "latency_ms": 880, "tokens": 240},
                        "created_at": _ago(hours=3),
                    },
                ],
            }
    return convs


CONVERSATIONS = _seed_conversations()


def get_module(module_id):
    return MODULES_BY_ID.get(module_id)


def list_conversations(module_id):
    items = [
        {
            "id": c["id"],
            "title": c["title"],
            "updated_at": c["updated_at"],
            "message_count": len(c["messages"]),
        }
        for c in CONVERSATIONS.values()
        if c["module_id"] == module_id
    ]
    items.sort(key=lambda c: c["updated_at"], reverse=True)
    return items


def get_conversation(conversation_id):
    return CONVERSATIONS.get(conversation_id)


def ensure_conversation(module_id, conversation_id, title_seed):
    if conversation_id:
        return CONVERSATIONS.get(conversation_id)
    cid = "c_" + uuid.uuid4().hex[:10]
    title = (title_seed or "New conversation").strip()[:40] or "New conversation"
    conv = {
        "id": cid,
        "module_id": module_id,
        "title": title,
        "updated_at": _now(),
        "messages": [],
    }
    CONVERSATIONS[cid] = conv
    return conv


def build_reply(module_id, user_text):
    bank = REPLY_BANK.get(module_id) or REPLY_BANK["aladdin"]
    intro = random.choice(bank["intro"])
    body = random.choice(bank["body"])
    content = f"{intro}\n\n{body}\n\nYou asked: “{user_text.strip()[:160]}”"
    latency = random.randint(420, 1100)
    return {
        "id": uuid.uuid4().hex[:8],
        "role": "assistant",
        "content": content,
        "sources": bank["sources"],
        "followups": bank["followups"],
        "meta": {
            "model": "demo",
            "latency_ms": latency,
            "tokens": max(80, len(content) // 4),
        },
        "created_at": _now(),
    }


def append_user_message(conv, text):
    msg = {
        "id": uuid.uuid4().hex[:8],
        "role": "user",
        "content": text,
        "created_at": _now(),
    }
    conv["messages"].append(msg)
    return msg


def append_assistant_message(conv, reply):
    conv["messages"].append(reply)
    conv["updated_at"] = reply["created_at"]
    return reply


def stream_demo_reply(module_id, conversation_id, message):
    """Yield SSE chunks for a demo assistant reply."""
    conv = ensure_conversation(module_id, conversation_id, message)
    if conv is None:
        yield f"event: error\ndata: {json.dumps({'error': 'Conversation not found.'})}\n\n"
        return

    append_user_message(conv, message)
    reply = build_reply(module_id, message)
    reply_id = reply["id"]

    yield f"event: start\ndata: {json.dumps({'conversation_id': conv['id'], 'id': reply_id})}\n\n"
    yield f"event: status\ndata: {json.dumps({'text': 'Thinking'})}\n\n"
    time.sleep(0.25)

    text = reply["content"]
    step = 12
    for i in range(0, len(text), step):
        yield f"event: token\ndata: {json.dumps({'text': text[i:i + step]})}\n\n"
        time.sleep(0.02)

    append_assistant_message(conv, reply)
    done = {
        "id": reply_id,
        "content": reply["content"],
        "sources": reply.get("sources"),
        "followups": reply.get("followups"),
        "meta": reply.get("meta"),
    }
    yield f"event: done\ndata: {json.dumps(done)}\n\n"
