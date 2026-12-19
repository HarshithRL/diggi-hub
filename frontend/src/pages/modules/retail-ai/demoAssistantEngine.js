// Complete local Northvale Retain AI assistant engine for fast, reliable demos.
// Covers both the full-page /retail-ai/assistant/* and the floating dock with:
// - role-aware skills (rca-exec, rca-kam, rca-lead, rca-ds, dashboard-design)
// - root cause analysis (account, plant P-NL01, quality DELAMINATION, S6 France trap)
// - artifact creation (dashboard, doc, table, query SQL, slides, worksheet)
// - HITL InterruptCard approval gate before publishing dashboards (Approve / Edit / Reject)
// - seeded realistic conversation history matching live harshith_r metrics

import { AS_OF_DATE, DEMO_EVIDENCE_FOR, DEMO_HERO_MAP, DEMO_REVIEW_STATS } from "./demoModeData.js";
import { tokenize } from "./assistant/assistantModel.js";

const DEFAULT_TIMERS = {
  setTimeout: (fn, ms) => globalThis.setTimeout(fn, ms),
  clearTimeout: (handle) => globalThis.clearTimeout(handle),
};

export const DEMO_MODELS_PAYLOAD = {
  default: "claude-sonnet-5-5",
  models: [
    {
      id: "claude-sonnet-5-5",
      label: "Claude Sonnet 5.5",
      family: "claude",
      description: "Primary Northvale Retain AI reasoning model",
      is_default: true,
    },
    {
      id: "claude-sonnet-4-6",
      label: "Claude Sonnet 4.6",
      family: "claude",
      description: "Balanced analytical & brief drafting model",
      is_default: false,
    },
    {
      id: "claude-haiku-4-5",
      label: "Claude Haiku 4.5",
      family: "claude",
      description: "Fast lookup & summarization model",
      is_default: false,
    },
  ],
  aliases: [],
};

function makeRegionalDashboardData() {
  return {
    question: "Where is revenue at risk by region, and is France a market slowdown?",
    range: `harshith_r · as-of ${AS_OF_DATE}`,
    kpis: [
      { label: "Revenue at risk", value: "€89.72M", baseline: "€25.76M High band", problem: true },
      { label: "High-risk accounts", value: "257", baseline: "of 1,929 scored", problem: true },
      { label: "France High rate (S6)", value: "19.4%", baseline: "vs 21.8% Rest of Europe" },
      { label: "P-NL01 peak late", value: "69%", baseline: "Apr 2025 outage", problem: true },
      { label: "XGBoost PR-AUC", value: "0.641", baseline: "vs 0.595 rule baseline" },
      { label: "DQ status", value: "17/17 PASS", baseline: "4,815 quarantined" },
    ],
    main: {
      type: "bar",
      marks: [
        { label: "DACH", value: 26300000, display: "€26.3M · 59 High", problem: true },
        { label: "FRANCE (S6 check)", value: 14100000, display: "€14.1M · 25 High" },
        { label: "CEE", value: 13200000, display: "€13.2M · 51 High" },
        { label: "BENELUX", value: 12500000, display: "€12.5M · 39 High" },
        { label: "IBERIA", value: 12200000, display: "€12.2M · 40 High" },
        { label: "NORDICS", value: 11200000, display: "€11.2M · 43 High" },
        { label: "Unassigned", value: 285000, display: "€285k · 0 High" },
      ],
    },
    note: "Synthetic demo data · Governed UC metric view harshith_r.gold.northvale_churn_risk",
    text:
      "Revenue at risk by region (as-of 2026-11-30)\n" +
      "Total: €89.72M (€25.76M High band) · 257 High / 1,929 scored\n" +
      "DACH: €26.3M (59 High)\nFRANCE: €14.1M (25 High, S6 market trap check 19.4% vs 21.8%)\n" +
      "CEE: €13.2M (51 High)\nBENELUX: €12.5M (39 High)\nIBERIA: €12.2M (40 High)\nNORDICS: €11.2M (43 High)",
  };
}

function makeModelWorksheetData() {
  return {
    columns: ["Model", "PR-AUC", "ROC-AUC", "P@10%", "R@10%", "Brier", "High Thr"],
    rows: [
      ["XGBoost (calibrated) @prod", "0.641", "0.810", "84.0%", "43.9%", "0.101", "0.237"],
      ["Logistic regression", "0.633", "0.795", "78.9%", "41.3%", "0.190", "0.625"],
      ["Rule baseline (gap_vs_typical)", "0.595", "0.738", "79.5%", "41.6%", "0.113", "0.246"],
    ],
    totalRow: false,
    text:
      "Model\tPR-AUC\tROC-AUC\tP@10%\tR@10%\tBrier\tHigh Thr\n" +
      "XGBoost (calibrated) @prod\t0.641\t0.810\t84.0%\t43.9%\t0.101\t0.237\n" +
      "Logistic regression\t0.633\t0.795\t78.9%\t41.3%\t0.190\t0.625\n" +
      "Rule baseline (gap_vs_typical)\t0.595\t0.738\t79.5%\t41.6%\t0.113\t0.246",
  };
}

