import { test } from "node:test";
import assert from "node:assert/strict";
import { buildPlan, parseRichText, pickScenario, runMockStream, tokenize } from "./chatModel.js";

test("pickScenario routes December occupation questions to the occupation answer", () => {
  assert.equal(pickScenario("Why is December's occupation variance so high?").id, "occupation");
});

test("pickScenario routes cost-centre questions to the centres answer", () => {
  assert.equal(pickScenario("Which cost centres drive it?").id, "centres");
});

test("pickScenario falls back to help, and 'fail' forces the error scenario", () => {
  assert.equal(pickScenario("hello there").id, "help");
  assert.equal(pickScenario("please fail on this").id, "error");
});

test("tokenize keeps every character so the streamed text rebuilds exactly", () => {
  const text = "Dec is **€423k**.\n\n- one\n- two";
  const tokens = tokenize(text);
  assert.equal(tokens.join(""), text);
  assert.ok(tokens.length > 3, "text is split into several tokens");
});

test("buildPlan shows thinking before any token and finishes with done", () => {
  const plan = buildPlan(pickScenario("occupation"));
  const types = plan.map((p) => p.event.type);
  const firstToken = types.indexOf("token");
  assert.ok(types.indexOf("step") >= 0, "has thinking steps");
  assert.ok(types.indexOf("step") < firstToken, "steps come before the answer");
  assert.ok(types.indexOf("thought-done") < firstToken, "thinking ends before the answer");
  assert.equal(types.at(-1), "done");
});

test("buildPlan offsets never go backwards", () => {
  const plan = buildPlan(pickScenario("centres"));
  for (let i = 1; i < plan.length; i++) {
    assert.ok(plan[i].at >= plan[i - 1].at, `event ${i} is not before event ${i - 1}`);
  }
});

test("the error scenario ends with an error event instead of done", () => {
  const types = buildPlan(pickScenario("fail")).map((p) => p.event.type);
  assert.equal(types.at(-1), "error");
  assert.ok(!types.includes("done"));
});

test("runMockStream emits events in order and cancel stops the rest", () => {
  const scheduled = [];
  const timers = {
    setTimeout(fn, ms) {
      const t = { fn, ms, cleared: false };
      scheduled.push(t);
      return t;
    },
    clearTimeout(t) {
      t.cleared = true;
    },
  };
  const got = [];
  const cancel = runMockStream(
    [
      { at: 0, event: { type: "a" } },
      { at: 10, event: { type: "b" } },
      { at: 20, event: { type: "c" } },
    ],
    (e) => got.push(e.type),
    timers,
  );
  assert.deepEqual(
    scheduled.map((t) => t.ms),
    [0, 10, 20],
  );
  scheduled[0].fn();
  scheduled[1].fn();
  cancel();
  assert.deepEqual(got, ["a", "b"]);
  assert.equal(scheduled[2].cleared, true);
});

test("parseRichText splits paragraphs, bullets and bold without any HTML", () => {
  const blocks = parseRichText("Dec is **€423k**.\n\nWhat stands out:\n\n- one\n- **two**");
  assert.deepEqual(blocks, [
    { type: "p", lines: [[{ text: "Dec is " }, { text: "€423k", bold: true }, { text: "." }]] },
    { type: "p", lines: [[{ text: "What stands out:" }]] },
    {
      type: "ul",
      items: [[{ text: "one" }], [{ text: "two", bold: true }]],
    },
  ]);
});
