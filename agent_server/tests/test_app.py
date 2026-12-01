"""FastAPI routes with fakes for the store, checkpointer, backend, model and identity."""

import json

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from agent_server.config import Settings
from agent_server.main import TurnLimiter, create_app
from platform_databricks import AuthError

from .fakes import FakeBackend, MemoryConversations, ScriptedModel, tool_call

PAGE = {"module_id": "aladdin-v2", "page_id": "scrap", "path": "/aladdin-v2/scrap", "plant": "delfzijl"}


async def identify(token):
    if token == "bad":
        raise AuthError("Sign in again.")
    return {"email": f"{token or 'local'}@etex.com", "display_name": "x"}


@pytest.fixture
def setup():
    store, backend = MemoryConversations(), FakeBackend()
    model = ScriptedModel(responses=[tool_call("get_savings_opportunities", {}, "t1"),
                                     AIMessage("**A loss:** €266.0k per year."), AIMessage("Second.")])
    app = create_app(settings=Settings(backend_url="http://unused", db_schema="etex_agent"), store=store,
                     checkpointer=InMemorySaver(), backend=backend, model=model, identify_fn=identify)
    with TestClient(app) as client:
        yield client, store, backend, model


def events(text):
    out = []
    for block in text.split("\n\n"):
        if block.startswith("event: "):
            name, data = block.split("\n", 1)
            out.append((name.removeprefix("event: "), json.loads(data.removeprefix("data: "))))
    return out


def post(client, token="alice", **body):
    return client.post("/v1/modules/aladdin-v2/chat/stream", json={"message": "A, B and C?", "page": PAGE, **body},
                       headers={"X-Forwarded-Access-Token": token})


def test_health(setup):
    client, *_ = setup
    assert client.get("/healthz").json() == {"ok": True}


def test_stream_creates_owned_conversation_and_reloads_it(setup):
    client, store, backend, model = setup
    r = post(client)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    evs = events(r.text)
    cid = evs[0][1]["conversation_id"]
    assert evs[0][0] == "start" and evs[-1][0] == "done" and cid.startswith("cv_")
    assert store.rows[cid]["owner_email"] == "alice@etex.com" and store.rows[cid]["turns"] == 1
    assert backend.calls[0]["token"] == "alice" and model.tokens == ["alice", "alice"]

    listed = client.get("/v1/modules/aladdin-v2/conversations", headers={"X-Forwarded-Access-Token": "alice"}).json()
    assert [c["id"] for c in listed["conversations"]] == [cid]

    conv = client.get(f"/v1/conversations/{cid}", headers={"X-Forwarded-Access-Token": "alice"}).json()
    assert [m["role"] for m in conv["messages"]] == ["user", "assistant"]
    assert conv["messages"][1]["text"] == "**A loss:** €266.0k per year."
    assert conv["messages"][1]["table"]["head"][0] == "Category"

    # Same conversation, second turn.
    r2 = post(client, conversation_id=cid, message="more")
    assert events(r2.text)[-1][0] == "done" and store.rows[cid]["turns"] == 2


def test_other_users_cannot_see_or_continue_a_conversation(setup):
    client, *_ = setup
    cid = events(post(client).text)[0][1]["conversation_id"]
    bob = {"X-Forwarded-Access-Token": "bob"}
    assert client.get(f"/v1/conversations/{cid}", headers=bob).status_code == 404
    assert post(client, token="bob", conversation_id=cid).status_code == 404
    assert client.delete(f"/v1/conversations/{cid}", headers=bob).status_code == 404
    assert client.get("/v1/modules/aladdin-v2/conversations", headers=bob).json() == {"conversations": []}


def test_delete_removes_conversation_and_thread(setup):
    client, store, *_ = setup
    cid = events(post(client).text)[0][1]["conversation_id"]
    alice = {"X-Forwarded-Access-Token": "alice"}
    assert client.delete(f"/v1/conversations/{cid}", headers=alice).json() == {"deleted": cid}
    assert cid not in store.rows
    assert client.get(f"/v1/conversations/{cid}", headers=alice).status_code == 404


def test_errors_are_json_with_an_error_field(setup):
    client, *_ = setup
    assert post(client, token="bad").status_code == 401
    assert client.post("/v1/modules/aladdin/chat/stream", json={"message": "x"}).status_code == 404
    r = post(client, message="   ")
    assert r.status_code == 400 and r.json()["error"]
    r = post(client, conversation_id="not-an-id")
    assert r.status_code == 400 and r.json() == {"error": "Invalid request."}


def test_bad_page_snapshot_is_ignored(setup):
    client, *_ = setup
    r = post(client, page={"module_id": "aladdin-v2", "page_id": "nowhere", "evil": True})
    assert events(r.text)[-1][0] == "done"


def test_turn_limiter_busy_full_and_expiry():
    lim = TurnLimiter(max_turns=2, ttl_s=60)
    assert lim.acquire("a") is None and lim.acquire("a") == "busy"
    assert lim.acquire("b") is None and lim.acquire("c") == "full"
    lim.release("a")
    assert lim.acquire("c") is None
    stale = TurnLimiter(max_turns=1, ttl_s=0)
    assert stale.acquire("a") is None and stale.acquire("b") is None  # expired entries never block
