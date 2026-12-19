// Mock engine for Retail AI's Diggibyte Assistant dock.
// Pure module — no React/DOM dependencies — so it can be unit-tested with `node --test`.

import {
  BASE_PATH,
  RULE,
  SEG,
  atRisk,
  bandOf,
  baseThr,
  drivers,
  dropped,
  evidence,
  fm,
  metrics,
  pct,
  priority,
  ruleOf,
} from "../data.js";

export const SUGGESTIONS_BY_PAGE = {
  command: ["What changed this week?", "Who should I chase first?", "Explain the threshold"],
  segments: ["Show high-risk accounts in CEE", "What is silent erosion?", "Which plant drives service-hit accounts?"],
  worklist: ["Who should I call first?", "Draft a call brief for the top account", "Why is the top account high risk?"],
  c360: ["Why is this account high risk?", "Draft a call brief", "Is it the market or us?"],
  agentops: ["What did the last run do?", "What needs human review?", "Which claims were removed?"],
  review: ["Summarise pending proposals", "What needs senior review?", "Why was a claim removed?"],
  playbooks: ["Which rule triggers most?", "Which accounts trigger R2?"],
  model: ["Explain the threshold", "How does the model beat the baseline?", "What is the best threshold by money?"],
  data: ["How fresh is the data?", "Which tables feed the score?"],
  audit: ["What did the AI do today?", "Show decisions this week"],
};

export function pageIdFromPath(pathname) {
  const clean = String(pathname || "").replace(/^\/retail-ai\/?/, "");
  const head = clean.split("/")[0];
  return head && head in SUGGESTIONS_BY_PAGE ? head : "command";
}

export function tokenize(text) {
  return String(text || "").match(/\S+\s*|\s+/g) || [];
}

/**
 * Generates a structured mock reply from the live synthetic Retail AI context.
 */
