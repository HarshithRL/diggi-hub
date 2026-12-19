// Filtered page brief for the Retail dock / Assistant.
// Caps attention at 5 and KPIs at 6. Never includes customer arrays or chart series.

import { PAGE_META } from "../data.js";

const MAX_KPIS = 6;
const MAX_ATTENTION = 5;

function kpi(label, value, baseline) {
  if (value === undefined || value === null || value === "") return null;
  return { label: String(label), value: String(value), baseline: baseline ? String(baseline) : undefined };
}

function attention(id, label, reason) {
  if (!id && !label) return null;
  return {
    id: id ? String(id) : undefined,
    label: String(label || id),
    reason: reason ? String(reason).slice(0, 24) : undefined,
  };
}

function trimList(items, n) {
  return (items || []).filter(Boolean).slice(0, n);
}

/** Scope-only brief for the full Assistant page (no left-page dump). */
export function buildAssistantBrief(ctx) {
  return {
    page_id: "assistant",
    title: "Assistant",
    role: ctx?.role || "exec",
    thr: ctx?.liveSnapshot?.model_summary?.xgb_threshold ?? ctx?.thr ?? null,
  };
}

/**
 * Build a filtered brief for the page dock.
 * @param {object} opts
 * @param {string} opts.pageId
 * @param {object} opts.ctx - useRetailAI() value
 * @param {object} [opts.pageData] - optional live page payload (command/worklist/…)
 * @param {object} [opts.filters] - page-local filters not on the store
 */
export function buildPageBrief({ pageId, ctx, pageData, filters }) {
  const meta = PAGE_META[pageId] || PAGE_META.command;
  const role = ctx?.role || "exec";
  const thr = ctx?.liveSnapshot?.model_summary?.xgb_threshold ?? filters?.thr ?? null;
  const snap = pageData || ctx?.liveSnapshot || null;

  const brief = {
    page_id: pageId || "command",
    title: meta?.label || pageId || "Retail AI",
    role,
    thr,
    filters: {},
    selection: undefined,
    kpis: [],
    attention: [],
  };

  if (ctx?.selectedId) {
    brief.selection = {
      id: String(ctx.selectedId),
      name: snap?.case_profile?.customer_name || snap?.profile?.customer_name || String(ctx.selectedId),
    };
  }

  switch (pageId) {
    case "command": {
      const kpiRow = snap?.kpi || {};
      brief.kpis = trimList(
        [
          kpi("Revenue at risk", kpiRow.expected_revenue_at_risk_m_eur, "Scored portfolio"),
          kpi("High-risk accounts", kpiRow.high_risk_customers, "of scored"),
          kpi("High-band revenue", kpiRow.high_risk_annual_revenue_m_eur, "Annualized"),
          kpi("Pending reviews", snap?.review_stats?.pending, "Top-50 queue"),
        ],
        MAX_KPIS,
      );
      brief.attention = trimList(
        (snap?.top_accounts || []).map((a) =>
          attention(a.customer_id, a.customer_name, a.top_theme || a.risk_band),
        ),
        MAX_ATTENTION,
      );
      break;
    }
    case "worklist": {
      brief.filters = {
        risk_band: filters?.risk_band || ctx?.bandF || undefined,
        segment: filters?.segment || ctx?.segF || undefined,
        region: filters?.region || undefined,
        action_type: filters?.action_type || undefined,
        am_name: role === "kam" ? ctx?.activeAm || undefined : undefined,
      };
      brief.kpis = trimList(
        [kpi("Matching", snap?.total_matching, "Worklist"), kpi("Shown", (snap?.rows || []).length, "Page")],
        MAX_KPIS,
      );
      brief.attention = trimList(
        (snap?.rows || []).map((r) => attention(r.customer_id, r.customer_name, r.top_theme || r.risk_band)),
        MAX_ATTENTION,
      );
      break;
    }
    case "c360": {
      const profile = snap?.profile || snap?.case_profile || {};
      brief.selection = {
        id: String(profile.customer_id || ctx?.selectedId || ""),
        name: profile.customer_name || String(ctx?.selectedId || ""),
      };
      brief.kpis = trimList(
        [
          kpi("Risk", profile.risk_band || profile.churn_probability, "Score estimate"),
          kpi("Theme", profile.top_theme, "Top SHAP"),
          kpi("Revenue at risk", profile.revenue_at_risk_eur, "Annual × p"),
        ],
        MAX_KPIS,
      );
      brief.attention = trimList(
        (snap?.drivers || snap?.case_drivers || []).slice(0, MAX_ATTENTION).map((d, i) =>
          attention(`D${i + 1}`, d.feature || d.theme, d.direction || d.theme),
        ),
        MAX_ATTENTION,
      );
      break;
    }
    case "segments": {
      brief.filters = { mode: filters?.mode || "segment" };
      brief.kpis = trimList(
        [kpi("Groups", (snap?.groups || snap?.segments || []).length, "Visible")],
        MAX_KPIS,
      );
      brief.attention = trimList(
        (snap?.groups || snap?.segments || []).map((g) =>
          attention(g.id || g.segment || g.label, g.label || g.segment, g.reason || g.band),
        ),
        MAX_ATTENTION,
      );
      break;
    }
    case "review": {
      brief.kpis = trimList(
        [
          kpi("Pending", snap?.stats?.pending ?? snap?.review_stats?.pending, "Queue"),
          kpi("Approved", snap?.stats?.approved, "Today"),
        ],
        MAX_KPIS,
      );
      brief.attention = trimList(
        (snap?.proposals || snap?.rows || []).map((p) =>
          attention(p.customer_id, p.customer_name, p.suggested_action),
        ),
        MAX_ATTENTION,
      );
      break;
    }
    case "model": {
      const m = snap?.model_summary || snap?.metrics || {};
      brief.kpis = trimList(
        [
          kpi("PR-AUC", m.pr_auc || m.xgb_pr_auc, "Test"),
          kpi("Brier", m.brier || m.xgb_brier, "Test"),
          kpi("Threshold", m.xgb_threshold || thr, "High band"),
        ],
        MAX_KPIS,
      );
      break;
    }
    case "data": {
      const dq = snap?.dq_summary || {};
      brief.kpis = trimList(
        [
          kpi("PASS", dq.sources_pass, "DQ"),
          kpi("UNDER", dq.sources_under, "DQ"),
          kpi("Quarantine", dq.quarantine_rows, "Rows"),
        ],
        MAX_KPIS,
      );
      break;
    }
    case "playbooks": {
      brief.kpis = trimList([kpi("Rules", Object.keys(ctx?.rulesEnabled || {}).length, "R1–R7")], MAX_KPIS);
      break;
    }
    case "agentops":
    case "audit":
    default: {
      brief.filters = filters || {};
      break;
    }
  }

  // Drop empty containers so the JSON stays short.
  if (!brief.selection?.id) delete brief.selection;
  if (!Object.values(brief.filters || {}).some((v) => v !== undefined && v !== "" && v !== null)) {
    delete brief.filters;
  }
  if (!brief.kpis?.length) delete brief.kpis;
  if (!brief.attention?.length) delete brief.attention;
  if (brief.thr === null || brief.thr === undefined) delete brief.thr;

  return brief;
}