function makeExecSlidesData() {
  return {
    slides: [
      { title: "1. Silent B2B Churn Problem", bullets: ["2,400 customers across 7 ERP groups & 6 regions", "Orders fade quietly over ~90 days before attrition", "Goal: spot early, explain with evidence, route to human review"] },
      { title: "2. Governed Data & Pipeline", bullets: ["17 raw tables via Auto Loader (650 files · 4.12M rows)", "DQ status: 17/17 PASS · 2 duplicate tables deduped", "4,815 orphan/unmatched rows isolated in sliver.quarantine"] },
      { title: "3. Model & Baseline Comparison", bullets: ["XGBoost calibrated @prod: PR-AUC 0.641 vs Logistic 0.633 vs Rule 0.595", "ROC-AUC 0.810 · Brier 0.101 · P@10% 84.0% at threshold 0.237", "Illustrative on synthetic data — never production claim"] },
      { title: "4. Portfolio Exposure & Systemic Signal", bullets: ["€89.72M revenue at risk (€25.76M High band across 257 accounts)", "DACH leads exposure (€26.3M · 59 High)", "Plant P-NL01 peaked at 69% late deliveries (Apr 2025)"] },
      { title: "5. Market Trap & Drift Checks", bullets: ["France S6 check: 19.4% High rate vs 21.8% Rest of Europe", "Actual churn: 16.0% France vs 19.8% Rest of Europe", "Late-delivery drift monitored from March 2026"] },
      { title: "6. Human-Approved Action Loop", bullets: ["Closed 6-action menu (R1–R7) · 50 proposals pending review", "Every claim cites verified [E1..En] evidence IDs", "Zero autonomous sending — drafts only, human approves"] },
    ],
    text: "Northvale Retain AI — Executive Summary (6 slides, synthetic demo data, as-of 2026-11-30)",
  };
}

function makeAccountFromQuery(q, selectedId) {
  if (/1013889|lunton/.test(q)) return DEMO_HERO_MAP.get("1013889");
  if (/1014860|belmont/.test(q)) return DEMO_HERO_MAP.get("1014860");
  if (/1014269|vikdex/.test(q)) return DEMO_HERO_MAP.get("1014269");
  if (/1005410|zanlo/.test(q)) return DEMO_HERO_MAP.get("1005410");
  if (/1006376|alpdex/.test(q)) return DEMO_HERO_MAP.get("1006376");
  if (selectedId && DEMO_HERO_MAP.get(selectedId)) return DEMO_HERO_MAP.get(selectedId);
  return DEMO_HERO_MAP.get("1006376");
}

function uid(prefix = "art") {
  return `${prefix}_${Math.random().toString(36).slice(2, 10)}`;
}

