import { test } from "node:test";
import assert from "node:assert/strict";
import { buildSnapshot, listConversations, listModels, loadConversation, parseSseBlock, streamAssistant } from "./chatApi.js";

const enc = new TextEncoder();

// A fetch stand-in that answers with the given status and streams `chunks` as the body.
function fakeFetch(chunks, { status = 200, json = null } = {}) {
  const calls = [];
  const impl = async (url, init) => {
    calls.push({ url, init });
    if (json) return new Response(JSON.stringify(json), { status, headers: { "Content-Type": "application/json" } });
    const body = new ReadableStream({
      start(c) {
        for (const chunk of chunks) c.enqueue(enc.encode(chunk));
        c.close();
      },
    });
    return new Response(body, { status, headers: { "Content-Type": "text/event-stream" } });
  };
  return { impl, calls };
}

// Runs a stream to the end and returns every emitted event.
function collect(chunks, opts) {
  const { impl, calls } = fakeFetch(chunks, opts);
  return new Promise((resolve) => {
    const events = [];
    streamAssistant({ message: "Hi", conversationId: "c1", page: { page_id: "scrap" } }, (e) => {
      events.push(e);
      if (e.type === "done" || e.type === "error") setTimeout(() => resolve({ events, calls }), 5);
    }, { fetchImpl: impl });
  });
}

test("parseSseBlock reads the event name and joins data lines, skipping comments", () => {
  assert.deepEqual(parseSseBlock(": keepalive\nevent: token\ndata: {\"text\":\"a\"}"), {
    event: "token",
    data: '{"text":"a"}',
  });
  assert.deepEqual(parseSseBlock("event:step\ndata:{\"id\":1,\ndata:\"label\":\"x\"}"), {
    event: "step",
    data: '{"id":1,\n"label":"x"}',
  });
  assert.equal(parseSseBlock(": ping"), null);
  assert.equal(parseSseBlock(""), null);
});

test("streamAssistant posts the message, conversation, model_alias, trigger and page snapshot", async () => {
  const { calls } = await collect(["event: done\ndata: {}\n\n"]);
  assert.equal(calls[0].url, "/api/modules/aladdin-v2/chat/stream");
  assert.equal(calls[0].init.method, "POST");
  assert.deepEqual(JSON.parse(calls[0].init.body), {
    message: "Hi",
    conversation_id: "c1",
    trigger: "aladdin_agent",
    page: { page_id: "scrap" },
  });

  const modelCalls = [];
  await new Promise((resolve) => {
    streamAssistant(
      { message: "Hi", conversationId: "cv_1", modelAlias: "claude-sonnet-4-6", page: { page_id: "scrap" } },
      (e) => { if (e.type === "done" || e.type === "error") resolve(); },
      {
        fetchImpl: async (url, init) => {
          modelCalls.push(JSON.parse(init.body));
          return new Response("event: done\ndata: {}\n\n", { status: 200 });
        },
      },
    );
  });
  assert.equal(modelCalls[0].model_alias, "claude-sonnet-4-6");
});

test("listModels and listConversations fetch the agent_server endpoints", async () => {
  const urls = [];
  const fetchImpl = async (url) => {
    urls.push(url);
    return new Response(JSON.stringify({ ok: true }), { status: 200 });
  };
  await listModels({ fetchImpl });
  await listConversations({ fetchImpl });
  assert.deepEqual(urls, ["/api/modules/aladdin-v2/models", "/api/modules/aladdin-v2/conversations"]);
});

test("streamAssistant emits each event in order, across split chunks and keepalives", async () => {
  const { events } = await collect([
    'event: start\ndata: {"conversation_id":"c9","id":"m1"}\n\n: keep',
    'alive\n\nevent: step\ndata: {"id":"s1","label":"Reading"}\n\nevent: tok',
    'en\ndata: {"text":"Hello"}\r\n\r\nevent: done\ndata: {"meta":{"ms":3}}\n\n',
  ]);
  assert.deepEqual(events, [
    { type: "start", conversation_id: "c9", id: "m1" },
    { type: "step", id: "s1", label: "Reading" },
    { type: "token", text: "Hello" },
    { type: "done", meta: { ms: 3 } },
  ]);
});

test("a stream that ends without done reports an error", async () => {
  const { events } = await collect(['event: token\ndata: {"text":"Part"}\n\n']);
  assert.equal(events.at(-1).type, "error");
  assert.match(events.at(-1).message, /stopped/i);
});

test("a server error event ends the reply and later events are ignored", async () => {
  const { events } = await collect([
    'event: error\ndata: {"message":"Agent offline","code":"agent_unavailable"}\n\nevent: done\ndata: {}\n\n',
  ]);
  assert.deepEqual(events, [{ type: "error", message: "Agent offline", code: "agent_unavailable" }]);
});

test("a non-2xx response emits its JSON error", async () => {
  const { events } = await collect([], { status: 502, json: { error: "Assistant service is not running" } });
  assert.deepEqual(events, [{ type: "error", message: "Assistant service is not running" }]);
});

test("a network failure emits an error", async () => {
  const events = [];
  await new Promise((resolve) => {
    streamAssistant({ message: "Hi" }, (e) => {
      events.push(e);
      resolve();
    }, { fetchImpl: async () => { throw new TypeError("Failed to fetch"); } });
  });
  assert.equal(events[0].type, "error");
  assert.match(events[0].message, /reach/i);
});

test("cancel aborts the request and emits nothing more", async () => {
  const events = [];
  let signal;
  const cancel = streamAssistant({ message: "Hi" }, (e) => events.push(e), {
    fetchImpl: (url, init) => {
      signal = init.signal;
      return new Promise((_, reject) => init.signal.addEventListener("abort", () => reject(new DOMException("x", "AbortError"))));
    },
  });
  cancel();
  await new Promise((r) => setTimeout(r, 10));
  assert.equal(signal.aborted, true);
  assert.deepEqual(events, []);
});

test("loadConversation fetches the stored conversation", async () => {
  const seen = [];
  const conv = await loadConversation("c 1", {
    fetchImpl: async (url) => {
      seen.push(url);
      return new Response(JSON.stringify({ id: "c 1", title: "T", messages: [] }), { status: 200 });
    },
  });
  assert.equal(seen[0], "/api/conversations/c%201");
  assert.equal(conv.title, "T");
  await assert.rejects(
    loadConversation("gone", { fetchImpl: async () => new Response("{}", { status: 404 }) }),
    (err) => err.status === 404,
  );
});

test("buildSnapshot adds module and page fields and drops visible when it is too large", () => {
  const base = { page: { page_id: "scrap", ui: { sel: "L1" }, visible: { n: 1 } }, path: "/aladdin-v2/scrap", title: "Scrap", plant: "delfzijl" };
  assert.deepEqual(buildSnapshot(base), {
    module_id: "aladdin-v2",
    page_id: "scrap",
    path: "/aladdin-v2/scrap",
    title: "Scrap",
    plant: "delfzijl",
    ui: { sel: "L1" },
    visible: { n: 1 },
  });
  const big = buildSnapshot({ ...base, page: { ...base.page, visible: { rows: "x".repeat(4000) } } });
  assert.equal("visible" in big, false);
  assert.deepEqual(big.ui, { sel: "L1" });
  assert.equal(buildSnapshot({ path: "/aladdin-v2", title: "Cockpit", plant: "kob", fallbackId: "cockpit" }).page_id, "cockpit");
});
