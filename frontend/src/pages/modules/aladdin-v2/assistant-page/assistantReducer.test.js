import { test } from "node:test";
import assert from "node:assert/strict";
import { assistantReducer, createInitialState } from "./assistantReducer.js";

const init = () => createInitialState();

test("retry plays steps one tick at a time, then adds a version", () => {
  let s = assistantReducer(init(), { type: "retry", turnId: "a", chatId: "week47" });
  assert.equal(s.running.step, 1);
  assert.equal(s.running.total, 5);
  assert.equal(s.ui.a.thoughtOpen, true);
  for (let i = 0; i < 4; i++) s = assistantReducer(s, { type: "tick" });
  assert.equal(s.running.step, 5);
  assert.equal(s.ui.a?.version, undefined, "no new version before the last tick");
  s = assistantReducer(s, { type: "tick" });
  assert.equal(s.running, null);
  assert.deepEqual(s.ui.a.version, { cur: 2, total: 2 });
});

test("versions move within bounds", () => {
  let s = assistantReducer(init(), { type: "retry", turnId: "a", chatId: "week47" });
  for (let i = 0; i < 5; i++) s = assistantReducer(s, { type: "tick" });
  s = assistantReducer(s, { type: "version", turnId: "a", delta: -1 });
  assert.equal(s.ui.a.version.cur, 1);
  s = assistantReducer(s, { type: "version", turnId: "a", delta: -1 });
  assert.equal(s.ui.a.version.cur, 1, "cannot go below 1");
  s = assistantReducer(s, { type: "version", turnId: "a", delta: 1 });
  s = assistantReducer(s, { type: "version", turnId: "a", delta: 1 });
  assert.equal(s.ui.a.version.cur, 2, "cannot go above total");
});

test("feedback toggles and clears the reason", () => {
  let s = assistantReducer(init(), { type: "feedback", turnId: "a", value: "down" });
  assert.equal(s.ui.a.feedback, "down");
  s = assistantReducer(s, { type: "reason", turnId: "a", reason: "Too long" });
  assert.equal(s.ui.a.reason, "Too long");
  s = assistantReducer(s, { type: "feedback", turnId: "a", value: "down" });
  assert.equal(s.ui.a.feedback, null, "same button again clears it");
  assert.equal(s.ui.a.reason, null);
  s = assistantReducer(s, { type: "feedback", turnId: "a", value: "up" });
  assert.equal(s.ui.a.feedback, "up");
});

test("thought toggle starts from the turn's default", () => {
  let s = assistantReducer(init(), { type: "toggle-thought", turnId: "a" }); // a opens by default, so this closes it
  assert.equal(s.ui.a.thoughtOpen, false);
  s = assistantReducer(s, { type: "toggle-thought", turnId: "b" }); // b is closed by default, so this opens it
  assert.equal(s.ui.b.thoughtOpen, true);
});

test("send adds a turn and starts a send run in the target chat", () => {
  const s = assistantReducer(init(), {
    type: "send",
    text: "  Hello  ",
    turnId: "t1",
    chatId: "week47",
    isNew: false,
  });
  const turns = s.threads.week47;
  assert.equal(turns.at(-1).id, "t1");
  assert.equal(turns.at(-1).ask, "Hello");
  assert.equal(s.running.kind, "send");
  assert.equal(s.running.chatId, "week47");
});

test("send to the new chat creates the chat, keeps the project and clears the picker", () => {
  let s = assistantReducer(init(), { type: "pick-project", projectId: "p2" });
  s = assistantReducer(s, {
    type: "send",
    text: "Which scrap project first and why",
    turnId: "t2",
    chatId: "c1",
    isNew: true,
    projectId: "p2",
  });
  assert.equal(s.chats.c1.projectId, "p2");
  assert.equal(s.chats.c1.group, "Today");
  assert.equal(s.threads.c1.length, 1);
  assert.equal(s.newProjectId, null);
  assert.equal(s.openProjects.p2, true);
});

test("empty send is ignored", () => {
  const s0 = init();
  assert.equal(assistantReducer(s0, { type: "send", text: "   ", turnId: "x", chatId: "week47", isNew: false }), s0);
});

test("reset-transient keeps a run for the same chat, drops one for another", () => {
  let s = assistantReducer(init(), { type: "retry", turnId: "a", chatId: "week47" });
  assert.ok(assistantReducer(s, { type: "reset-transient", chatId: "week47" }).running);
  assert.equal(assistantReducer(s, { type: "reset-transient", chatId: "line2" }).running, null);
});

test("artifact selection opens the panel and resets the copy flag", () => {
  let s = assistantReducer(init(), { type: "toggle-artifacts" });
  assert.equal(s.artifactsOpen, false);
  s = assistantReducer(s, { type: "copy-artifact" });
  s = assistantReducer(s, { type: "select-artifact", artifactId: "query" });
  assert.equal(s.artifactsOpen, true);
  assert.equal(s.artifactId, "query");
  assert.equal(s.artifactCopied, false);
});

test("search and project toggles", () => {
  let s = assistantReducer(init(), { type: "search", query: "line" });
  assert.equal(s.query, "line");
  s = assistantReducer(s, { type: "toggle-project", projectId: "p1" });
  assert.equal(s.openProjects.p1, false);
  s = assistantReducer(s, { type: "reveal-project", projectId: "p3" });
  assert.equal(s.query, "", "reveal clears the search");
  assert.equal(s.openProjects.p3, true);
});

test("unknown actions return the same state object", () => {
  const s0 = init();
  assert.equal(assistantReducer(s0, { type: "nope" }), s0);
});

test("reducer does not mutate the previous state", () => {
  const s0 = init();
  const snapshot = JSON.stringify(s0);
  assistantReducer(s0, { type: "retry", turnId: "a", chatId: "week47" });
  assistantReducer(s0, { type: "feedback", turnId: "a", value: "up" });
  assert.equal(JSON.stringify(s0), snapshot);
});

test("sidebar preference is stored as open, closed or null", () => {
  let s = init();
  assert.equal(s.sidePref, null);
  s = assistantReducer(s, { type: "sidebar-pref", value: "closed" });
  assert.equal(s.sidePref, "closed");
  const same = assistantReducer(s, { type: "sidebar-pref", value: "closed" });
  assert.equal(same, s, "same value keeps the same object");
  assert.equal(assistantReducer(s, { type: "sidebar-pref", value: null }).sidePref, null);
  assert.equal(createInitialState("open").sidePref, "open");
});