// ---------------------------------------------------------------------------
// Pre-seeded realistic conversations for the Assistant sidebar
// ---------------------------------------------------------------------------
const SEED_CONVS = [
  {
    id: "cv_01a8f2e491b3401190c8b21a5e440101",
    title: "Regional exposure & S6 check",
    updated_at: new Date(Date.now() - 42 * 60 * 1000).toISOString(),
    messages: [
      { role: "user", text: "Show revenue at risk by region for key accounts and flag whether France is a market slowdown or true churn." },
      {
        role: "assistant",
        id: "seed_msg_1",
        model: "Claude Sonnet 5.5",
        thoughtSeconds: 1.4,
        steps: [
          { id: "s1", label: "Loading skill: rca-exec", done: true },
          { id: "s2", label: "Loading skill: dashboard-design", done: true },
          { id: "s3", label: "Running query: churn_risk_by_region", done: true },
          { id: "s4", label: "Running query: france_trap_check", done: true },
        ],
        text:
          "Total portfolio exposure is **€89.72M** (**€25.76M** in the High band across **257** of **1,929** scored accounts, as of `2026-11-30`).\n\n" +
          "**DACH** leads exposure at **€26.3M** (59 High-risk accounts), followed by **FRANCE** (**€14.1M**, 25 High), **CEE** (**€13.2M**, 51 High), **BENELUX** (**€12.5M**, 39 High), **IBERIA** (**€12.2M**, 40 High), and **NORDICS** (**€11.2M**, 43 High).\n\n" +
          "**S6 France market trap check:** France is flagged High **19.4%** of the time (actual churn **16.0%**) versus **21.8%** (actual churn **19.8%**) across the Rest of Europe. Treat France as a **macro demand slowdown** (`monitor_only`), not a retention discount campaign.",
        sql:
          "SELECT region, MEASURE(customers_scored) AS scored,\n" +
          "       MEASURE(high_risk_customers) AS high_risk,\n" +
          "       ROUND(MEASURE(revenue_at_risk_eur), 0) AS rar_eur\n" +
          "FROM harshith_r.gold.northvale_churn_risk\n" +
          "WHERE split = 'score'\nGROUP BY ALL ORDER BY rar_eur DESC;",
        sources: [
          { label: "Command center", to: "/retail-ai/command" },
          { label: "Model lab · S6 check", to: "/retail-ai/model" },
        ],
        meta: "harshith_r.gold.northvale_churn_risk, ml_prediction",
        artifacts: [
          {
            id: "art_seed_reg_dash",
            kind: "dashboard",
            kindLabel: "Dashboard",
            title: "Regional Revenue at Risk",
            data: makeRegionalDashboardData(),
          },
        ],
      },
    ],
  },
  {
    id: "cv_02b9a1d782c4402291d9c32b6f550202",
    title: "P-NL01 outage root cause",
    updated_at: new Date(Date.now() - 4 * 3600 * 1000).toISOString(),
    messages: [
      { role: "user", text: "Which plant drives service-hit accounts this cycle, and should we escalate ops?" },
      {
        role: "assistant",
        id: "seed_msg_2",
        model: "Claude Sonnet 5.5",
        thoughtSeconds: 1.2,
        steps: [
          { id: "s1", label: "Loading skill: rca-exec", done: true },
          { id: "s2", label: "Running root_cause (focus: plant)", done: true },
          { id: "s3", label: "Running query: ops_delivery_monthly", done: true },
        ],
        text:
          "**Plant P-NL01 (Rotterdam Logistics Hub)** is the clear systemic outlier: late deliveries peaked at **69%** in **April 2025** during the S1 outage window (`2025-03-03` to `2025-05-16`), compared to **12%–14%** across all other 8 plants.\n\n" +
          "**Recommended action:** escalate operations and lane allocation at **P-NL01** (`offer_delivery_recovery_plan`), rather than offering individual commercial discounts. Also note **201 `DELAMINATION`** quality cases linked to the **S3** batch at **P-ES01**.",
        table: {
          head: ["Plant", "Peak late rate", "Peak month", "Signal"],
          rows: [
            ["P-NL01", "69%", "2025-04", "S1 outage (>25%)"],
            ["P-DE01", "14%", "2026-11", "Mar 2026 drift"],
            ["P-SE01", "14%", "2026-11", "Mar 2026 drift"],
            ["P-PL02", "14%", "2026-10", "Mar 2026 drift"],
            ["P-ES01", "12%", "2026-10", "Normal"],
          ],
        },
        sql:
          "SELECT shipping_plant, delivery_month,\n" +
          "       MEASURE(late_delivery_rate) AS late_rate\n" +
          "FROM harshith_r.gold.northvale_ops_delivery\n" +
          "WHERE delivery_month >= '2025-01-01'\n" +
          "GROUP BY ALL ORDER BY late_rate DESC LIMIT 10;",
        sources: [{ label: "Model lab · Ops signals", to: "/retail-ai/model" }],
        meta: "harshith_r.gold.northvale_ops_delivery, northvale_ops_quality",
      },
    ],
  },
  {
    id: "cv_03c7e5f614d5403392eaf43c7a660303",
    title: "Alpdex 1006376 call brief",
    updated_at: new Date(Date.now() - 23 * 3600 * 1000).toISOString(),
    messages: [
      { role: "user", text: "Why is Alpdex Construction BV (1006376) at risk and draft a call brief?" },
      {
        role: "assistant",
        id: "seed_msg_3",
        model: "Claude Sonnet 5.5",
        thoughtSeconds: 1.5,
        steps: [
          { id: "s1", label: "Loading skill: rca-kam", done: true },
          { id: "s2", label: "Running root_cause (customer_id: 1006376)", done: true },
          { id: "s3", label: "Verifying citations against case_evidence", done: true },
        ],
        text:
          "**Alpdex Construction BV (`1006376`)** is scored **28% High risk** with **€178k** at risk of **€632k/yr** (`BENELUX` · `CORE` · `Account Manager 032`).\n\n" +
          "Top SHAP drivers: `customer_type_LARGE_CONTR` (**+0.21** [E1]), overdue invoices **€14.8k** (**+0.15** [E2]), lower order count **5** vs 7.4 avg (**+0.14** [E3]), order value trend **-18%** (**+0.11** [E5]), offset by **4 active quotes** worth **€37.8k** (**-0.12** [E4]).\n\n" +
          "Historical late lanes hit **P-DE01 (1/2)** [E6], **P-NL01 (1/3)** [E7], and **P-FR01 (1/1)** [E8]. Proposed action from the closed menu: **Delivery Recovery Plan (`R2`)**. Unsupported competitor rumors were stripped.",
        draft:
          "Open with: Confirm upcoming Q1 facade ETAs and acknowledge historical lane slips at P-DE01 / P-NL01 [E6, E7, E10].\n" +
          "Propose: Delivery Recovery Plan (R2) with lane SLA guarantees & review open quote #Q-88412 (€37.8k) [E13].\n" +
          "Coordinate: Gently align on €14.8k overdue invoices with Finance (rebate remains active) [E2, E11].\n" +
          "Guardrail: DRAFT ONLY — never send automatically and never mention the churn probability score.",
        sources: [
          { label: "Customer 360 · Alpdex", to: "/retail-ai/c360/1006376" },
          { label: "Review queue", to: "/retail-ai/review" },
        ],
        meta: "harshith_r.gold.mart_case_profile, mart_case_drivers, ai_module.case_evidence",
      },
    ],
  },
];

const CONV_STORE = new Map(SEED_CONVS.map((c) => [c.id, { ...c, messages: [...c.messages] }]));

export function demoListModels() {
  return Promise.resolve(DEMO_MODELS_PAYLOAD);
}

export function demoListConversations() {
  const list = [...CONV_STORE.values()]
    .sort((a, b) => Date.parse(b.updated_at) - Date.parse(a.updated_at))
    .map(({ id, title, updated_at }) => ({ id, title, updated_at }));
  return Promise.resolve({ conversations: list });
}

export function demoLoadConversation(id) {
  const found = CONV_STORE.get(id);
  if (!found) return Promise.reject(new Error("Conversation not found."));
  return Promise.resolve({
    id: found.id,
    title: found.title,
    updated_at: found.updated_at,
    messages: found.messages,
  });
}

