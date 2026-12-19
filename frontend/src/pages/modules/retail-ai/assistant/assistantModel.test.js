import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { CUSTOMERS, INITIAL_RUNS, buildProposals } from "../data.js";
import { buildAnswer, buildPlan, pageIdFromPath, runMockStream } from "./assistantModel.js";

const baseCtx = {
  customers: CUSTOMERS,
  scopedCustomers: CUSTOMERS,
  activeCustomer: CUSTOMERS[0],
  thr: 0.3,
  proposals: buildProposals(CUSTOMERS, 14),
  runs: INITIAL_RUNS,
};

describe("retail-ai assistantModel", () => {
  it("extracts page ids from module paths", () => {
    assert.equal(pageIdFromPath("/retail-ai/command"), "command");
    assert.equal(pageIdFromPath("/retail-ai/c360/C-1001"), "c360");
    assert.equal(pageIdFromPath("/retail-ai/unknown"), "command");
  });

  it("answers priority questions with a table and SQL", () => {
    const ans = buildAnswer("Who should I chase first?", baseCtx);
    assert.ok(ans.table?.rows.length === 5);
    assert.ok(ans.sql?.includes("SELECT"));
    assert.ok(ans.sources?.length > 0);
  });

  it("cites evidence IDs when explaining an account", () => {
    const ans = buildAnswer("Why is this account high risk?", baseCtx);
    assert.ok(ans.text.includes(baseCtx.activeCustomer.name));
    assert.ok(ans.text.includes("rule baseline"));
  });

  it("builds a complete streaming plan ending in done", () => {
    const ans = buildAnswer("Which plant drives service-hit accounts?", baseCtx);
    const plan = buildPlan(ans);
    assert.equal(plan[plan.length - 1].event.type, "done");
    assert.ok(plan.some((p) => p.event.type === "sql"));
    assert.ok(plan.some((p) => p.event.type === "token"));
  });

  it("streams events without throwing Illegal invocation on timer receiver", async () => {
    const origSet = globalThis.setTimeout;
    const origClear = globalThis.clearTimeout;
    const seen = [];
    // Simulate browser Window.setTimeout receiver check.
    globalThis.setTimeout = function setTimeoutStrict(fn, ms) {
      if (this !== globalThis) throw new TypeError("Illegal invocation");
      return origSet(fn, 0);
    };
    globalThis.clearTimeout = function clearTimeoutStrict(h) {
      if (this !== globalThis) throw new TypeError("Illegal invocation");
      return origClear(h);
    };
    try {
      const cancel = runMockStream([{ at: 0, event: { type: "done" } }], (e) => seen.push(e));
      await new Promise((r) => origSet(r, 15));
      cancel();
      assert.equal(seen[0]?.type, "done");
    } finally {
      globalThis.setTimeout = origSet;
      globalThis.clearTimeout = origClear;
    }
  });
});
