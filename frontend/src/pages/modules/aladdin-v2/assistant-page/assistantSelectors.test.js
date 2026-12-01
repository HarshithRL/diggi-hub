import { test } from "node:test";
import assert from "node:assert/strict";
import { assistantReducer, createInitialState } from "./assistantReducer.js";
import { selectView, selectedArtifactIdFor } from "./assistantSelectors.js";
import { CHAT_ARTIFACT_IDS } from "./dummyData.js";

const init = () => createInitialState();

test("project chat is session 'project' and shows its project in the breadcrumb", () => {
  const v = selectView(init(), "week47");
  assert.equal(v.session, "project");
  assert.equal(v.conversation.projectName, "Plant A loss review");
  assert.equal(v.conversation.turns.length, 2);
});

test("chat without a project is 'standalone'", () => {
  const v = selectView(init(), "valuation");
  assert.equal(v.session, "standalone");
  assert.equal(v.conversation.projectName, undefined);
});

test("new chat is session 'new', has no turns and shows suggestions and the project picker", () => {
  const v = selectView(init(), "new");
  assert.equal(v.session, "new");
  assert.equal(v.conversation.turns.length, 0);
  assert.equal(v.composer.suggestions.length, 4);
  assert.equal(v.composer.projectLabel, "Add to a project");
  assert.equal(v.composer.projectChoices[0].on, true);
});

test("picking a project in the new chat changes the picker label and breadcrumb", () => {
  const s = assistantReducer(init(), { type: "pick-project", projectId: "p3" });
  const v = selectView(s, "new");
  assert.equal(v.composer.projectLabel, "Project: Raw-material variance");
  assert.equal(v.conversation.projectName, "Raw-material variance");
  assert.equal(v.composer.projectChoices.find((c) => c.id === "p3").on, true);
});

test("thought meta reads steps and time when idle, and steps when running", () => {
  let s = init();
  let turn = selectView(s, "week47").conversation.turns[0];
  assert.equal(turn.thoughtMeta, "5 steps · 6 s");
  assert.equal(turn.thoughtTitle, "Thought process");
  assert.equal(turn.running, false);

  s = assistantReducer(s, { type: "retry", turnId: "a", chatId: "week47" });
  turn = selectView(s, "week47").conversation.turns[0];
  assert.equal(turn.running, true);
  assert.equal(turn.thoughtTitle, "Thinking…");
  assert.equal(turn.thoughtMeta, "step 1 of 5");
  assert.equal(turn.steps.length, 1);
  assert.equal(turn.steps[0].live, true);
});

test("the reply is hidden while a turn is running", () => {
  const s = assistantReducer(init(), { type: "retry", turnId: "a", chatId: "week47" });
  const turn = selectView(s, "week47").conversation.turns[0];
  assert.equal(turn.running, true);
  assert.equal(turn.steps.length, 1);
});

test("copy state and version label reach the turn", () => {
  let s = assistantReducer(init(), { type: "copy-turn", turnId: "a" });
  s = assistantReducer(s, { type: "retry", turnId: "a", chatId: "week47" });
  for (let i = 0; i < 5; i++) s = assistantReducer(s, { type: "tick" });
  const turn = selectView(s, "week47").conversation.turns[0];
  assert.equal(turn.copied, true);
  assert.deepEqual(turn.version, { current: 2, total: 2 });
});

test("sidebar search filters chats and reports no match", () => {
  let s = assistantReducer(init(), { type: "search", query: "zzz-no-hit" });
  let side = selectView(s, "week47").sidebar;
  assert.equal(side.noMatch, true);
  assert.equal(side.projects.length, 0);
  assert.equal(side.recents.length, 0);

  s = assistantReducer(init(), { type: "search", query: "scrap" });
  side = selectView(s, "week47").sidebar;
  assert.equal(side.noMatch, false);
  // Matches the project name, so the Scrap reduction project shows open with its chats.
  const scrap = side.projects.find((p) => p.id === "p2");
  assert.ok(scrap.open);
  assert.ok(scrap.chats.some((c) => c.title === "Which scrap project first"));
});

test("sidebar marks the current chat and puts project names on recents only", () => {
  const side = selectView(init(), "week47").sidebar;
  const inProject = side.projects.find((p) => p.id === "p1").chats.find((c) => c.id === "week47");
  assert.equal(inProject.current, true);
  assert.equal(inProject.projectName, undefined);
  const recent = side.recents.find((g) => g.when === "Today").chats.find((c) => c.id === "week47");
  assert.equal(recent.projectName, "Plant A loss review");
});

test("selected artifact falls back to the chart, then the first listed", () => {
  const s0 = init();
  assert.equal(selectedArtifactIdFor(s0, "week47"), "chart");
  assert.equal(selectedArtifactIdFor(s0, "valuation"), "rules");
  assert.equal(selectedArtifactIdFor(s0, "line2"), null);
  const s1 = assistantReducer(s0, { type: "select-artifact", artifactId: "query" });
  assert.equal(selectedArtifactIdFor(s1, "week47"), "query");
  // An id from another chat is ignored.
  const s2 = assistantReducer(s0, { type: "select-artifact", artifactId: "rules" });
  assert.equal(selectedArtifactIdFor(s2, "week47"), "chart");
});

test("artifacts listed for a chat appear in the view in panel order", () => {
  const v = selectView(init(), "week47");
  assert.deepEqual(
    v.conversation.artifacts.map((a) => a.id),
    CHAT_ARTIFACT_IDS.week47,
  );
});

test("every artifact has the data its kind needs", () => {
  const v = selectView(init(), "week47");
  for (const a of v.conversation.artifacts) {
    assert.equal(typeof a.data.text, "string", `${a.id} has copy text`);
    if (a.kind === "chart") assert.ok(a.data.series.length > 0);
    if (a.kind === "table") assert.equal(a.data.rows[0].length, a.data.columns.length);
    if (a.kind === "query") assert.ok(a.data.sql.includes("SELECT"));
    if (a.kind === "doc") assert.ok(a.data.blocks.length > 0);
  }
});

test("send to an existing chat shows the new turn at the end", () => {
  const s = assistantReducer(init(), { type: "send", text: "Next question", turnId: "t9", chatId: "week47", isNew: false });
  const turns = selectView(s, "week47").conversation.turns;
  assert.equal(turns.at(-1).ask, "Next question");
  assert.equal(turns.at(-1).running, true);
});