// ---------------------------------------------------------------------------
// Core role-aware, skill-aware answer builder
// ---------------------------------------------------------------------------
export function buildDemoReply(query, { role = "exec", selectedId = "", pageId = "assistant" } = {}) {
  const q = String(query || "").toLowerCase();
  const rev = DEMO_REVIEW_STATS();
  const acc = makeAccountFromQuery(q, selectedId);

  // 1) Dashboard creation / regional exposure (HITL gated!)
  if (
    (/dashboard|chart|visual|regional|by region|key account/.test(q) && !/call brief|draft/.test(q)) ||
    (/show revenue/.test(q))
  ) {
    if (role === "kam") {
      return {
        steps: [
          "Loading skill: rca-kam",
          "Checking role artifact policy (verify_artifact)",
          `Fetching AM-scoped profile for ${acc.customer_name}`,
        ],
        text:
          `As **Key Account Manager (\`kam\`)**, your workspace is scoped strictly to your assigned book — portfolio-wide **dashboard** artifacts are restricted to **Chief Commercial Officer (\`exec\`)** and **Model Owner (\`ds\`)**.\n\n` +
          `I can emit a **draft call brief (\`doc\`)** for **${acc.customer_name} (\`${acc.customer_id}\`)** right away, or switch **Viewing as** to **Chief Commercial Officer** to build and approve the regional exposure dashboard.`,
        sources: [
          { label: `Customer 360 · ${acc.customer_name}`, to: `/retail-ai/c360/${acc.customer_id}` },
          { label: "Worklist", to: "/retail-ai/worklist" },
        ],
        meta: "guardrail: ROLE_ARTIFACT_KINDS[kam] = {doc}",
        followUps: [
          `Draft a call brief for ${acc.customer_name}`,
          `Why is ${acc.customer_name} at risk?`,
        ],
      };
    }

    const dashArt = {
      id: uid("art_dash"),
      kind: "dashboard",
      kindLabel: "Dashboard",
      title: "Regional Revenue at Risk",
      data: makeRegionalDashboardData(),
    };

    return {
      steps: [
        `Loading skill: ${role === "ds" ? "rca-ds" : "rca-exec"}`,
        "Loading skill: dashboard-design",
        "Running query: churn_risk_by_region",
        "Running query: france_trap_check",
        "Pausing at HITL approval gate (emit_artifact)",
      ],
      text:
        "I prepared the **Regional Revenue at Risk** dashboard using governed Unity Catalog metric view `northvale_churn_risk` (**€89.72M** total, **DACH €26.3M** top region, **France S6** trap checked at **19.4%** vs **21.8%**).\n\n" +
        "**Human approval required:** please review the preview below and click **Approve**, **Edit & run**, or **Reject** before publishing it to the shareable Artifacts panel.",
      sql:
        "SELECT region, MEASURE(high_risk_customers) AS high_risk,\n" +
        "       ROUND(MEASURE(revenue_at_risk_eur), 0) AS rar_eur\n" +
        "FROM harshith_r.gold.northvale_churn_risk\n" +
        "WHERE split = 'score'\nGROUP BY ALL ORDER BY rar_eur DESC;",
      sources: [
        { label: "Command center", to: "/retail-ai/command" },
        { label: "Model lab · S6 trap", to: "/retail-ai/model" },
      ],
      meta: "harshith_r.gold.northvale_churn_risk, ml_prediction",
      followUps: ["Which plant drives service-hit accounts?", "Create executive slides", "Summarise pending proposals"],
      interrupt: {
        id: uid("int"),
        action_requests: [
          {
            name: "emit_artifact",
            description: "Publish dashboard artifact 'Regional Revenue at Risk' to the shareable panel (human review required).",
            args: { kind: "dashboard", title: dashArt.title, data: dashArt.data },
          },
        ],
        review_configs: [{ action_name: "emit_artifact", allowed_decisions: ["approve", "edit", "reject"] }],
      },
      pendingArtifact: dashArt,
      resumeText:
        "Approved and published **Regional Revenue at Risk** to the **Artifacts** panel. Use **Copy share link** or **Open dashboard link** to share this exact view — nothing leaves without review.",
    };
  }

  // 2) Executive Slides creation
  if (/slide|deck|presentation|summary pack/.test(q)) {
    const slidesArt = {
      id: uid("art_slides"),
      kind: "slides",
      kindLabel: "Slides",
      title: "Northvale Retain AI Brief",
      data: makeExecSlidesData(),
    };
    return {
      steps: [
        "Loading skill: rca-exec",
        "Compiling verified KPIs & guardrails",
        "Pausing at HITL approval gate (emit_artifact)",
      ],
      text: "I assembled a 6-slide executive briefing covering problem, pipeline (`17/17 PASS`), model (`0.641` vs `0.595`), regional exposure (**€89.72M**), S6 France check, and HITL governance. Approve below to publish it.",
      sources: [{ label: "Command center", to: "/retail-ai/command" }],
      meta: "harshith_r.gold.mart_portfolio_kpi, mart_model_quality",
      followUps: ["Show revenue at risk by region", "Which plant drives service-hit accounts?"],
      interrupt: {
        id: uid("int"),
        action_requests: [
          {
            name: "emit_artifact",
            description: "Publish 6-slide executive briefing artifact.",
            args: { kind: "slides", title: slidesArt.title, data: slidesArt.data },
          },
        ],
        review_configs: [{ action_name: "emit_artifact", allowed_decisions: ["approve", "reject"] }],
      },
      pendingArtifact: slidesArt,
      resumeText: "Published **Northvale Retain AI Brief** (6 slides) to the Artifacts panel.",
    };
  }

  // 3) Grounding check (Retention Lead)
  if (/ground|verify|ready to approve|proposal.*check|alpdex.*ground/.test(q) || (role === "lead" && /check|1006376|alpdex/.test(q))) {
    const docArt = {
      id: uid("art_ground"),
      kind: "doc",
      kindLabel: "Document",
      title: `Grounding check · ${acc.customer_id}`,
      data: {
        heading: `Grounding Audit — ${acc.customer_name} (${acc.customer_id})`,
        meta: `Role: Retention Lead · Skill: rca-lead · As-of ${AS_OF_DATE}`,
        warning: "Recommendation only — AI cannot write to ai_module.case_review. Use Review queue to record your decision.",
        blocks: [
          { p: `Proposed action **Delivery Recovery Plan (R2)** is valid inside the closed 6-action menu (\`offer_delivery_recovery_plan\`).` },
          {
            ul: [
              "Citations verified: **12 / 12** IDs (`E2–E13`) match rows in `harshith_r.ai_module.case_evidence`.",
              "Unsupported claim check: **0** ungrounded competitor assertions remain.",
              "Escalation rule: **None triggered** (CORE tier, €178k at risk, strong evidence density).",
              "Verdict: **Ready to Approve** — or Edit & approve to add Finance follow-up on €14.8k overdue invoices [E2].",
            ],
          },
        ],
        text: `Grounding check PASS for ${acc.customer_name} (${acc.customer_id}). Action R2 verified, 12/12 citations matched.`,
      },
    };
    return {
      steps: [
        "Loading skill: rca-lead",
        `Running root_cause (customer_id: ${acc.customer_id})`,
        "Validating citations against ai_module.case_evidence",
        "Checking closed 6-action menu (playbooks.yml)",
      ],
      text:
        `**Grounding check PASS** for **${acc.customer_name} (\`${acc.customer_id}\`)**.\n\n` +
        "• All **12 cited evidence IDs (`E2–E13`)** resolve to real rows in `harshith_r.ai_module.case_evidence`.\n" +
        "• Action `offer_delivery_recovery_plan` (**R2**) is inside the closed 6-action menu.\n" +
        "• **No auto-approval:** I emitted a grounding report `doc`. Record your final Approve / Edit / Reject decision in **Review queue**.",
      sources: [
        { label: "Review queue", to: "/retail-ai/review" },
        { label: `Customer 360 · ${acc.customer_name}`, to: `/retail-ai/c360/${acc.customer_id}` },
      ],
      meta: "harshith_r.ai_module.case_evidence, case_recommendation, playbooks.yml",
      artifact: docArt,
      followUps: ["Summarise pending proposals", "Which claims were removed?"],
    };
  }

  // 4) Draft call brief / email
  if (/draft|call brief|email|outreach/.test(q)) {
    const ev = DEMO_EVIDENCE_FOR(acc);
    const briefLines = [
      `Account: ${acc.customer_name} (${acc.customer_id}) · ${acc.region} · ${acc.am_name}`,
      `Open with: ${ev[0]?.evidence_text || "Recent delivery and ordering cadence shift"} [${ev[0]?.evidence_id || "E1"}]`,
      `Evidence point: ${ev[Math.min(5, ev.length - 1)]?.evidence_text || "Confirm SLA expectations"} [${ev[Math.min(5, ev.length - 1)]?.evidence_id || "E2"}]`,
      `Proposed playbook: ${acc.suggested_action === "offer_delivery_recovery_plan" ? "Delivery Recovery Plan (R2)" : "Schedule AM Call (R1)"}`,
      "Ask: confirm Q1 project timing, key pain points, and follow-up date.",
      "Do NOT mention the churn probability score to the customer.",
    ];
    return {
      steps: [
        `Loading skill: ${role === "kam" ? "rca-kam" : "rca-exec"}`,
        `Running root_cause (customer_id: ${acc.customer_id})`,
        "Verifying [E1..En] citations",
        "Drafting call brief (draft only — no send tool)",
      ],
      text:
        `I drafted a **draft-only** call brief for **${acc.customer_name} (\`${acc.customer_id}\`)** citing verified evidence IDs. Nothing is sent automatically — review before use.`,
      draft: briefLines.join("\n"),
      sources: [
        { label: `Customer 360 · ${acc.customer_name}`, to: `/retail-ai/c360/${acc.customer_id}` },
        { label: "Review queue", to: "/retail-ai/review" },
      ],
      meta: "harshith_r.ai_module.case_evidence, playbooks.yml",
      followUps: [`Why is ${acc.customer_name} at risk?`, "Summarise pending proposals"],
    };
  }

  // 5) Account-level Root Cause Analysis ("Why is X at risk?")
  if (/why|explain.*(account|score|risk)|alpdex|lunton|belmont|vikdex|zanlo|1006376|1013889|1014860|1014269|driver/.test(q) && !/threshold|drift|france|s6/.test(q)) {
    const ev = DEMO_EVIDENCE_FOR(acc);
    const evBullets = ev.slice(0, 4).map((e) => `**${e.evidence_id}** (${e.theme}): ${e.evidence_text}`).join("\n");
    return {
      steps: [
        `Loading skill: ${role === "kam" ? "rca-kam" : role === "lead" ? "rca-lead" : "rca-exec"}`,
        `Running root_cause (customer_id: ${acc.customer_id})`,
        `Verifying ${ev.length} evidence rows in case_evidence`,
        "Applying deterministic grounding filter",
      ],
      text:
        `**${acc.customer_name} (\`${acc.customer_id}\`)** is rated **${Math.round(acc.churn_probability * 100)}% (${acc.risk_band})** with **€${Math.round(acc.revenue_at_risk_eur / 1000)}k** at risk out of **€${Math.round(acc.annual_revenue_eur / 1000)}k/yr**.\n\n` +
        `${evBullets}\n\n` +
        `**Recommended closed-menu action:** \`${acc.suggested_action}\` (pending human approval). Unsubstantiated competitor claims were removed by the grounding check.`,
      sql:
        `SELECT rank, feature, theme, ROUND(shap_value, 4) AS shap_value\n` +
        `FROM harshith_r.gold.mart_case_drivers\n` +
        `WHERE customer_id = '${acc.customer_id}'\nORDER BY rank ASC LIMIT 5;`,
      sources: [
        { label: `Customer 360 · ${acc.customer_name}`, to: `/retail-ai/c360/${acc.customer_id}` },
        { label: "Review queue", to: "/retail-ai/review" },
      ],
      meta: "harshith_r.gold.mart_case_profile, mart_case_drivers, ai_module.case_evidence",
      followUps: [`Draft a call brief for ${acc.customer_name}`, `Check grounding for ${acc.customer_name}`, "Which plant drives service-hit accounts?"],
    };
  }

  // 6) Plant / P-NL01 / Quality / DELAMINATION Root Cause
  if (/plant|p-nl01|nl01|outage|service-hit|delamination|quality|batch|p-es01|s1|s3/.test(q)) {
    return {
      steps: [
        `Loading skill: ${role === "ds" ? "rca-ds" : "rca-exec"}`,
        "Running query: ops_delivery_monthly",
        "Running query: ops_quality_monthly",
      ],
      text:
        "**Systemic operations root cause:**\n\n" +
        "• **S1 Delivery outage — `P-NL01` (Rotterdam Logistics Hub):** late-delivery rate spiked to **69%** in **April 2025** (`2025-03-03` → `2025-05-16`), vs **12%–14%** at all other 8 plants.\n" +
        "• **S3 Quality batch — `P-ES01` (Zaragoza Facade):** **201 `DELAMINATION`** cases (alongside `DIMENSION` 463, `WRONG_ITEM` 421, `DAMAGED_IN_TRANSIT` 415, `COLOUR` 406, `SURFACE` 378).\n\n" +
        "When one plant explains many accounts, **escalate operations** (`offer_delivery_recovery_plan` / `investigate_quality_batch`) rather than discounting account-by-account.",
      table: {
        head: ["Plant / Defect", "Metric", "Window", "Story"],
        rows: [
          ["P-NL01", "69% peak late", "2025-04", "S1 outage"],
          ["P-DE01 / P-SE01 / P-PL02", "14% peak late", "2026-10 / 26-11", "Mar 2026 drift"],
          ["DELAMINATION (P-ES01)", "201 cases", "2025-06 → 2025-07", "S3 batch"],
          ["DIMENSION", "463 cases", "All history", "Background"],
        ],
      },
      sql:
        "SELECT shipping_plant, delivery_month, MEASURE(late_delivery_rate) AS late_rate\n" +
        "FROM harshith_r.gold.northvale_ops_delivery\n" +
        "WHERE delivery_month >= '2025-01-01'\nGROUP BY ALL ORDER BY late_rate DESC LIMIT 10;",
      sources: [
        { label: "Model lab · Ops signals", to: "/retail-ai/model" },
        { label: "Customer segments", to: "/retail-ai/segments" },
      ],
      meta: "harshith_r.gold.northvale_ops_delivery, northvale_ops_quality",
      followUps: ["Why is Lunton Prefab Systems Lda (1013889) at risk?", "Show revenue at risk by region"],
    };
  }

  // 7) Model comparison / Worksheet / Threshold / Baseline / Drift
  if (/model|worksheet|xgb|logistic|baseline|pr-auc|roc|brier|threshold|calibrat|drift|beat/.test(q)) {
    const wsArt = {
      id: uid("art_ws"),
      kind: "worksheet",
      kindLabel: "Worksheet",
      title: "Model Quality Comparison",
      data: makeModelWorksheetData(),
    };
    return {
      steps: [
        "Loading skill: rca-ds",
        "Running query: model_quality",
        "Running query: calibration_bins",
        "Running query: prediction_splits",
      ],
      text:
        "On the held-out time-based test split (`2025-07-31 → 2026-08-31`, **29,159** rows, **19.1%** actual churn):\n\n" +
        "• **XGBoost (calibrated) `@prod`**: PR-AUC **0.641** · ROC-AUC **0.810** · P@10% **84.0%** · R@10% **43.9%** · Brier **0.101** at capacity threshold **0.237**\n" +
        "• **Logistic regression**: PR-AUC **0.633** · ROC-AUC **0.795** · Brier **0.190**\n" +
        "• **Rule baseline (`gap_vs_typical`)**: PR-AUC **0.595** · ROC-AUC **0.738** · Brier **0.113**\n\n" +
        "**Calibration & drift:** `20–30%` predicted averages **24.1%** vs **23.5%** actual; `50–100%` averages **88.8%** vs **91.5%** actual. Post-cutoff **late-delivery drift** began **March 2026** (peaks 12–14% in late 2026). All metrics are **illustrative on synthetic data**.",
      sql:
        "SELECT model, metric, ROUND(value, 4) AS value\n" +
        "FROM harshith_r.gold.mart_model_quality\n" +
        "WHERE metric IN ('pr_auc','roc_auc','precision_at_top10pct','recall_at_top10pct','brier')\n" +
        "ORDER BY model, metric;",
      sources: [{ label: "Model lab", to: "/retail-ai/model" }],
      meta: "harshith_r.gold.mart_model_quality, ml_prediction",
      artifact: wsArt,
      followUps: ["Is France (S6) a trap?", "Check data quality & quarantine"],
    };
  }

  // 8) France S6 market trap check
  if (/france|s6|trap|market|slowdown|housing/.test(q)) {
    return {
      steps: [
        `Loading skill: ${role === "ds" ? "rca-ds" : "rca-exec"}`,
        "Running query: france_trap_check",
      ],
      text:
        "**S6 French housing slowdown check** (`test` split):\n\n" +
        "• **FRANCE (S6 check):** **5,172** rows · High-risk flag rate **19.4%** · Actual churn **16.0%**\n" +
        "• **Rest of Europe:** **23,987** rows · High-risk flag rate **21.8%** · Actual churn **19.8%**\n\n" +
        "Because the published country construction index is included as a point-in-time feature, France is flagged *slightly below* Rest of Europe instead of triggering false retention campaigns. Playbook recommendation: **`monitor_only` (`R7`)**.",
      table: {
        head: ["Cohort", "Rows scored", "High rate", "Actual churn"],
        rows: [
          ["FRANCE (S6 market check)", "5,172", "19.4%", "16.0%"],
          ["Rest of Europe", "23,987", "21.8%", "19.8%"],
        ],
      },
      sources: [{ label: "Model lab · S6 check", to: "/retail-ai/model" }],
      meta: "harshith_r.gold.ml_prediction",
      followUps: ["Show revenue at risk by region", "Compare XGBoost vs baseline"],
    };
  }

  // 9) DQ, Lineage & Quarantine
  if (/dq|data quality|quarantine|fresh|source|duplicate|lineage|17/.test(q)) {
    return {
      steps: [
        `Loading skill: ${role === "ds" ? "rca-ds" : "rca-exec"}`,
        "Running query: dq_source_summary",
        "Running query: dq_quarantine_summary",
      ],
      text:
        "**Live Databricks DQ health (`harshith_r`):**\n\n" +
        "• **Sources:** **`17 / 17 PASS`** (`0` under · `0` over · **650** files · **4.12M** rows)\n" +
        "• **Duplicates caught pre-dedupe:** **2** tables (`erp_sales_orders` 4,056 dupes, `logistics_deliveries` 8,943 dupes — deduped in `sliver`)\n" +
        "• **Quarantine (`sliver.quarantine`):** **4,815** rows (`4,809` orphan deliveries + `6` unmatched CRM accounts)\n" +
        "• **Column nulls:** `0` unexpected high-null columns (`csat_score` 60% null is expected sparse).",
      table: {
        head: ["Table", "Issue", "Rows", "Status"],
        rows: [
          ["logistics_deliveries", "orphan_order_no", "4,809", "Quarantined"],
          ["crm_accounts", "unmatched_erp_customer_key", "6", "Quarantined"],
          ["erp_sales_orders", "re-sent duplicate keys", "4,056", "Deduped in sliver"],
          ["All 17 bronze sources", "Row count check", "4.12M", "17 / 17 PASS"],
        ],
      },
      sources: [{ label: "Data & lineage", to: "/retail-ai/data" }],
      meta: "harshith_r.bronze.dq_*, sliver.quarantine",
      followUps: ["Compare XGBoost vs baseline", "Summarise pending proposals"],
    };
  }

  // 10) Review queue, pending proposals, guardrails, dropped claims
  if (/pending|review|queue|proposal|guardrail|removed|dropped|approved|audit/.test(q)) {
    return {
      steps: [
        `Loading skill: ${role === "lead" ? "rca-lead" : "rca-exec"}`,
        "Running query: case_recommendations_all",
        "Running query: case_reviews_all",
      ],
      text:
        `**Review queue status (` + "`ai_module.case_recommendation`" + `):**\n\n` +
        `• **${rev.pending}** pending · **${rev.approved}** approved (${rev.edited} edited) · **${rev.rejected}** rejected\n` +
        `• **Expected margin protected:** **€${Math.round(rev.approved_expected_margin_eur / 1000)}k** (illustrative)\n` +
        "• **Active guardrails:** numbered `[E1..En]` citation verification, closed 6-action menu (`R1–R7`), S6 macro trap control, zero external send tools, and point-in-time leakage rule (`event_date <= as_of_date`).",
      sources: [
        { label: "Review queue", to: "/retail-ai/review" },
        { label: "Governance & audit", to: "/retail-ai/audit" },
      ],
      meta: "harshith_r.ai_module.case_recommendation, case_review",
      followUps: ["Check grounding for Alpdex 1006376", "Who should I chase first?"],
    };
  }

  // 11) Top accounts / Chase first / Worklist
  if (/first|chase|top|priority|call list|worklist|who should|changed|week|rule|r2/.test(q)) {
    return {
      steps: [
        `Loading skill: ${role === "kam" ? "rca-kam" : "rca-exec"}`,
        "Running query: worklist_top",
      ],
      text: "Top priority accounts ranked by **expected margin & € at risk** (`harshith_r.gold.mart_worklist`):",
      table: {
        head: ["Account", "ID", "Region", "Risk", "At risk", "Top theme"],
        rows: [
          ["Belmont Trading BV", "1014860", "BENELUX", "92% High", "€594k", "Ordering"],
          ["Vikdex Bouwmaterialen Trade Kft.", "1014269", "CEE", "96% High", "€321k", "Ordering"],
          ["Zanlo Construction B.V.", "1005410", "BENELUX", "20% Medium", "€319k", "Profile"],
          ["Alpdex Construction BV", "1006376", "BENELUX", "28% High", "€178k", "Profile / R2"],
          ["Lunton Prefab Systems Lda", "1013889", "IBERIA", "17% Medium", "€98.8k", "Delivery (P-NL01)"],
        ],
      },
      sql:
        "SELECT customer_id, customer_name, region, churn_probability, revenue_at_risk_eur\n" +
        "FROM harshith_r.gold.mart_worklist\n" +
        "WHERE risk_band IN ('High', 'Medium')\nORDER BY revenue_at_risk_eur DESC LIMIT 5;",
      sources: [{ label: "Worklist", to: "/retail-ai/worklist" }],
      meta: "harshith_r.gold.mart_worklist",
      followUps: ["Why is Alpdex Construction BV (1006376) at risk?", "Show revenue at risk by region"],
    };
  }

  // Fallback contextual reply
  return {
    steps: [`Loading skill: rca-${role}`, "Checking allowlisted semantic queries"],
    text:
      `I'm connected to **Northvale Retain AI** (\`harshith_r\`, as-of \`${AS_OF_DATE}\`, role: **${role.toUpperCase()}**, page: \`${pageId}\`).\n\n` +
      "Try asking me to:\n" +
      "• **Create a dashboard:** *\"Show revenue at risk by region for key accounts\"* (with human approval)\n" +
      "• **Root cause analysis:** *\"Why is Alpdex Construction BV (1006376) at risk?\"* or *\"Which plant drives service-hit accounts?\"*\n" +
      "• **Draft call brief (`doc`):** *\"Draft a call brief for Alpdex 1006376\"*\n" +
      "• **Model / DQ worksheet:** *\"Compare XGBoost against logistic and the gap rule\"*",
    meta: "5 skills: rca-exec · rca-kam · rca-lead · rca-ds · dashboard-design",
    followUps: [
      "Show revenue at risk by region",
      "Why is Alpdex Construction BV (1006376) at risk?",
      "Compare XGBoost vs baseline in a worksheet",
    ],
  };
}

