import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { buildAssistantBrief, buildPageBrief } from "./pageBrief.js";

describe("pageBrief", () => {
  it("assistant brief is scope-only", () => {
    const brief = buildAssistantBrief({
      role: "kam",
      liveSnapshot: { model_summary: { xgb_threshold: 0.24 }, top_accounts: [{ customer_id: "1" }] },
      selectedId: "999",
    });
    assert.equal(brief.page_id, "assistant");
    assert.equal(brief.role, "kam");
    assert.equal(brief.thr, 0.24);
    assert.equal(brief.attention, undefined);
    assert.equal(brief.kpis, undefined);
  });

  it("worklist brief caps attention at 5 and omits full customer array", () => {
    const rows = Array.from({ length: 20 }, (_, i) => ({
      customer_id: `C${i}`,
      customer_name: `Customer ${i}`,
      top_theme: "Delivery",
      risk_band: "High",
    }));
    const brief = buildPageBrief({
      pageId: "worklist",
      ctx: { role: "exec", bandF: "High", selectedId: "" },
      pageData: { rows, total_matching: 200 },
      filters: { risk_band: "High", action_type: "early_warning" },
    });
    assert.equal(brief.page_id, "worklist");
    assert.equal(brief.filters.risk_band, "High");
    assert.ok(brief.attention.length <= 5);
    assert.equal(brief.rows, undefined);
    assert.ok(!JSON.stringify(brief).includes('"customer_id":"C19"'));
  });
});