export function buildAnswer(query, ctx) {
  const q = String(query || "").toLowerCase();
  const { customers, scopedCustomers, activeCustomer, thr, proposals, runs } = ctx;
  const c = activeCustomer || scopedCustomers[0] || customers[0];
  const m = metrics(customers, thr);

  if (/why|explain.*(account|score)|high risk|driver/.test(q) && !/threshold/.test(q)) {
    const ev = evidence(c);
    const items = ev.slice(0, 3).map((e) => `${e.t.split(" (")[0]} [${e.id}]`).join("; ");
    return {
      steps: ["Loading account score and SHAP drivers", "Checking verified evidence IDs", "Running grounding filter"],
      text:
        `**${c.name}** is at **${pct(c.p)}** (${bandOf(c.p, thr)} band at threshold ${thr.toFixed(2)}). ${items}.\n\n` +
        `The rule baseline gives only **${pct(c.pb)}**, so the model captures more than recency. Segment: **${c.seg}**.\n\n` +
        `I could not support ${dropped(c)} with any evidence row, so I left it out.`,
      sources: [{ label: `Customer 360 · ${c.name}`, to: `${BASE_PATH}/c360/${c.id}` }],
      meta: "gold.customer_risk_score, gold.customer_shap, gold.evidence_items",
      followUps: ["Draft a call brief", "Is it the market or us?", "Who should I chase first?"],
    };
  }

  if (/market|us\?|slowdown|country/.test(q)) {
    return {
      steps: ["Querying country market index", "Comparing account trend against peers"],
      text:
        `**${c.country}** accounts overall are down; **${c.name}** is **${pct(c.trend)}** against its own 12-month average.\n\n` +
        "Where the whole country falls, I tag it so peers are not over-flagged (story S6 in the synthetic spec). Compare with peers in the segments map before acting.",
      sources: [{ label: "Customer segments", to: `${BASE_PATH}/segments` }],
      meta: "ext_market_index, gold.fact_order_line",
      followUps: ["Why is this account high risk?", "Which plant drives service-hit accounts?"],
    };
  }

  if (/draft|call brief|email/.test(q)) {
    const ev = evidence(c);
    const actions = drivers(c)
      .filter((x) => x.v > 0.12)
      .slice(0, 2)
      .map((x) => RULE[ruleOf[x.f]].n);
    const draft = [
      `Open with: ${ev.slice(0, 2).map((e) => `${e.t.split(" (")[0]} [${e.id}]`).join("; ")}.`,
      `Propose: ${actions.join("; ") || "check-in on Q1 plans"}.`,
      "Ask: priorities and a follow-up date.",
      "Do not mention the churn score.",
    ].join("\n");
    return {
      steps: ["Gathering verified evidence for call brief", "Selecting approved playbook actions"],
      text: `Draft call brief for **${c.name}** (not sent). It becomes an official draft once approved in review:`,
      draft,
      sources: [
        { label: `Customer 360 · ${c.name}`, to: `${BASE_PATH}/c360/${c.id}` },
        { label: "Review queue", to: `${BASE_PATH}/review` },
      ],
      meta: "gold.evidence_items, playbook R1–R7",
      followUps: ["Summarise pending proposals", "Why is this account high risk?"],
    };
  }

  if (/first|chase|top|priority|call first|who should/.test(q)) {
    const top = [...scopedCustomers].sort((a, b) => priority(b) - priority(a)).slice(0, 5);
    return {
      steps: ["Ranking accounts by expected margin to save", "Formatting SQL and top 5 summary"],
      text: `Top **${top.length}** accounts by expected margin you can save at threshold **${thr.toFixed(2)}**:`,
      table: {
        head: ["Account", "Risk", "At risk", "Top driver"],
        rows: top.map((x) => [x.name, pct(x.p), fm(atRisk(x)), drivers(x)[0].name]),
      },
      sql:
        "SELECT customer_id, churn_prob, revenue_k,\n" +
        "       churn_prob * revenue_k * 0.28 * 0.45 AS priority\n" +
        "FROM northvale_demo.gold.customer_risk_score\n" +
        "WHERE as_of = '2026-12-15'\n" +
        "ORDER BY priority DESC\nLIMIT 5;",
      sources: [{ label: "Worklist", to: `${BASE_PATH}/worklist` }],
      meta: "gold.customer_risk_score",
      followUps: ["Draft a call brief for the top account", "Explain the threshold"],
    };
  }

  if (/best threshold|by money|net value/.test(q)) {
    return {
      steps: ["Locating threshold optimizer controls"],
      text:
        "Open **Model lab → Pick the threshold by money**. It sweeps thresholds and uses cost per outreach, save rate and margin on the hold-out. I do not change the threshold myself.",
      sources: [{ label: "Model lab", to: `${BASE_PATH}/model` }],
      meta: "gold.customer_risk_score (hold-out)",
      followUps: ["How does the model beat the baseline?", "Explain the threshold"],
    };
  }

  if (/threshold/.test(q)) {
    return {
      steps: ["Evaluating confusion matrix at current threshold"],
      text:
        `The alert threshold is **${thr.toFixed(2)}**: accounts at or above it are flagged (**${m.flag}** accounts, precision **${pct(m.prec)}**, recall **${pct(m.rec)}**).\n\n` +
        "Lower it to catch more churners at the price of more false alarms. It applies to every page.",
      sources: [{ label: "Model lab", to: `${BASE_PATH}/model` }],
      meta: "gold.customer_risk_score (hold-out)",
      followUps: ["How does the model beat the baseline?", "What is the best threshold by money?"],
    };
  }

  if (/baseline|beat/.test(q)) {
    const bt = baseThr(customers, thr);
    const b = metrics(customers, bt, "pb");
    return {
      steps: ["Matching rule baseline to flagged count", "Comparing recall metrics"],
      text:
        `At the same **${m.flag}** flagged accounts, the AI model catches **${pct(m.rec)}** of churners against **${pct(b.rec)}** for the simple "no order in 90 days" rule.\n\n` +
        "That gap is the case for the model; the data is synthetic, so no production claim.",
      sources: [{ label: "Model lab", to: `${BASE_PATH}/model` }],
      meta: "gold.customer_risk_score, baseline rule",
      followUps: ["Explain the threshold", "What is the best threshold by money?"],
    };
  }

  if (/silent|erosion/.test(q)) {
    return {
      steps: ["Reading behavioural segment definition"],
      text:
        "**Silent erosion** = order value falling while service is fine and there are no complaints.\n\n" +
        "Dashboards miss it because nothing looks broken; it usually means share of wallet moving to a competitor. Treat with a manager call (R1) and a cross-sell workshop (R7), not a service fix.",
      sources: [{ label: "Customer segments", to: `${BASE_PATH}/segments` }],
      meta: "gold.fact_order_line, gold.customer_mix_monthly",
      followUps: ["Which plant drives service-hit accounts?", "Show high-risk accounts in CEE"],
    };
  }

  if (/segment|growing/.test(q)) {
    const rows = Object.keys(SEG).map((k) => {
      const list = customers.filter((x) => x.seg === k);
      return [k, String(list.length), String(list.filter((x) => x.p >= thr).length)];
    });
    return {
      steps: ["Aggregating accounts by behavioural segment"],
      text: "Here is the current segment breakdown at threshold **" + thr.toFixed(2) + "**:",
      table: { head: ["Segment", "Accounts", "Flagged"], rows },
      sources: [{ label: "Customer segments", to: `${BASE_PATH}/segments` }],
      meta: "gold.customer_segments",
      followUps: ["What is silent erosion?", "Which plant drives service-hit accounts?"],
    };
  }

  if (/plant|outage|service-hit/.test(q)) {
    const serviceHit = customers.filter((x) => x.seg === "Service-hit");
    const byPlant = {};
    serviceHit.forEach((x) => {
      byPlant[x.plant] = (byPlant[x.plant] || 0) + 1;
    });
    const topPlants = Object.entries(byPlant)
      .sort((a, b) => b[1] - a[1])
      .slice(0, 3);
    return {
      steps: ["Grouping Service-hit accounts by shipping plant", "Generating SQL summary"],
      text:
        `Service-hit accounts cluster by plant: **${
          topPlants.map(([p, n]) => `Plant ${p} (${n})`).join(", ") || "none"
        }**.\n\n` +
        "One plant explaining many accounts points to an operational fix, not account-by-account selling.",
      sql:
        "SELECT plant, count(DISTINCT customer_id)\n" +
        "FROM northvale_demo.gold.fact_delivery\n" +
        "WHERE late_flag AND delivery_date >= '2026-09-16'\n" +
        "GROUP BY plant\nORDER BY 2 DESC;",
      sources: [{ label: "Customer segments", to: `${BASE_PATH}/segments` }],
      meta: "gold.fact_delivery, gold.dim_plant",
      followUps: ["What is silent erosion?", "Which rule triggers most?"],
    };
  }

  if (/pending|review|senior|queue|proposal/.test(q)) {
    const pending = proposals.filter((x) => x.status === "pending");
    const escalations = pending.filter((x) => x.escalate).length;
    return {
      steps: ["Checking human review queue"],
      text: `**${pending.length}** proposals are waiting for review; **${escalations}** need a senior reviewer (top-5 revenue or low evidence).`,
      sources: [{ label: "Review queue", to: `${BASE_PATH}/review` }],
      meta: "gold.retention_proposals",
      followUps: ["Why was a claim removed?", "What did the last run do?"],
    };
  }

  if (/removed|dropped|grounding|claim/.test(q)) {
    return {
      steps: ["Reading grounding filter rules"],
      text:
        'The grounding check removes any claim that has no evidence ID or rule ID. Example: *"a competitor has opened a depot nearby"* is dropped unless a data row supports it. Removed claims are listed on each proposal.',
      sources: [{ label: "Review queue", to: `${BASE_PATH}/review` }],
      meta: "gold.evidence_items",
      followUps: ["Summarise pending proposals", "What did the AI do today?"],
    };
  }

  if (/last run|run|agent/.test(q)) {
    const latest = runs[0];
    return {
      steps: ["Reading orchestration run history"],
      text: `Last run **${latest.id}**: **${latest.props}** proposals for the top ${latest.n} accounts, **${latest.drop}** unsupported claims removed, runtime ${latest.ms}. All proposals wait for human approval.`,
      sources: [{ label: "AI operations", to: `${BASE_PATH}/agentops` }],
      meta: "gold.audit_log",
      followUps: ["Summarise pending proposals", "Which claims were removed?"],
    };
  }

  if (/fresh|data|table|source/.test(q)) {
    return {
      steps: ["Inspecting Databricks metadata timestamps"],
      text:
        "Latest gold refresh: **15 Dec 05:40**. One expectation warning on `gold.fact_delivery` (0.4% date anomalies).\n\n" +
        "The score feeds from `customer_features_90d`, which reads orders, deliveries, tickets, quotes, invoices and CRM.",
      sources: [{ label: "Data & pipeline", to: `${BASE_PATH}/data` }],
      meta: "gold.* metadata",
      followUps: ["What changed this week?", "Explain the threshold"],
    };
  }

  if (/changed|week|today|did the ai/.test(q)) {
    const pending = proposals.filter((p) => p.status === "pending").length;
    const approved = proposals.filter((p) => p.status.startsWith("approved")).length;
    const rejected = proposals.filter((p) => p.status === "rejected").length;
    const flagged = customers.filter((x) => x.p >= thr).length;
    return {
      steps: ["Summarizing audit log and queue delta"],
      text:
        `Since the last run: **${pending}** pending, **${approved}** approved, **${rejected}** rejected.\n\n` +
        `Flagged accounts: **${flagged}** at threshold **${thr.toFixed(2)}**.`,
      sources: [
        { label: "Governance & audit", to: `${BASE_PATH}/audit` },
        { label: "Review queue", to: `${BASE_PATH}/review` },
      ],
      meta: "gold.audit_log, gold.customer_risk_score",
      followUps: ["Who should I chase first?", "Explain the threshold"],
    };
  }

  if (/rule|r2|trigger/.test(q)) {
    const lateCount = customers.filter((x) => x.late > 0.15).length;
    return {
      steps: ["Counting active playbook triggers"],
      text:
        `**R2** (late rate above 15%) triggers for **${lateCount}** accounts — the most of any logistics rule; **R1** triggers where order value fell more than 30%.`,
      sources: [{ label: "Playbooks", to: `${BASE_PATH}/playbooks` }],
      meta: "playbook, gold.fact_delivery",
      followUps: ["Which plant drives service-hit accounts?", "Who should I chase first?"],
    };
  }

  return {
    steps: ["Checking available Retail AI tools"],
    text:
      "I can explain an account's score, rank accounts, summarise segments, check the review queue, explain the threshold or baseline, and draft a call brief.\n\n" +
      "I only answer from the synthetic gold tables and cite evidence IDs, so I will not guess beyond them.",
    meta: "scope: gold tables + playbook",
    followUps: ["Who should I chase first?", "Explain the threshold", "Summarise pending proposals"],
  };
}

