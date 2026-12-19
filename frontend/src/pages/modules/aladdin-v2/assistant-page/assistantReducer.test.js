import { test } from "node:test";
import assert from "node:assert/strict";
import { assistantReducer, createInitialState, turnsFromMessages } from "./assistantReducer.js";

const init = (opts) => createInitialState(opts);

const MODELS_PAYLOAD = {
  default: "default",
  models: [
    { id: "claude-haiku-4-5", label: "Claude Haiku 4.5", family: "anthropic", description: "Fast Claude", is_default: true },
    { id: "claude-sonnet-4-6", label: "Claude Sonnet 4.6", family: "anthropic", description: "Primary model", is_default: false },
    { id: "gpt-5-6-luna", label: "GPT-5.6 Luna", family: "openai", description: "Luna", is_default: false },
  ],
  aliases: [
    { id: "default", target: "claude-haiku-4-5", label: "Default · Claude Haiku 4.5", family: "anthropic", description: "Fast Claude" },
    { id: "reasoning", target: "gpt-5-6-luna", label: "Reasoning · GPT-5.6 Luna", family: "openai", description: "Luna" },
  ],
};

test("models-loaded populates models & aliases and falls back when selectedModelId is unknown", () => {
  let s = assistantReducer(init({ selectedModelId: "gpt-5" }), { type: "models-loaded", payload: MODELS_PAYLOAD });
  assert.equal(s.selectedModelId, "default");
  assert.equal(s.models.length, 5);
  assert.equal(s.models.some((m) => m.id === "gpt-5"), false);

  s = assistantReducer(s, { type: "toggle-model-menu" });
  assert.equal(s.modelMenuOpen, true);
  s = assistantReducer(s, { type: "pick-model", modelId: "claude-sonnet-4-6" });
  assert.equal(s.selectedModelId, "claude-sonnet-4-6");
  assert.equal(s.modelMenuOpen, false);

  // Preserves valid selection across reload.
  s = assistantReducer(s, { type: "models-loaded", payload: MODELS_PAYLOAD });
  assert.equal(s.selectedModelId, "claude-sonnet-4-6");
});

test("streaming turn promotes pending chat on start and maps steps, tokens, table, sources and done", () => {
  const tempChatId = "pending_t1";
  let s = assistantReducer(init({ selectedModelId: "reasoning" }), {
    type: "send-start",
    chatId: tempChatId,
    turnId: "t1",
    text: "  Scrap savings?  ",
    modelId: "reasoning",
    nowMs: 1700000000000,
  });
  assert.equal(s.running.chatId, tempChatId);
  assert.equal(s.threads[tempChatId][0].ask, "Scrap savings?");

  const realId = "cv_" + "a".repeat(32);
  s = assistantReducer(s, { type: "stream-started", tempChatId, conversationId: realId, turnId: "t1" });
  assert.equal(s.running.chatId, realId);
  assert.equal(s.threads[tempChatId], undefined);
  assert.equal(s.threads[realId].length, 1);

  s = assistantReducer(s, { type: "stream-event", chatId: realId, turnId: "t1", event: { type: "step", id: "s1", label: "Reading scrap" } });
  s = assistantReducer(s, { type: "stream-event", chatId: realId, turnId: "t1", event: { type: "step-done", id: "s1" } });
  s = assistantReducer(s, { type: "stream-event", chatId: realId, turnId: "t1", event: { type: "thought-done", seconds: 1.4 } });
  s = assistantReducer(s, { type: "stream-event", chatId: realId, turnId: "t1", event: { type: "token", text: "First para.\n\nSecond para." } });
  s = assistantReducer(s, {
    type: "stream-event",
    chatId: realId,
    turnId: "t1",
    event: { type: "table", table: { head: ["Cat", "EUR"], rows: [["A", "€266k"]] } },
  });
  s = assistantReducer(s, {
    type: "stream-event",
    chatId: realId,
    turnId: "t1",
    event: { type: "sources", items: [{ label: "Scrap", to: "/aladdin-v2/scrap" }] },
  });
  s = assistantReducer(s, {
    type: "stream-event",
    chatId: realId,
    turnId: "t1",
    event: { type: "followups", items: ["Next?"] },
  });
  s = assistantReducer(s, {
    type: "stream-event",
    chatId: realId,
    turnId: "t1",
    event: { type: "done", id: "a_1", meta: { model: "gpt-5-6-luna" } },
  });

  const turn = s.threads[realId][0];
  assert.equal(turn.running, false);
  assert.equal(turn.model, "gpt-5-6-luna");
  assert.deepEqual(turn.paragraphs, ["First para.", "Second para."]);
  assert.deepEqual(turn.artifactIds, ["t1-table", "t1-sources"]);
  assert.deepEqual(s.artifactsByChat[realId]["t1-table"].data.columns, ["Cat", "EUR"]);
  assert.deepEqual(s.followupsByChat[realId], ["Next?"]);
  assert.equal(s.running, null);
});

test("stream error records error message and stops running", () => {
  const cid = "cv_" + "b".repeat(32);
  let s = assistantReducer(init(), { type: "send-start", chatId: cid, turnId: "t2", text: "Hi" });
  s = assistantReducer(s, {
    type: "stream-event",
    chatId: cid,
    turnId: "t2",
    event: { type: "error", message: "Model unavailable" },
  });
  assert.equal(s.running, null);
  assert.equal(s.threads[cid][0].running, false);
  assert.equal(s.threads[cid][0].error, "Model unavailable");
});

test("turnsFromMessages converts agent_server history messages to turns and artifacts", () => {
  const { turns, artifacts } = turnsFromMessages([
    { id: "u1", role: "user", text: "Show scrap" },
    {
      id: "a1",
      role: "assistant",
      text: "Here are the numbers.",
      steps: [{ id: "s1", label: "Reading scrap", done: true }],
      table: { head: ["Cause", "EUR"], rows: [["Edge", "€10k"]] },
      sources: [{ label: "Scrap", to: "/aladdin-v2/scrap" }],
    },
  ]);
  assert.equal(turns.length, 1);
  assert.equal(turns[0].ask, "Show scrap");
  assert.deepEqual(turns[0].paragraphs, ["Here are the numbers."]);
  assert.deepEqual(turns[0].artifactIds, ["a1-table", "a1-sources"]);
  assert.equal(artifacts["a1-table"].kind, "table");
  assert.equal(artifacts["a1-sources"].kind, "doc");
});

test("feedback toggles and clears the reason", () => {
  const cid = "cv_" + "c".repeat(32);
  let s = assistantReducer(init(), { type: "send-start", chatId: cid, turnId: "t1", text: "Q" });
  s = assistantReducer(s, { type: "feedback", turnId: "t1", value: "down" });
  assert.equal(s.ui.t1.feedback, "down");
  s = assistantReducer(s, { type: "reason", turnId: "t1", reason: "Too long" });
  assert.equal(s.ui.t1.reason, "Too long");
  s = assistantReducer(s, { type: "feedback", turnId: "t1", value: "down" });
  assert.equal(s.ui.t1.feedback, null);
  assert.equal(s.ui.t1.reason, null);
});
