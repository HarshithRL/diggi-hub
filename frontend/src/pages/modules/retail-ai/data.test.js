import assert from "node:assert/strict";
import { describe, it } from "node:test";
import {
  CUSTOMERS,
  SEG,
  baseThr,
  buildProposals,
  drivers,
  evidence,
  generateCustomers,
  metrics,
  optimalThreshold,
} from "./data.js";

describe("retail-ai data & scoring helpers", () => {
  it("generates a deterministic 72-account synthetic dataset", () => {
    const again = generateCustomers(11);
    assert.equal(CUSTOMERS.length, 72);
    assert.equal(again.length, 72);
    assert.deepEqual(
      CUSTOMERS.slice(0, 5).map((c) => ({ id: c.id, name: c.name, p: c.p, seg: c.seg })),
      again.slice(0, 5).map((c) => ({ id: c.id, name: c.name, p: c.p, seg: c.seg })),
    );
    for (const c of CUSTOMERS) {
      assert.ok(c.p > 0 && c.p < 1);
      assert.ok(c.seg in SEG);
      assert.equal(c.series.length, 12);
    }
  });

  it("computes consistent confusion counts and matched baseline threshold", () => {
    const m = metrics(CUSTOMERS, 0.3);
    assert.equal(m.tp + m.fp + m.fn + m.tn, CUSTOMERS.length);
    assert.equal(m.flag, m.tp + m.fp);
    const bt = baseThr(CUSTOMERS, 0.3);
    const b = metrics(CUSTOMERS, bt, "pb");
    assert.ok(b.flag >= m.flag);
  });

  it("returns sorted drivers and source-backed evidence items", () => {
    const c = CUSTOMERS.find((x) => x.story === "S4") || CUSTOMERS[0];
    const d = drivers(c);
    assert.equal(d.length, 8);
    assert.ok(Math.abs(d[0].v) >= Math.abs(d[1].v));
    const ev = evidence(c);
    assert.ok(ev.every((e) => e.id.startsWith("E") && e.src.includes("gold.")));
    if (c.story === "S4") {
      assert.ok(ev.some((e) => e.f === "crm"));
    }
  });

  it("preserves decided proposals across re-runs and computes optimal threshold", () => {
    const first = buildProposals(CUSTOMERS, 14);
    assert.equal(first.length, 14);
    const approved = { ...first[0], status: "approved", reason: "" };
    const second = buildProposals(CUSTOMERS, 14, [approved, ...first.slice(1)]);
    const found = second.find((p) => p.cid === approved.cid);
    assert.equal(found.status, "approved");

    const best = optimalThreshold(CUSTOMERS, 2, 0.4);
    assert.ok(best.t >= 0.05 && best.t <= 0.9);
    assert.ok(Number.isFinite(best.v));
  });
});