export function buildPlan(answer) {
  const plan = [];
  let t = 0;
  answer.steps.forEach((label, i) => {
    const id = `step-${i + 1}`;
    plan.push({ at: t, event: { type: "step", id, label } });
    t += 360;
    plan.push({ at: t, event: { type: "step-done", id } });
    t += 80;
  });

  plan.push({ at: t, event: { type: "thought-done", seconds: Math.max(0.6, Number((t / 1000).toFixed(1))) } });
  t += 80;

  const tokens = tokenize(answer.text);
  const stepMs = Math.max(14, Math.min(34, Math.round(900 / Math.max(1, tokens.length))));
  tokens.forEach((tok) => {
    plan.push({ at: t, event: { type: "token", text: tok } });
    t += stepMs;
  });

  if (answer.draft) plan.push({ at: t + 40, event: { type: "draft", draft: answer.draft } });
  if (answer.table) plan.push({ at: t + 60, event: { type: "table", table: answer.table } });
  if (answer.sql) plan.push({ at: t + 80, event: { type: "sql", sql: answer.sql } });
  if (answer.sources?.length) plan.push({ at: t + 100, event: { type: "sources", items: answer.sources } });
  if (answer.meta) plan.push({ at: t + 110, event: { type: "meta", meta: answer.meta } });
  if (answer.followUps?.length) plan.push({ at: t + 130, event: { type: "followups", items: answer.followUps } });

  // HITL path: pause for approve before publishing the artifact.
  if (answer.interrupt) {
    plan.push({
      at: t + 140,
      event: { type: "interrupt", ...answer.interrupt, pendingArtifact: answer.pendingArtifact, resumeText: answer.resumeText },
    });
    return plan;
  }

  if (answer.artifact) {
    plan.push({
      at: t + 140,
      event: { type: "artifact", ...answer.artifact },
    });
  }
  plan.push({ at: t + 160, event: { type: "done" } });
  return plan;
}