// ---------------------------------------------------------------------------
// Fast streaming runner with HITL pause & resume
// ---------------------------------------------------------------------------
export function buildDemoStreamPlan(reply) {
  const plan = [];
  let t = 0;
  (reply.steps || []).forEach((label, i) => {
    const id = `step-${i + 1}`;
    plan.push({ at: t, event: { type: "step", id, label } });
    t += 220;
    plan.push({ at: t, event: { type: "step-done", id } });
    t += 60;
  });

  plan.push({ at: t, event: { type: "thought-done", seconds: Math.max(0.6, Number((t / 1000).toFixed(1))) } });
  t += 60;

  const tokens = tokenize(reply.text || "");
  const stepMs = Math.max(10, Math.min(22, Math.round(700 / Math.max(1, tokens.length))));
  tokens.forEach((tok) => {
    plan.push({ at: t, event: { type: "token", text: tok } });
    t += stepMs;
  });

  if (reply.draft) plan.push({ at: t + 30, event: { type: "draft", draft: reply.draft } });
  if (reply.table) plan.push({ at: t + 45, event: { type: "table", table: reply.table } });
  if (reply.sql) plan.push({ at: t + 60, event: { type: "sql", sql: reply.sql } });
  if (reply.sources?.length) plan.push({ at: t + 75, event: { type: "sources", items: reply.sources } });
  if (reply.meta) plan.push({ at: t + 85, event: { type: "meta", meta: reply.meta } });
  if (reply.followUps?.length) plan.push({ at: t + 95, event: { type: "followups", items: reply.followUps } });

  if (reply.interrupt) {
    plan.push({
      at: t + 110,
      event: {
        type: "interrupt",
        ...reply.interrupt,
        pendingArtifact: reply.pendingArtifact,
        resumeText: reply.resumeText,
      },
    });
    return plan;
  }

  if (reply.artifact) {
    plan.push({ at: t + 110, event: { type: "artifact", ...reply.artifact } });
  }
  plan.push({ at: t + 130, event: { type: "done" } });
  return plan;
}

