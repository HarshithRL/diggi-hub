import { test } from "node:test";
import assert from "node:assert/strict";
import { chatReducer, initialChat } from "./chatReducer.js";

const sent = () =>
  chatReducer(initialChat, { type: "send", userId: "u1", assistantId: "a1", text: "Hi", now: 1 });

test("send adds the question and an assistant turn that is thinking", () => {
  const s = sent();
  assert.equal(s.messages.length, 2);
  assert.equal(s.messages[0].role, "user");
  assert.equal(s.messages[0].text, "Hi");
  assert.equal(s.messages[1].role, "assistant");
  assert.equal(s.messages[1].status, "thinking");
  assert.equal(s.streamingId, "a1");
});

test("step events add thinking steps and step-done completes them", () => {
  let s = sent();
  s = chatReducer(s, { type: "event", id: "a1", event: { type: "step", id: "s1", label: "Reading Cockpit" } });
  s = chatReducer(s, { type: "event", id: "a1", event: { type: "step", id: "s2", label: "Querying Matrix" } });
  s = chatReducer(s, { type: "event", id: "a1", event: { type: "step-done", id: "s1" } });
  const steps = s.messages[1].steps;
  assert.deepEqual(
    steps.map((x) => [x.label, x.done]),
    [
      ["Reading Cockpit", true],
      ["Querying Matrix", false],
    ],
  );
});

test("thought-done moves the turn to streaming and tokens append text", () => {
  let s = sent();
  s = chatReducer(s, { type: "event", id: "a1", event: { type: "thought-done", seconds: 2.4 } });
  s = chatReducer(s, { type: "event", id: "a1", event: { type: "token", text: "Dec " } });
  s = chatReducer(s, { type: "event", id: "a1", event: { type: "token", text: "is high." } });
  assert.equal(s.messages[1].status, "streaming");
  assert.equal(s.messages[1].thoughtSeconds, 2.4);
  assert.equal(s.messages[1].text, "Dec is high.");
});

test("done finishes the turn, completes every step and clears streaming", () => {
  let s = sent();
  s = chatReducer(s, { type: "event", id: "a1", event: { type: "step", id: "s1", label: "Reading" } });
  s = chatReducer(s, { type: "event", id: "a1", event: { type: "done" } });
  assert.equal(s.messages[1].status, "done");
  assert.equal(s.messages[1].steps[0].done, true);
  assert.equal(s.streamingId, null);
});

test("sources, table and follow-ups attach to the turn", () => {
  let s = sent();
  s = chatReducer(s, {
    type: "event",
    id: "a1",
    event: { type: "table", table: { head: ["Period", "Value"], rows: [["Dec", "€423k"]] } },
  });
  s = chatReducer(s, { type: "event", id: "a1", event: { type: "sources", items: [{ label: "Cockpit", to: "/aladdin-v2" }] } });
  s = chatReducer(s, { type: "event", id: "a1", event: { type: "followups", items: ["Show the series"] } });
  assert.equal(s.messages[1].table.rows[0][1], "€423k");
  assert.equal(s.messages[1].sources[0].label, "Cockpit");
  assert.deepEqual(s.messages[1].followUps, ["Show the series"]);
});

test("stop keeps the partial answer and ignores late events", () => {
  let s = sent();
  s = chatReducer(s, { type: "event", id: "a1", event: { type: "token", text: "Partial" } });
  s = chatReducer(s, { type: "stop", id: "a1" });
  s = chatReducer(s, { type: "event", id: "a1", event: { type: "token", text: " late" } });
  assert.equal(s.messages[1].status, "stopped");
  assert.equal(s.messages[1].text, "Partial");
  assert.equal(s.streamingId, null);
});

test("error marks the turn failed and keeps the question for a retry", () => {
  let s = sent();
  s = chatReducer(s, { type: "event", id: "a1", event: { type: "error", message: "Connection dropped" } });
  assert.equal(s.messages[1].status, "error");
  assert.equal(s.messages[1].error, "Connection dropped");
  assert.equal(s.messages[0].text, "Hi");
});

test("restart clears an answer so it can stream again (retry or regenerate)", () => {
  let s = sent();
  s = chatReducer(s, { type: "event", id: "a1", event: { type: "step", id: "s1", label: "Reading" } });
  s = chatReducer(s, { type: "event", id: "a1", event: { type: "token", text: "old" } });
  s = chatReducer(s, { type: "event", id: "a1", event: { type: "done" } });
  s = chatReducer(s, { type: "restart", id: "a1" });
  assert.equal(s.messages[1].status, "thinking");
  assert.equal(s.messages[1].text, "");
  assert.equal(s.messages[1].steps.length, 0);
  assert.equal(s.streamingId, "a1");
});

test("clear returns an empty conversation", () => {
  assert.deepEqual(chatReducer(sent(), { type: "clear" }), initialChat);
});

test("started stores the server conversation id and later sends keep it", () => {
  let s = sent();
  s = chatReducer(s, { type: "started", id: "a1", conversationId: "c42" });
  assert.equal(s.conversationId, "c42");
  assert.equal(s.streamingId, "a1");
  s = chatReducer(s, { type: "event", id: "a1", event: { type: "done" } });
  s = chatReducer(s, { type: "send", userId: "u2", assistantId: "a2", text: "Next", now: 2 });
  assert.equal(s.conversationId, "c42");
  assert.equal(s.messages.length, 4);
});

test("load replaces the thread with a stored conversation, finished and ready to retry", () => {
  let s = sent();
  s = chatReducer(s, {
    type: "load",
    conversationId: "c7",
    messages: [
      { id: "m1", role: "user", text: "Where does scrap sit?", createdAt: 10 },
      { id: "m2", role: "assistant", text: "Mostly **delamination**.", sources: [{ label: "Scrap", to: "/aladdin-v2/scrap" }] },
    ],
  });
  assert.equal(s.conversationId, "c7");
  assert.equal(s.streamingId, null);
  assert.equal(s.messages.length, 2);
  const a = s.messages[1];
  assert.equal(a.status, "done");
  assert.equal(a.prompt, "Where does scrap sit?");
  assert.deepEqual(a.steps, []);
  assert.deepEqual(a.followUps, []);
  assert.equal(a.sources[0].label, "Scrap");
});

test("clear also forgets the conversation id", () => {
  const s = chatReducer(chatReducer(sent(), { type: "started", id: "a1", conversationId: "c1" }), { type: "clear" });
  assert.equal(s.conversationId, null);
});