/** Continue a mock turn after HITL approve/reject (no live agent_server). */
export function buildMockResumePlan(decisions, pendingArtifact, resumeText) {
  const decision = Array.isArray(decisions) ? decisions[0] : decisions;
  const type = decision?.type || "approve";
  const plan = [];
  let t = 0;
  plan.push({ at: t, event: { type: "step", id: "resume", label: "Resuming (mock)" } });
  t += 200;
  plan.push({ at: t, event: { type: "step-done", id: "resume" } });
  t += 80;
  plan.push({ at: t, event: { type: "thought-done", seconds: 0.4 } });
  t += 60;

  if (type === "reject") {
    const text = "Artifact publish was rejected. Nothing was added to the panel.";
    tokenize(text).forEach((tok) => {
      plan.push({ at: t, event: { type: "token", text: tok } });
      t += 16;
    });
    plan.push({ at: t + 40, event: { type: "done" } });
    return plan;
  }

  if (pendingArtifact) {
    const art =
      type === "edit" && decision?.edited_action?.args?.data
        ? {
            ...pendingArtifact,
            title: decision.edited_action.args.title || pendingArtifact.title,
            data: decision.edited_action.args.data,
          }
        : pendingArtifact;
    plan.push({ at: t, event: { type: "artifact", ...art } });
    t += 80;
  }

  const text = resumeText || "Artifact published (mock).";
  tokenize(text).forEach((tok) => {
    plan.push({ at: t, event: { type: "token", text: tok } });
    t += 16;
  });
  plan.push({ at: t + 40, event: { type: "done" } });
  return plan;
}

const DEFAULT_TIMERS = {
  setTimeout: (fn, ms) => globalThis.setTimeout(fn, ms),
  clearTimeout: (handle) => globalThis.clearTimeout(handle),
};

export function runMockStream(plan, emit, timers = DEFAULT_TIMERS) {
  const handles = plan.map((item) => timers.setTimeout(() => emit(item.event), item.at));
  return () => handles.forEach((h) => timers.clearTimeout(h));
}