export function buildDemoResumePlan(decisions, pendingArtifact, resumeText) {
  const decision = Array.isArray(decisions) ? decisions[0] : decisions;
  const type = decision?.type || "approve";
  const plan = [];
  let t = 0;
  plan.push({ at: t, event: { type: "step", id: "resume", label: "Applying human decision" } });
  t += 180;
  plan.push({ at: t, event: { type: "step-done", id: "resume" } });
  t += 60;
  plan.push({ at: t, event: { type: "thought-done", seconds: 0.3 } });
  t += 40;

  if (type === "reject") {
    const msg = "Artifact creation was **rejected**. Nothing was published or shared.";
    tokenize(msg).forEach((tok) => {
      plan.push({ at: t, event: { type: "token", text: tok } });
      t += 14;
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
    t += 60;
  }

  const msg = resumeText || "Approved and published to the Artifacts panel.";
  tokenize(msg).forEach((tok) => {
    plan.push({ at: t, event: { type: "token", text: tok } });
    t += 14;
  });
  plan.push({ at: t + 40, event: { type: "done" } });
  return plan;
}

export function runDemoStream(plan, emit, timers = DEFAULT_TIMERS) {
  const handles = plan.map((item) => timers.setTimeout(() => emit(item.event), item.at));
  return () => handles.forEach((h) => timers.clearTimeout(h));
}
