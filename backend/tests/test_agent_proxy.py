"""Flask proxy from the module chat routes to agent_server (cost module only)."""

import pytest
import requests

CV = "cv_" + "a" * 32


class FakeUpstream:
    def __init__(self, status=200, chunks=(), payload=None):
        self.status_code = status
        self._chunks = list(chunks)
        self._payload = payload
        self.closed = False

    def iter_content(self, chunk_size=None):
        yield from self._chunks

    def json(self):
        if self._payload is None:
            raise ValueError("no json")
        return self._payload

    def close(self):
        self.closed = True


@pytest.fixture
def hub(monkeypatch):
    import agent_proxy
    import app as hub_app

    identity = {"email": "ann@example.com", "display_name": "Ann"}
    grants = [{"slug": "aladdin-v2"}, {"slug": "aladdin"}]
    monkeypatch.setattr(hub_app, "_current_user", lambda: (identity, {"id": 1}, grants))
    monkeypatch.setenv("AGENT_SERVER_URL", "http://agent.test:8001")
    calls = []

    def install(response=None, error=None):
        def fake(method, url, **kw):
            calls.append({"method": method, "url": url, **kw})
            if error:
                raise error
            return response

        monkeypatch.setattr(agent_proxy.requests, "request", fake)

    return hub_app, hub_app.app.test_client(), calls, install, grants


def test_cost_stream_passes_agent_events_through_unchanged(hub):
    _, http, calls, install, _ = hub
    sse = [b'event: start\ndata: {"conversation_id":"' + CV.encode() + b'"}\n\n', b"event: done\ndata: {}\n\n"]
    upstream = FakeUpstream(chunks=sse)
    install(upstream)
    res = http.post(
        "/api/modules/aladdin-v2/chat/stream",
        json={"message": "Which scrap project first?", "conversation_id": CV, "page": {"page_id": "scrap"}},
        headers={"X-Forwarded-Access-Token": "tok-1"},
    )
    assert res.status_code == 200
    assert res.mimetype == "text/event-stream"
    assert res.get_data() == b"".join(sse)
    assert upstream.closed
    call = calls[0]
    assert call["method"] == "POST"
    assert call["url"] == "http://agent.test:8001/v1/modules/aladdin-v2/chat/stream"
    assert call["json"] == {"message": "Which scrap project first?", "conversation_id": CV, "page": {"page_id": "scrap"}}
    assert call["headers"]["X-Forwarded-Access-Token"] == "tok-1"
    assert call["stream"] is True


def test_demo_conversation_ids_are_not_sent_to_the_agent(hub):
    _, http, calls, install, _ = hub
    install(FakeUpstream(chunks=[b"event: done\ndata: {}\n\n"]))
    http.post("/api/modules/aladdin-v2/chat/stream", json={"message": "Hi", "conversation_id": "c_2a6c1f59a0"})
    assert "conversation_id" not in calls[0]["json"]


def test_agent_down_answers_503(hub):
    _, http, _, install, _ = hub
    install(error=requests.ConnectionError("refused"))
    res = http.post("/api/modules/aladdin-v2/chat/stream", json={"message": "Hi"})
    assert res.status_code == 503
    assert "assistant" in res.get_json()["error"].lower()


def test_agent_refusal_keeps_its_status_and_message(hub):
    _, http, _, install, _ = hub
    upstream = FakeUpstream(status=409, payload={"error": "This conversation is still answering."})
    install(upstream)
    res = http.post("/api/modules/aladdin-v2/chat/stream", json={"message": "Hi"})
    assert res.status_code == 409
    assert res.get_json() == {"error": "This conversation is still answering."}
    assert upstream.closed


def test_no_grant_is_404_before_any_agent_call(hub):
    _, http, calls, install, grants = hub
    grants[:] = [{"slug": "aladdin"}]
    install(FakeUpstream())
    res = http.post("/api/modules/aladdin-v2/chat/stream", json={"message": "Hi"})
    assert res.status_code == 404
    assert calls == []


def test_other_modules_keep_the_demo_reply(hub):
    _, http, calls, install, _ = hub
    install(FakeUpstream())
    res = http.post("/api/modules/aladdin/chat/stream", json={"message": "Hi"})
    assert res.status_code == 200
    assert b"event: done" in res.get_data()
    assert calls == []


def test_agent_conversation_is_loaded_from_the_agent_and_access_checked(hub):
    _, http, calls, install, grants = hub
    conv = {"id": CV, "module_id": "aladdin-v2", "title": "T", "messages": []}
    install(FakeUpstream(payload=conv))
    res = http.get(f"/api/conversations/{CV}", headers={"X-Forwarded-Access-Token": "tok-2"})
    assert res.status_code == 200 and res.get_json() == conv
    assert calls[0]["url"] == f"http://agent.test:8001/v1/conversations/{CV}"
    assert calls[0]["headers"]["X-Forwarded-Access-Token"] == "tok-2"

    grants[:] = [{"slug": "aladdin"}]
    assert http.get(f"/api/conversations/{CV}").status_code == 404


def test_cost_conversation_list_comes_from_the_agent(hub):
    _, http, calls, install, _ = hub
    install(FakeUpstream(payload={"conversations": [{"id": CV, "title": "T"}]}))
    res = http.get("/api/modules/aladdin-v2/conversations")
    assert res.get_json()["conversations"][0]["id"] == CV
    assert calls[0]["url"] == "http://agent.test:8001/v1/modules/aladdin-v2/conversations"
