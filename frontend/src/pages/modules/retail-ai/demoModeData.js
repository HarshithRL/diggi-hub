// Complete in-memory Northvale Retain AI dataset matching the verified Databricks
// harshith_r snapshot (as-of 2026-11-30). Keeps all real API code untouched via flag.

const AS_OF_DATE = "2026-11-30";
const CATALOG = "harshith_r";

function makeMeta(queryMs = 42, extra = {}) {
  return {
    catalog: CATALOG,
    as_of_date: AS_OF_DATE,
    query_ms: queryMs + Math.floor(Math.random() * 24),
    cached: false,
    stale: false,
    source: "databricks",
    ...extra,
  };
}

function wrap(data, queryMs = 42) {
  return Promise.resolve({ data, meta: makeMeta(queryMs) });
}

const THEME_COLORS = {
  Ordering: "#3e63dd",
  Commercial: "#d98a00",
  Payment: "#7a5fb0",
  Profile: "#8a94a3",
  "Product mix": "#0f7f57",
  Market: "#6b7686",
  Delivery: "#d1495b",
  Quality: "#c0392b",
  Relationship: "#2f5d9e",
  Service: "#2f8f9d",
};

const THEME_DESCRIPTIONS = {
  Ordering: "Order value trajectory, frequency, recency, and gap vs typical cadence.",
  Commercial: "RFQ activity, quote win rate, open quotes, and non-annual price moves.",
  Delivery: "On-time/in-full delivery reliability, days late, delay tickets, and plant capacity.",
  Quality: "Quality cases, returns, high-severity defects, and credit notes.",
  Payment: "Overdue invoices, delay beyond terms, payment terms, and rebate status.",
  Relationship: "CRM contact cadence, contract disputes, and account-manager vacancy.",
  Service: "Technical support ticket volume, high-priority backlog, and CSAT.",
  "Product mix": "Category and division breadth changes (silent share-of-wallet leakage).",
  Market: "Published country construction index and YoY trend (S6 macro trap control).",
  Profile: "Static customer segment, tier, geography, and tenure attributes.",
};

const PERSONAS = [
  {
    id: "exec",
    name: "Chief Commercial Officer",
    short_name: "CCO",
    tagline: "Portfolio exposure & systemic plant risk",
    accent_color: "#f59e0b",
    home_page: "command",
    nav_pages: ["assistant", "command", "segments", "agentops", "review", "audit", "data"],
    mission: "Spot where revenue is at risk across regions and distinguish systemic plant/batch events from macro slowdowns.",
    kpis: ["Revenue at risk", "High-risk accounts", "Pending review", "Expected margin protected"],
    assistant_prompts: [
      { label: "Regional exposure", text: "Show revenue at risk by region for key accounts and flag whether France is a market slowdown or true churn." },
      { label: "Top strategic accounts", text: "Who are the top accounts we should chase first and why?" },
      { label: "Systemic plant risk", text: "Which plant drives service-hit accounts this cycle, and should we escalate ops?" },
      { label: "Portfolio & governance", text: "Summarise pending proposals, model quality, and active guardrails." },
    ],
  },
  {
    id: "kam",
    name: "Key Account Manager",
    short_name: "KAM",
    tagline: "Assigned book & evidence-linked briefs",
    accent_color: "#3e63dd",
    home_page: "worklist",
    nav_pages: ["assistant", "worklist", "c360", "segments", "playbooks"],
    mission: "Protect assigned accounts with evidence-linked call briefs and approved playbook actions.",
    kpis: ["Assigned High-risk", "Revenue at risk", "Overdue invoices", "Open quotes"],
    assistant_prompts: [
      { label: "Explain Alpdex risk", text: "Why is Alpdex Construction BV (1006376) at risk?" },
      { label: "Draft call brief", text: "Draft a call brief for Alpdex Construction BV (1006376) using verified evidence." },
      { label: "P-NL01 account impact", text: "Why is Lunton Prefab Systems Lda (1013889) at risk?" },
      { label: "Priority call list", text: "Who should I call first in my account book?" },
    ],
  },
  {
    id: "lead",
    name: "Retention Lead",
    short_name: "Retention Lead",
    tagline: "Evidence grounding & human approval gate",
    accent_color: "#0f7f57",
    home_page: "review",
    nav_pages: ["assistant", "review", "worklist", "c360", "segments", "agentops", "playbooks", "audit", "data"],
    mission: "Verify every AI proposal cites real evidence inside the closed 6-action menu before approving.",
    kpis: ["Pending review", "Escalated", "Approved", "Rejected"],
    assistant_prompts: [
      { label: "Check proposal grounding", text: "Check whether the proposed Delivery Recovery Plan for Alpdex Construction BV (1006376) is grounded in evidence." },
      { label: "Queue summary", text: "Summarise pending proposals and senior co-sign escalations." },
      { label: "Dropped claims", text: "Which claims were removed by the grounding check?" },
      { label: "Playbook check", text: "Which playbook rules trigger most across the pending queue?" },
    ],
  },
  {
    id: "ds",
    name: "Data Scientist / Model owner",
    short_name: "Model owner",
    tagline: "Calibration, baselines, S6 trap & DQ",
    accent_color: "#7a5fb0",
    home_page: "model",
    nav_pages: ["assistant", "model", "data", "agentops", "audit", "segments"],
    mission: "Validate calibrated XGBoost against baselines, monitor drift, S6 trap separation, and pipeline DQ.",
    kpis: ["PR-AUC", "ROC-AUC", "Brier score", "High threshold"],
    assistant_prompts: [
      { label: "Model vs baseline", text: "Compare calibrated XGBoost against logistic regression and the gap rule in a worksheet." },
      { label: "S6 France trap", text: "Is the France slowdown (S6) causing false-positive churn flags?" },
      { label: "DQ & quarantine", text: "Check data quality status, duplicates, and quarantine counts across all 17 tables." },
      { label: "Drift watch", text: "Explain the March 2026 late-delivery drift and calibration accuracy." },
    ],
  },
];

const STORIES = [
  { id: "S1", title: "Plant outage at P-NL01", window: "2025-03-03 to 2025-05-16", expected_theme: "Delivery", kind: "operational_cause" },
  { id: "S2", title: "Insulation list price +9%", window: "From 2024-09-01", expected_theme: "Commercial", kind: "commercial_cause" },
  { id: "S3", title: "Defective fibre-cement batch at P-ES01", window: "2025-06-10 to 2025-07-05", expected_theme: "Quality", kind: "operational_cause" },
  { id: "S4", title: "Account manager departures", window: "2024-04-15, 2025-01-20, 2025-10-06", expected_theme: "Relationship", kind: "relationship_cause" },
  { id: "S5", title: "CEE regional ordering decay", window: "From 2025-04-01", expected_theme: "Ordering", kind: "competitive_cause" },
  { id: "S6", title: "French housing slowdown (trap)", window: "Calendar 2025", expected_theme: "Market", kind: "market_trap" },
  { id: "DRIFT", title: "Post-cutoff late-delivery drift", window: "From 2026-03-01", expected_theme: "Delivery", kind: "population_shift" },
];

const ACTION_META = {
  schedule_am_call: { label: "Schedule AM Call", rule: "R1", owner: "Key Account Manager", save: 0.45 },
  offer_delivery_recovery_plan: { label: "Delivery Recovery Plan", rule: "R2", owner: "Supply Chain", save: 0.5 },
  investigate_quality_batch: { label: "Investigate Quality Batch", rule: "R3", owner: "Quality", save: 0.4 },
  resolve_payment_overdue: { label: "Resolve Payment Overdue", rule: "R4", owner: "Finance", save: 0.3 },
  review_open_quotes: { label: "Review Open Quotes", rule: "R6", owner: "Pricing", save: 0.38 },
  monitor_only: { label: "Monitor Only", rule: "R7", owner: "Retention Lead", save: 0.2 },
};

const PLANT_NAMES = {
  "P-DE01": "Frankfurt Interior",
  "P-DE02": "Stuttgart Insulation",
  "P-NL01": "Rotterdam Logistics Hub",
  "P-FR01": "Lyon Building Systems",
  "P-FR02": "Lille Facade",
  "P-ES01": "Zaragoza Facade",
  "P-SE01": "Gothenburg Roofing",
  "P-PL01": "Krakow Systems",
  "P-PL02": "Poznan Insulation",
};

const AMS = [
  { account_manager_id: "AM-032", am_name: "Account Manager 032", team: "Benelux Key", account_count: 34, high_risk_count: 11, total_revenue_at_risk_eur: 3180000 },
  { account_manager_id: "AM-062", am_name: "Account Manager 062", team: "Iberia Core", account_count: 29, high_risk_count: 9, total_revenue_at_risk_eur: 2440000 },
  { account_manager_id: "AM-014", am_name: "Account Manager 014", team: "DACH Strategic", account_count: 27, high_risk_count: 8, total_revenue_at_risk_eur: 4620000 },
  { account_manager_id: "AM-041", am_name: "Account Manager 041", team: "CEE Regional", account_count: 38, high_risk_count: 12, total_revenue_at_risk_eur: 2790000 },
  { account_manager_id: "AM-023", am_name: "Account Manager 023", team: "France Commercial", account_count: 31, high_risk_count: 5, total_revenue_at_risk_eur: 2150000 },
  { account_manager_id: "AM-055", am_name: "Account Manager 055", team: "Nordics Key", account_count: 26, high_risk_count: 7, total_revenue_at_risk_eur: 1980000 },
];

// Seeded deterministic PRNG for supplementary accounts & scatter points
function makeRng(seed = 20261219) {
  let s = seed >>> 0;
  return () => {
    s = (Math.imul(1664525, s) + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

function buildOrdersSeries(annualRev, trendPct, seedVal) {
  const rng = makeRng(seedVal);
  const months = [
    "2025-12-01", "2026-01-01", "2026-02-01", "2026-03-01",
    "2026-04-01", "2026-05-01", "2026-06-01", "2026-07-01",
    "2026-08-01", "2026-09-01", "2026-10-01", "2026-11-01",
  ];
  const base = annualRev / 12;
  return months.map((month, i) => {
    let mult = 0.88 + rng() * 0.24;
    if (i >= 9) mult *= 1 + trendPct;
    else if (i === 8) mult *= 1 + trendPct * 0.45;
    return {
      month,
      order_value_eur: Math.round(Math.max(base * 0.08, base * mult)),
      order_count: Math.max(1, Math.round(2 + rng() * 6)),
    };
  });
}

// Verified anchor accounts from live Databricks snapshot
const HERO_ACCOUNTS = [
  {
    priority_rank: 1,
    action_type: "early_warning",
    customer_id: "1014860",
    customer_name: "Belmont Trading BV",
    customer_type: "EXPORT",
    tier: "KEY",
    region: "BENELUX",
    account_manager_id: "AM-032",
    am_name: "Account Manager 032",
    team: "Benelux Key",
    churn_probability: 0.92,
    risk_band: "High",
    top_theme: "Ordering",
    annual_revenue_eur: 645650,
    revenue_at_risk_eur: 594000,
    overdue_amount_eur: 31200,
    open_quote_value_eur: 54000,
    rebate_agreement: true,
    payment_terms_days: 45,
    shipping_plant: "P-NL01",
    plant_name: PLANT_NAMES["P-NL01"],
    capacity_index: 0.86,
    customer_late_rate_90d: 0.29,
    top_drivers: "order_value_trend, gap_vs_typical, quotes_90d, late_delivery_rate_90d",
    protective_drivers: "tenure_months, rebate_agreement",
    as_of_date: AS_OF_DATE,
    split: "score",
    suggested_action: "schedule_am_call",
    rec_text: "Order cadence slowed sharply (-44% vs 12m baseline) while 29% of shipments from P-NL01 arrived late [E1, E3, E4]. Open quotes dropped 38% [E5]. Recommend an AM check-in call within 5 working days paired with lane priority confirmation.",
    cited_ids: ["E1", "E2", "E3", "E4", "E5"],
    escalate: true,
    escalation_reason: "High-value export account (>€500k at risk)",
  },
  {
    priority_rank: 2,
    action_type: "early_warning",
    customer_id: "1014269",
    customer_name: "Vikdex Bouwmaterialen Trade Kft.",
    customer_type: "REG_MERCH",
    tier: "CORE",
    region: "CEE",
    account_manager_id: "AM-041",
    am_name: "Account Manager 041",
    team: "CEE Regional",
    churn_probability: 0.96,
    risk_band: "High",
    top_theme: "Ordering",
    annual_revenue_eur: 334375,
    revenue_at_risk_eur: 321000,
    overdue_amount_eur: 18900,
    open_quote_value_eur: 12400,
    rebate_agreement: false,
    payment_terms_days: 45,
    shipping_plant: "P-PL01",
    plant_name: PLANT_NAMES["P-PL01"],
    capacity_index: 0.94,
    customer_late_rate_90d: 0.08,
    top_drivers: "gap_vs_typical, order_value_trend, order_count_90d, quotes_90d",
    protective_drivers: "late_delivery_rate_90d",
    as_of_date: AS_OF_DATE,
    split: "score",
    suggested_action: "schedule_am_call",
    rec_text: "CEE ordering decay pattern (S5): order value declined -51% over 90d with normal delivery reliability [E1, E2, E4]. Quote activity fell to 1 RFQ [E3]. Recommend AM re-engagement call to verify share of wallet.",
    cited_ids: ["E1", "E2", "E3", "E4"],
    escalate: false,
    escalation_reason: "",
  },
  {
    priority_rank: 3,
    action_type: "early_warning",
    customer_id: "1005410",
    customer_name: "Zanlo Construction B.V.",
    customer_type: "LARGE_CONTR",
    tier: "KEY",
    region: "BENELUX",
    account_manager_id: "AM-032",
    am_name: "Account Manager 032",
    team: "Benelux Key",
    churn_probability: 0.2,
    risk_band: "Medium",
    top_theme: "Profile",
    annual_revenue_eur: 1595000,
    revenue_at_risk_eur: 319000,
    overdue_amount_eur: 9400,
    open_quote_value_eur: 142000,
    rebate_agreement: true,
    payment_terms_days: 60,
    shipping_plant: "P-NL01",
    plant_name: PLANT_NAMES["P-NL01"],
    capacity_index: 0.91,
    customer_late_rate_90d: 0.14,
    top_drivers: "customer_type_LARGE_CONTR, quotes_90d, overdue_amount_eur_90d",
    protective_drivers: "rebate_agreement, orders_value_90d",
    as_of_date: AS_OF_DATE,
    split: "score",
    suggested_action: "review_open_quotes",
    rec_text: "Large contractor with €142k in open quotes and minor invoice lag [E1, E2]. Monitor project schedule and review pending insulation quotes before renewing terms.",
    cited_ids: ["E1", "E2", "E3"],
    escalate: true,
    escalation_reason: "Top-5 revenue account requires senior co-sign",
  },
  {
    priority_rank: 69,
    action_type: "early_warning",
    customer_id: "1006376",
    customer_name: "Alpdex Construction BV",
    customer_type: "LARGE_CONTR",
    tier: "CORE",
    region: "BENELUX",
    account_manager_id: "AM-032",
    am_name: "Account Manager 032",
    team: "Benelux Key",
    churn_probability: 0.28,
    risk_band: "High",
    top_theme: "Profile",
    annual_revenue_eur: 632000,
    revenue_at_risk_eur: 178000,
    overdue_amount_eur: 14800,
    open_quote_value_eur: 37800,
    rebate_agreement: true,
    payment_terms_days: 60,
    shipping_plant: "P-ES01",
    plant_name: PLANT_NAMES["P-ES01"],
    capacity_index: 0.92,
    customer_late_rate_90d: 0.0,
    top_drivers: "customer_type_LARGE_CONTR, overdue_amount_eur_90d, order_count_90d, quotes_90d, order_value_trend",
    protective_drivers: "quotes_90d, rebate_agreement",
    as_of_date: AS_OF_DATE,
    split: "score",
    suggested_action: "offer_delivery_recovery_plan",
    rec_text: "Despite 0% late deliveries in the latest 90d window, historical shipments from P-DE01 (1/2), P-NL01 (1/3), and P-FR01 (1/1) slipped behind promised dates [E6, E7, E8], alongside €14.8k overdue invoices [E2] and softer order trend (+0.11 SHAP) [E5]. Offer a proactive Delivery Recovery Plan confirming lane SLAs and reconcile open invoices [E2–E13].",
    cited_ids: ["E2", "E3", "E4", "E5", "E6", "E7", "E8", "E9", "E10", "E11", "E12", "E13"],
    escalate: false,
    escalation_reason: "",
  },
  {
    priority_rank: 94,
    action_type: "early_warning",
    customer_id: "1013889",
    customer_name: "Lunton Prefab Systems Lda",
    customer_type: "PREFAB_OEM",
    tier: "CORE",
    region: "IBERIA",
    account_manager_id: "AM-062",
    am_name: "Account Manager 062",
    team: "Iberia Core",
    churn_probability: 0.17,
    risk_band: "Medium",
    top_theme: "Delivery",
    annual_revenue_eur: 581176,
    revenue_at_risk_eur: 98800,
    overdue_amount_eur: 4200,
    open_quote_value_eur: 62500,
    rebate_agreement: false,
    payment_terms_days: 45,
    shipping_plant: "P-NL01",
    plant_name: PLANT_NAMES["P-NL01"],
    capacity_index: 0.88,
    customer_late_rate_90d: 0.33,
    top_drivers: "late_delivery_rate_90d, avg_days_late_90d, order_value_trend, quotes_90d",
    protective_drivers: "tenure_months",
    as_of_date: AS_OF_DATE,
    split: "score",
    suggested_action: "offer_delivery_recovery_plan",
    rec_text: "Delivery reliability impacted directly by P-NL01 lanes (2 of 6 recent shipments arrived late, +4.2 days avg) [E7]. Pair proactive delivery recovery scheduling with a backup P-ES01 allocation before next prefab run [E1, E2, E4–E11].",
    cited_ids: ["E1", "E2", "E4", "E5", "E6", "E7", "E8", "E9", "E10", "E11"],
    escalate: false,
    escalation_reason: "",
  },
];

// Detailed verified evidence pack for hero accounts
const CUSTOM_EVIDENCE = {
  "1006376": [
    { evidence_id: "E1", evidence_type: "shap", theme: "Profile", evidence_text: "customer_type_LARGE_CONTR = 1 (SHAP +0.206): large contractor project cadence increases churn sensitivity.", as_of_date: AS_OF_DATE },
    { evidence_id: "E2", evidence_type: "shap", theme: "Payment", evidence_text: "overdue_amount_eur_90d = €14,800 (SHAP +0.147): unpaid invoices beyond 60-day terms.", as_of_date: AS_OF_DATE },
    { evidence_id: "E3", evidence_type: "shap", theme: "Ordering", evidence_text: "order_count_90d = 5 orders (SHAP +0.142): below 12-month trailing run rate of 7.4 orders/quarter.", as_of_date: AS_OF_DATE },
    { evidence_id: "E4", evidence_type: "shap", theme: "Commercial", evidence_text: "quotes_90d = 4 active quotes worth €37,800 (SHAP -0.124, protective signal).", as_of_date: AS_OF_DATE },
    { evidence_id: "E5", evidence_type: "shap", theme: "Ordering", evidence_text: "order_value_trend = -18% vs prior 12m baseline (SHAP +0.114).", as_of_date: AS_OF_DATE },
    { evidence_id: "E6", evidence_type: "delivery", theme: "Delivery", evidence_text: "Plant P-DE01 lane: 1 of 2 historical shipments delivered late (+3 days past promised date).", as_of_date: AS_OF_DATE },
    { evidence_id: "E7", evidence_type: "delivery", theme: "Delivery", evidence_text: "Plant P-NL01 lane: 1 of 3 historical shipments delivered late during residual recovery backlog.", as_of_date: AS_OF_DATE },
    { evidence_id: "E8", evidence_type: "delivery", theme: "Delivery", evidence_text: "Plant P-FR01 lane: 1 of 1 cross-border shipment delayed (+2 days, carrier reschedule).", as_of_date: AS_OF_DATE },
    { evidence_id: "E9", evidence_type: "delivery", theme: "Delivery", evidence_text: "Latest 90d on-time rate stabilized at 100% (0 late), showing operational recovery window.", as_of_date: AS_OF_DATE },
    { evidence_id: "E10", evidence_type: "crm", theme: "Relationship", evidence_text: "CRM interaction 2026-10-18: buyer asked for firmer ETA commitments ahead of Q1 facade phase.", as_of_date: AS_OF_DATE },
    { evidence_id: "E11", evidence_type: "crm", theme: "Relationship", evidence_text: "Active rebate agreement in place (60-day payment terms); no contract dispute flagged.", as_of_date: AS_OF_DATE },
    { evidence_id: "E12", evidence_type: "quality", theme: "Quality", evidence_text: "Primary plant P-ES01 recorded 201 DELAMINATION cases in 2025; 0 open defects on this account.", as_of_date: AS_OF_DATE },
    { evidence_id: "E13", evidence_type: "crm", theme: "Commercial", evidence_text: "Open quote #Q-88412 (€37.8k) awaiting confirmation on Interior Systems & Facade delivery dates.", as_of_date: AS_OF_DATE },
  ],
  "1013889": [
    { evidence_id: "E1", evidence_type: "shap", theme: "Delivery", evidence_text: "late_delivery_rate_90d = 33.3% (SHAP +0.28): well above the 15% R2 delivery playbook trigger.", as_of_date: AS_OF_DATE },
    { evidence_id: "E2", evidence_type: "shap", theme: "Ordering", evidence_text: "order_value_trend = -19% vs 12m baseline (SHAP +0.16).", as_of_date: AS_OF_DATE },
    { evidence_id: "E3", evidence_type: "shap", theme: "Profile", evidence_text: "tenure_months = 48 (SHAP -0.09, protective): 4-year repeat prefab buyer.", as_of_date: AS_OF_DATE },
    { evidence_id: "E4", evidence_type: "delivery", theme: "Delivery", evidence_text: "Average delay across late orders: +4.2 days past promised delivery date.", as_of_date: AS_OF_DATE },
    { evidence_id: "E5", evidence_type: "delivery", theme: "Delivery", evidence_text: "Service ticket #T-51042 opened for delayed panel delivery on active modular build.", as_of_date: AS_OF_DATE },
    { evidence_id: "E6", evidence_type: "crm", theme: "Commercial", evidence_text: "€62.5k open RFQ pipeline in Iberia Core awaiting lead-time confirmation.", as_of_date: AS_OF_DATE },
    { evidence_id: "E7", evidence_type: "delivery", theme: "Delivery", evidence_text: "Plant P-NL01 shipping lane: 2 of 6 recent shipments arrived late (linked to S1 Rotterdam bottleneck).", as_of_date: AS_OF_DATE },
    { evidence_id: "E8", evidence_type: "delivery", theme: "Delivery", evidence_text: "Backup routing option available via P-ES01 (Zaragoza Facade, peak late 12%).", as_of_date: AS_OF_DATE },
    { evidence_id: "E9", evidence_type: "crm", theme: "Relationship", evidence_text: "Last AM contact by Account Manager 062 was 21 days ago (no vacancy).", as_of_date: AS_OF_DATE },
    { evidence_id: "E10", evidence_type: "crm", theme: "Payment", evidence_text: "Overdue balance minor (€4.2k, <10 days past 45-day terms).", as_of_date: AS_OF_DATE },
    { evidence_id: "E11", evidence_type: "quality", theme: "Quality", evidence_text: "Zero returns or delamination credit notes logged against this account.", as_of_date: AS_OF_DATE },
  ],
};

const CUSTOM_DRIVERS = {
  "1006376": [
    { customer_id: "1006376", as_of_date: AS_OF_DATE, rank: 1, feature: "customer_type_LARGE_CONTR", theme: "Profile", direction: "increases_risk", shap_value: 0.2064, feature_value: 1 },
    { customer_id: "1006376", as_of_date: AS_OF_DATE, rank: 2, feature: "overdue_amount_eur_90d", theme: "Payment", direction: "increases_risk", shap_value: 0.1473, feature_value: 14800 },
    { customer_id: "1006376", as_of_date: AS_OF_DATE, rank: 3, feature: "order_count_90d", theme: "Ordering", direction: "increases_risk", shap_value: 0.1415, feature_value: 5 },
    { customer_id: "1006376", as_of_date: AS_OF_DATE, rank: 4, feature: "quotes_90d", theme: "Commercial", direction: "decreases_risk", shap_value: -0.1237, feature_value: 4 },
    { customer_id: "1006376", as_of_date: AS_OF_DATE, rank: 5, feature: "order_value_trend", theme: "Ordering", direction: "increases_risk", shap_value: 0.1138, feature_value: -0.18 },
  ],
  "1013889": [
    { customer_id: "1013889", as_of_date: AS_OF_DATE, rank: 1, feature: "late_delivery_rate_90d", theme: "Delivery", direction: "increases_risk", shap_value: 0.2812, feature_value: 0.333 },
    { customer_id: "1013889", as_of_date: AS_OF_DATE, rank: 2, feature: "avg_days_late_90d", theme: "Delivery", direction: "increases_risk", shap_value: 0.1945, feature_value: 4.2 },
    { customer_id: "1013889", as_of_date: AS_OF_DATE, rank: 3, feature: "order_value_trend", theme: "Ordering", direction: "increases_risk", shap_value: 0.1604, feature_value: -0.19 },
    { customer_id: "1013889", as_of_date: AS_OF_DATE, rank: 4, feature: "quotes_90d", theme: "Commercial", direction: "decreases_risk", shap_value: -0.1021, feature_value: 3 },
    { customer_id: "1013889", as_of_date: AS_OF_DATE, rank: 5, feature: "tenure_months", theme: "Profile", direction: "decreases_risk", shap_value: -0.0894, feature_value: 48 },
  ],
};

// Build 50 total worklist/recommendation accounts + 120 scatter points
const PREFIXES = [
  "Kessler", "Nordic", "Alpina", "Rhein", "Batimat", "Iberia", "Delta", "Vista",
  "Hanse", "Polar", "Terra", "Mistral", "Orion", "Baltic", "Cobalt", "Granit",
  "Sierra", "Nova", "Helix", "Atlas", "Fjord", "Ridge", "Borealis", "Cascade",
  "Quartz", "Ember", "Meridian", "Vistula", "Tagus", "Cedar", "Alder", "Dune",
];
const SUFFIXES = ["Bau GmbH", "Baustoffe AG", "Supply BV", "Materials SA", "Contracting AS", "Systems Sp. z o.o.", "Trade AB", "Distribution SL"];
const REGIONS_LIST = ["DACH", "BENELUX", "FRANCE", "IBERIA", "NORDICS", "CEE"];
const TYPES_LIST = ["REG_MERCH", "NAT_DIST", "INSTALLER", "LARGE_CONTR", "PREFAB_OEM", "RETAIL", "EXPORT"];
const TIERS_LIST = ["STRATEGIC", "KEY", "CORE", "TAIL"];
const THEMES_LIST = ["Ordering", "Commercial", "Payment", "Delivery", "Quality", "Profile", "Product mix", "Market"];
const REGION_PLANT = {
  DACH: "P-DE01",
  BENELUX: "P-NL01",
  FRANCE: "P-FR01",
  IBERIA: "P-ES01",
  NORDICS: "P-SE01",
  CEE: "P-PL01",
};
const THEME_ACTION = {
  Ordering: "schedule_am_call",
  Delivery: "offer_delivery_recovery_plan",
  Quality: "investigate_quality_batch",
  Commercial: "review_open_quotes",
  Payment: "resolve_payment_overdue",
  Relationship: "schedule_am_call",
  "Product mix": "schedule_am_call",
  Profile: "monitor_only",
  Market: "monitor_only",
};

function buildAllAccounts() {
  const rng = makeRng(20261130);
  const list = [...HERO_ACCOUNTS];
  const usedIds = new Set(list.map((a) => a.customer_id));
  const usedNames = new Set(list.map((a) => a.customer_name));

  for (let i = 0; i < 65; i += 1) {
    let cid = String(1001200 + Math.floor(rng() * 18000));
    while (usedIds.has(cid)) cid = String(Number(cid) + 1);
    usedIds.add(cid);

    let name = `${PREFIXES[i % PREFIXES.length]} ${SUFFIXES[Math.floor(rng() * SUFFIXES.length)]}`;
    if (usedNames.has(name)) name = `${name} ${i + 2}`;
    usedNames.add(name);

    const region = REGIONS_LIST[i % REGIONS_LIST.length];
    const ctype = TYPES_LIST[i % TYPES_LIST.length];
    const tier = i < 8 ? "STRATEGIC" : i < 24 ? "KEY" : i < 48 ? "CORE" : "TAIL";
    const theme = region === "FRANCE" && i % 5 === 0 ? "Market" : THEMES_LIST[i % THEMES_LIST.length];
    const am = AMS[i % AMS.length];
    const plant = i % 7 === 0 ? "P-NL01" : REGION_PLANT[region];
    const prob = i < 36 ? 0.25 + rng() * 0.65 : i < 55 ? 0.13 + rng() * 0.11 : 0.04 + rng() * 0.08;
    const band = prob >= 0.237 ? "High" : prob >= 0.12 ? "Medium" : "Low";
    const annual = tier === "STRATEGIC" ? 1800000 + rng() * 1800000 : tier === "KEY" ? 700000 + rng() * 800000 : tier === "CORE" ? 220000 + rng() * 480000 : 80000 + rng() * 140000;
    const rar = Math.round(annual * prob);
    const lateRate = plant === "P-NL01" ? 0.18 + rng() * 0.28 : rng() * 0.14;
    const action = THEME_ACTION[theme] || "schedule_am_call";

    list.push({
      priority_rank: list.length + 1,
      action_type: i % 9 === 0 ? "win_back" : "early_warning",
      customer_id: cid,
      customer_name: name,
      customer_type: ctype,
      tier,
      region,
      account_manager_id: am.account_manager_id,
      am_name: am.am_name,
      team: am.team,
      churn_probability: Number(prob.toFixed(4)),
      risk_band: band,
      top_theme: theme,
      annual_revenue_eur: Math.round(annual),
      revenue_at_risk_eur: rar,
      overdue_amount_eur: theme === "Payment" ? Math.round(18000 + rng() * 35000) : Math.round(rng() * 12000),
      open_quote_value_eur: Math.round(15000 + rng() * 110000),
      rebate_agreement: rng() > 0.45,
      payment_terms_days: tier === "STRATEGIC" ? 60 : 45,
      shipping_plant: plant,
      plant_name: PLANT_NAMES[plant],
      capacity_index: Number((0.84 + rng() * 0.15).toFixed(3)),
      customer_late_rate_90d: Number(lateRate.toFixed(4)),
      top_drivers: `${theme === "Delivery" ? "late_delivery_rate_90d" : "order_value_trend"}, gap_vs_typical, quotes_90d`,
      protective_drivers: "tenure_months",
      as_of_date: AS_OF_DATE,
      split: "score",
      suggested_action: action,
      rec_text:
        theme === "Market"
          ? "Country construction demand index dipped in France (S6). Delivery and quality remain healthy — monitor only to avoid over-contacting [E1, E2]."
          : `${theme} signal elevated (${Math.round(prob * 100)}% risk, €${Math.round(rar / 1000)}k exposure). Evidence links ${plant} operations and recent order slowdown [E1, E2, E3]. Recommend ${ACTION_META[action].label}.`,
      cited_ids: theme === "Market" ? ["E1", "E2"] : ["E1", "E2", "E3", "E4"],
      escalate: tier === "STRATEGIC" && i < 6,
      escalation_reason: tier === "STRATEGIC" && i < 6 ? "Top-5 strategic account requires senior co-sign" : "",
    });
  }

  return list
    .sort((a, b) => b.revenue_at_risk_eur - a.revenue_at_risk_eur)
    .map((a, idx) => ({ ...a, priority_rank: a.customer_id === "1006376" ? 69 : a.customer_id === "1013889" ? 94 : idx + 1 }));
}

const ALL_ACCOUNTS = buildAllAccounts();
const ACCOUNT_MAP = new Map(ALL_ACCOUNTS.map((a) => [a.customer_id, a]));

// Mutable in-memory review state for live interactive Approve / Edit / Reject during demo
const REVIEWS = [];
const REC_STATUS = new Map(); // customer_id -> { status, latest }

// Top 50 recommendations (guaranteeing hero accounts are included)
const REC_LIST = (() => {
  const mustHave = ["1006376", "1013889", "1014860", "1014269", "1005410"].map((id) => ACCOUNT_MAP.get(id)).filter(Boolean);
  const rest = ALL_ACCOUNTS.filter((a) => !mustHave.some((m) => m.customer_id === a.customer_id)).slice(0, 50 - mustHave.length);
  return [...mustHave, ...rest];
})();

function statusOf(cid) {
  const rec = REC_STATUS.get(cid);
  return rec ? rec.status : "pending";
}

function reviewStats() {
  let pending = 0;
  let approved = 0;
  let edited = 0;
  let rejected = 0;
  let approvedMargin = 0;
  REC_LIST.forEach((r) => {
    const st = statusOf(r.customer_id);
    if (st === "pending") pending += 1;
    else if (st === "approved") {
      approved += 1;
      const save = ACTION_META[r.suggested_action]?.save ?? 0.35;
      approvedMargin += r.revenue_at_risk_eur * 0.28 * save;
    } else if (st === "approved (edited)") {
      approved += 1;
      edited += 1;
      const save = ACTION_META[r.suggested_action]?.save ?? 0.35;
      approvedMargin += r.revenue_at_risk_eur * 0.28 * save;
    } else if (st === "rejected") rejected += 1;
  });
  return {
    total: REC_LIST.length,
    pending,
    approved,
    edited,
    rejected,
    approved_expected_margin_eur: Math.round(approvedMargin),
  };
}

function evidenceFor(acc) {
  if (CUSTOM_EVIDENCE[acc.customer_id]) return CUSTOM_EVIDENCE[acc.customer_id];
  return [
    { evidence_id: "E1", evidence_type: "shap", theme: acc.top_theme, evidence_text: `${acc.top_theme} primary driver pushed calibrated risk to ${Math.round(acc.churn_probability * 100)}%.`, as_of_date: AS_OF_DATE },
    { evidence_id: "E2", evidence_type: "delivery", theme: "Delivery", evidence_text: `Primary plant ${acc.shipping_plant} (${acc.plant_name}) recorded ${Math.round(acc.customer_late_rate_90d * 100)}% late deliveries over 90d.`, as_of_date: AS_OF_DATE },
    { evidence_id: "E3", evidence_type: "crm", theme: "Commercial", evidence_text: `Open RFQ pipeline: €${Math.round(acc.open_quote_value_eur / 1000)}k · overdue balance €${Math.round(acc.overdue_amount_eur / 1000)}k.`, as_of_date: AS_OF_DATE },
    { evidence_id: "E4", evidence_type: "crm", theme: "Relationship", evidence_text: `Assigned to ${acc.am_name} (${acc.team}); rebate active: ${acc.rebate_agreement ? "yes" : "no"}.`, as_of_date: AS_OF_DATE },
  ];
}

function driversFor(acc) {
  if (CUSTOM_DRIVERS[acc.customer_id]) return CUSTOM_DRIVERS[acc.customer_id];
  const p = acc.churn_probability;
  return [
    { customer_id: acc.customer_id, as_of_date: AS_OF_DATE, rank: 1, feature: acc.top_theme === "Delivery" ? "late_delivery_rate_90d" : "order_value_trend", theme: acc.top_theme, direction: "increases_risk", shap_value: Number((0.18 + p * 0.25).toFixed(4)), feature_value: Number((acc.customer_late_rate_90d || -0.24).toFixed(3)) },
    { customer_id: acc.customer_id, as_of_date: AS_OF_DATE, rank: 2, feature: "gap_vs_typical", theme: "Ordering", direction: "increases_risk", shap_value: Number((0.12 + p * 0.16).toFixed(4)), feature_value: 1.8 },
    { customer_id: acc.customer_id, as_of_date: AS_OF_DATE, rank: 3, feature: "overdue_amount_eur_90d", theme: "Payment", direction: "increases_risk", shap_value: 0.0942, feature_value: acc.overdue_amount_eur },
    { customer_id: acc.customer_id, as_of_date: AS_OF_DATE, rank: 4, feature: "quotes_90d", theme: "Commercial", direction: "decreases_risk", shap_value: -0.0815, feature_value: 3 },
    { customer_id: acc.customer_id, as_of_date: AS_OF_DATE, rank: 5, feature: "tenure_months", theme: "Profile", direction: "decreases_risk", shap_value: -0.0623, feature_value: 41 },
  ];
}

function formatRecommendation(acc) {
  const am = ACTION_META[acc.suggested_action] || ACTION_META.monitor_only;
  const st = statusOf(acc.customer_id);
  const entry = REC_STATUS.get(acc.customer_id);
  return {
    customer_id: acc.customer_id,
    customer_name: acc.customer_name,
    as_of_date: AS_OF_DATE,
    risk_band: acc.risk_band,
    churn_probability: acc.churn_probability,
    revenue_at_risk_eur: acc.revenue_at_risk_eur,
    annual_revenue_eur: acc.annual_revenue_eur,
    suggested_action: acc.suggested_action,
    action_label: am.label,
    primary_rule: am.rule,
    action_owner: am.owner,
    recommendation_text: entry?.editedText || acc.rec_text,
    cited_ids: acc.cited_ids,
    model_name: "system.ai.claude-sonnet-5-5",
    region: acc.region,
    tier: acc.tier,
    am_name: acc.am_name,
    top_theme: acc.top_theme,
    shipping_plant: acc.shipping_plant,
    review_status: st,
    escalate: acc.escalate,
    escalation_reason: acc.escalation_reason,
    latest_review: entry?.latest || null,
  };
}

// ---------------------------------------------------------------------------
// Exported live-replica page data providers
// ---------------------------------------------------------------------------

export function demoMeta() {
  return wrap({
    personas: PERSONAS,
    account_managers: AMS,
    catalog: CATALOG,
    as_of_date: AS_OF_DATE,
  }, 18);
}

export function demoWarmup() {
  return wrap({ ok: true, warmed: true }, 12);
}

export function demoCommandPage() {
  const rs = reviewStats();
  return wrap({
    kpi: {
      as_of_date: AS_OF_DATE,
      customers_scored: 1929,
      high_risk_customers: 257,
      medium_risk_customers: 499,
      high_risk_annual_revenue_m_eur: 25.76,
      expected_revenue_at_risk_m_eur: 89.72,
    },
    review_stats: rs,
    by_region: [
      { region: "DACH", customers_scored: 412, high_risk_customers: 59, revenue_at_risk_eur: 26300000 },
      { region: "FRANCE", customers_scored: 325, high_risk_customers: 25, revenue_at_risk_eur: 14100000 },
      { region: "CEE", customers_scored: 368, high_risk_customers: 51, revenue_at_risk_eur: 13200000 },
      { region: "BENELUX", customers_scored: 294, high_risk_customers: 39, revenue_at_risk_eur: 12500000 },
      { region: "IBERIA", customers_scored: 266, high_risk_customers: 40, revenue_at_risk_eur: 12200000 },
      { region: "NORDICS", customers_scored: 249, high_risk_customers: 43, revenue_at_risk_eur: 11200000 },
      { region: "Unassigned", customers_scored: 15, high_risk_customers: 0, revenue_at_risk_eur: 285000 },
    ],
    by_type: [
      { customer_type: "REG_MERCH", revenue_at_risk_eur: 21400000 },
      { customer_type: "INSTALLER", revenue_at_risk_eur: 19200000 },
      { customer_type: "NAT_DIST", revenue_at_risk_eur: 16800000 },
      { customer_type: "LARGE_CONTR", revenue_at_risk_eur: 13100000 },
      { customer_type: "PREFAB_OEM", revenue_at_risk_eur: 9400000 },
      { customer_type: "EXPORT", revenue_at_risk_eur: 5900000 },
      { customer_type: "RETAIL", revenue_at_risk_eur: 3920000 },
    ],
    by_tier: [
      { tier: "STRATEGIC", customers_scored: 148, high_risk_customers: 28, revenue_at_risk_eur: 29100000 },
      { tier: "KEY", customers_scored: 412, high_risk_customers: 64, revenue_at_risk_eur: 27800000 },
      { tier: "CORE", customers_scored: 842, high_risk_customers: 112, revenue_at_risk_eur: 23400000 },
      { tier: "TAIL", customers_scored: 527, high_risk_customers: 53, revenue_at_risk_eur: 9420000 },
    ],
    trend: [
      { as_of_date: "2025-07-31", split: "test", revenue_at_risk_m_eur: 81.4, high_risk_customers: 232 },
      { as_of_date: "2025-08-31", split: "test", revenue_at_risk_m_eur: 83.1, high_risk_customers: 241 },
      { as_of_date: "2025-09-30", split: "test", revenue_at_risk_m_eur: 85.9, high_risk_customers: 248 },
      { as_of_date: "2025-10-31", split: "test", revenue_at_risk_m_eur: 86.4, high_risk_customers: 251 },
      { as_of_date: "2025-11-30", split: "test", revenue_at_risk_m_eur: 84.8, high_risk_customers: 244 },
      { as_of_date: "2025-12-31", split: "test", revenue_at_risk_m_eur: 82.6, high_risk_customers: 239 },
      { as_of_date: "2026-01-31", split: "test", revenue_at_risk_m_eur: 83.9, high_risk_customers: 242 },
      { as_of_date: "2026-02-28", split: "test", revenue_at_risk_m_eur: 85.2, high_risk_customers: 247 },
      { as_of_date: "2026-03-31", split: "test", revenue_at_risk_m_eur: 88.6, high_risk_customers: 263 },
      { as_of_date: "2026-04-30", split: "test", revenue_at_risk_m_eur: 91.2, high_risk_customers: 271 },
      { as_of_date: "2026-05-31", split: "test", revenue_at_risk_m_eur: 90.4, high_risk_customers: 268 },
      { as_of_date: "2026-06-30", split: "test", revenue_at_risk_m_eur: 89.7, high_risk_customers: 264 },
      { as_of_date: "2026-07-31", split: "test", revenue_at_risk_m_eur: 88.9, high_risk_customers: 260 },
      { as_of_date: "2026-08-31", split: "test", revenue_at_risk_m_eur: 89.1, high_risk_customers: 259 },
      { as_of_date: "2026-09-30", split: "score", revenue_at_risk_m_eur: 89.3, high_risk_customers: 258 },
      { as_of_date: "2026-10-31", split: "score", revenue_at_risk_m_eur: 89.55, high_risk_customers: 256 },
      { as_of_date: "2026-11-30", split: "score", revenue_at_risk_m_eur: 89.72, high_risk_customers: 257 },
    ],
    driver_themes_high: [
      { theme: "Ordering", driver_mentions: 16311 },
      { theme: "Commercial", driver_mentions: 4335 },
      { theme: "Payment", driver_mentions: 2349 },
      { theme: "Profile", driver_mentions: 1234 },
      { theme: "Product mix", driver_mentions: 392 },
      { theme: "Market", driver_mentions: 24 },
    ],
    top_accounts: HERO_ACCOUNTS.slice(0, 5),
    model_summary: {
      xgb_pr_auc: 0.641,
      xgb_roc_auc: 0.81,
      rule_pr_auc: 0.595,
      xgb_brier: 0.101,
      xgb_threshold: 0.237,
    },
    dq_summary: {
      sources_pass: 17,
      sources_under: 0,
      sources_over: 0,
      quarantine_rows: 4815,
    },
    theme_colors: THEME_COLORS,
  }, 48);
}

export function demoSegmentsPage() {
  const summary = [];
  const regions = [
    ["DACH", 412, 59, 26300000],
    ["FRANCE", 325, 25, 14100000],
    ["CEE", 368, 51, 13200000],
    ["BENELUX", 294, 39, 12500000],
    ["IBERIA", 266, 40, 12200000],
    ["NORDICS", 249, 43, 11200000],
  ];
  regions.forEach(([region, total, high, rar], idx) => {
    const theme = THEMES_LIST[idx % THEMES_LIST.length];
    const ctype = TYPES_LIST[idx % TYPES_LIST.length];
    const tier = TIERS_LIST[idx % TIERS_LIST.length];
    summary.push({
      region,
      top_theme: theme,
      customer_type: ctype,
      tier,
      risk_band: "High",
      customer_count: high,
      annual_revenue_eur: Math.round(rar * 1.45),
      revenue_at_risk_eur: Math.round(rar * 0.62),
    });
    summary.push({
      region,
      top_theme: THEMES_LIST[(idx + 1) % THEMES_LIST.length],
      customer_type: TYPES_LIST[(idx + 2) % TYPES_LIST.length],
      tier: TIERS_LIST[(idx + 1) % TIERS_LIST.length],
      risk_band: "Low",
      customer_count: total - high,
      annual_revenue_eur: Math.round(rar * 2.1),
      revenue_at_risk_eur: Math.round(rar * 0.38),
    });
  });

  return wrap({
    threshold: 0.237,
    theme_colors: THEME_COLORS,
    theme_descriptions: THEME_DESCRIPTIONS,
    summary,
    scatter: ALL_ACCOUNTS,
  }, 44);
}

export function demoWorklistPage(params = {}) {
  const riskBand = (params.risk_band || "").trim();
  const actionType = (params.action_type || "").trim();
  const region = (params.region || "").trim();
  const amName = (params.am_name || "").trim();
  const search = (params.search || "").trim().toLowerCase();
  const limit = Number(params.limit || 50);
  const offset = Number(params.offset || 0);

  let rows = ALL_ACCOUNTS.map((a) => {
    const inRecs = REC_LIST.some((r) => r.customer_id === a.customer_id);
    const am = ACTION_META[a.suggested_action] || ACTION_META.monitor_only;
    return {
      ...a,
      has_recommendation: inRecs,
      review_status: inRecs ? statusOf(a.customer_id) : "pending",
      action_label: am.label,
    };
  });

  if (riskBand) rows = rows.filter((r) => r.risk_band === riskBand);
  if (actionType) rows = rows.filter((r) => r.action_type === actionType);
  if (region) rows = rows.filter((r) => r.region === region);
  if (amName) rows = rows.filter((r) => r.am_name === amName);
  if (search) {
    rows = rows.filter(
      (r) => r.customer_name.toLowerCase().includes(search) || r.customer_id.toLowerCase().includes(search),
    );
  }
  const total = rows.length;
  return wrap({
    rows: rows.slice(offset, offset + limit),
    total_matching: total,
    account_managers: AMS,
  }, 36);
}

export function demoC360Page(customerId) {
  const acc = ACCOUNT_MAP.get(customerId) || ACCOUNT_MAP.get("1006376") || ALL_ACCOUNTS[0];
  const inRecs = REC_LIST.some((r) => r.customer_id === acc.customer_id);
  const matchedRules = [
    { id: "R2", title: "Logistics review and delivery-priority check", owner: "Supply Chain", action_code: "offer_delivery_recovery_plan" },
    { id: "R1", title: "Account-manager call within 5 working days", owner: "Key Account Manager", action_code: "schedule_am_call" },
  ];
  const custReviews = REVIEWS.filter((rv) => rv.customer_id === acc.customer_id);
  return wrap({
    profile: acc,
    drivers: driversFor(acc),
    evidence: evidenceFor(acc),
    orders_monthly: buildOrdersSeries(acc.annual_revenue_eur, acc.top_theme === "Ordering" ? -0.34 : -0.18, Number(acc.customer_id) || 1001),
    recommendation: inRecs ? formatRecommendation(acc) : null,
    reviews: custReviews,
    matched_rules: matchedRules,
  }, 38);
}

export function demoReviewPage() {
  return wrap({
    review_table: `${CATALOG}.ai_module.case_review`,
    recommendations: REC_LIST.map(formatRecommendation),
  }, 32);
}

export function demoSubmitReview(customerId, payload = {}) {
  const acc = ACCOUNT_MAP.get(customerId);
  const decision = String(payload.decision || "approve").toLowerCase();
  const status = decision === "edit" ? "approved (edited)" : decision === "reject" ? "rejected" : "approved";
  const record = {
    customer_id: customerId,
    as_of_date: payload.as_of_date || AS_OF_DATE,
    decision,
    reviewer: "Harshith R",
    reviewer_note: payload.reviewer_note || "",
    recommendation_snapshot: payload.recommendation_snapshot || acc?.rec_text || "",
    reviewed_at: new Date().toISOString(),
  };
  REVIEWS.unshift(record);
  REC_STATUS.set(customerId, {
    status,
    editedText: decision === "edit" ? payload.reviewer_note : undefined,
    latest: record,
  });
  return wrap({ ok: true, status, record, stats: reviewStats() }, 28);
}

export function demoPlaybooksPage() {
  return wrap({
    rules: [
      { id: "R1", action_code: "schedule_am_call", title: "Account-manager call within 5 working days", trigger: "Order value down >30% or rising gap vs typical cadence", owner: "Key Account Manager", illustrative_save_rate: 0.45, live_recommendation_count: 16 },
      { id: "R2", action_code: "offer_delivery_recovery_plan", title: "Logistics review and delivery-priority check", trigger: "Late-delivery rate >15% or plant outage exposure (P-NL01)", owner: "Supply Chain", illustrative_save_rate: 0.5, live_recommendation_count: 12 },
      { id: "R3", action_code: "investigate_quality_batch", title: "Quality follow-up visit and batch inspection", trigger: "High-severity quality cases, returns spike, or DELAMINATION", owner: "Quality", illustrative_save_rate: 0.4, live_recommendation_count: 6 },
      { id: "R4", action_code: "resolve_payment_overdue", title: "Review payment terms with credit control", trigger: "Overdue invoices or payment delay >15 days past terms", owner: "Finance", illustrative_save_rate: 0.3, live_recommendation_count: 7 },
      { id: "R5", action_code: "schedule_am_call", title: "Re-engagement offer for dormant account", trigger: "Extended ordering gap (90+ days or >2x typical cadence)", owner: "Key Account Manager", illustrative_save_rate: 0.35, live_recommendation_count: 3 },
      { id: "R6", action_code: "review_open_quotes", title: "Pricing & open-quote review", trigger: "Quote conversion <20% or recent price-increase impact", owner: "Pricing", illustrative_save_rate: 0.38, live_recommendation_count: 4 },
      { id: "R7", action_code: "monitor_only", title: "Monitor account & schedule next cycle check", trigger: "Mild, mixed, or macro-slowdown (S6) signals without fault", owner: "Retention Lead", illustrative_save_rate: 0.2, live_recommendation_count: 2 },
    ],
    escalation_rules: [
      { id: "ESC-1", label: "Top-5 strategic accounts by annual revenue require senior co-sign" },
      { id: "ESC-2", label: "High-risk accounts with sparse evidence require Retention Lead + CCO sign-off" },
      { id: "ESC-3", label: "Active contract disputes in CRM notes route to human-only handling" },
      { id: "ESC-4", label: "Two consecutive rejections send the case back to Strategy for rework" },
    ],
  }, 24);
}

export function demoModelPage() {
  return wrap({
    comparison: [
      { model: "xgboost_calibrated", pr_auc: 0.641, roc_auc: 0.81, precision_at_top10pct: 0.84, recall_at_top10pct: 0.439, brier: 0.101, threshold: 0.237 },
      { model: "logistic_regression", pr_auc: 0.633, roc_auc: 0.795, precision_at_top10pct: 0.789, recall_at_top10pct: 0.413, brier: 0.19, threshold: 0.625 },
      { model: "rule_gap", pr_auc: 0.595, roc_auc: 0.738, precision_at_top10pct: 0.795, recall_at_top10pct: 0.416, brier: 0.113, threshold: 0.246 },
    ],
    splits: [
      { split: "validation", min_date: "2025-01-31", max_date: "2025-06-30", row_count: 12645, avg_prob: 0.173, actual_churn_rate: 0.173 },
      { split: "test", min_date: "2025-07-31", max_date: "2026-08-31", row_count: 29159, avg_prob: 0.21, actual_churn_rate: 0.191 },
      { split: "score", min_date: "2026-09-30", max_date: "2026-11-30", row_count: 5802, avg_prob: 0.168, actual_churn_rate: null },
    ],
    calibration: [
      { bucket: "0–10%", row_count: 2064, avg_predicted: 0.05, actual_churn: 0.01 },
      { bucket: "10–20%", row_count: 19471, avg_predicted: 0.131, actual_churn: 0.103 },
      { bucket: "20–30%", row_count: 4747, avg_predicted: 0.241, actual_churn: 0.235 },
      { bucket: "30–50%", row_count: 439, avg_predicted: 0.361, actual_churn: 0.453 },
      { bucket: "50–100%", row_count: 2438, avg_predicted: 0.888, actual_churn: 0.915 },
    ],
    france_trap: [
      { cohort: "FRANCE (S6 market check)", rows_scored: 5172, high_rate: 0.194, actual_churn_rate: 0.16 },
      { cohort: "Rest of Europe", rows_scored: 23987, high_rate: 0.218, actual_churn_rate: 0.198 },
    ],
    ops_delivery: [
      { shipping_plant: "P-NL01", delivery_month: "2025-04-01", deliveries: 4120, late_deliveries: 2843, late_delivery_rate: 0.69 },
      { shipping_plant: "P-SE01", delivery_month: "2026-11-01", deliveries: 2180, late_deliveries: 305, late_delivery_rate: 0.14 },
      { shipping_plant: "P-PL02", delivery_month: "2026-10-01", deliveries: 2490, late_deliveries: 349, late_delivery_rate: 0.14 },
      { shipping_plant: "P-DE01", delivery_month: "2026-11-01", deliveries: 3810, late_deliveries: 533, late_delivery_rate: 0.14 },
      { shipping_plant: "P-DE02", delivery_month: "2026-10-01", deliveries: 3120, late_deliveries: 437, late_delivery_rate: 0.14 },
      { shipping_plant: "P-FR01", delivery_month: "2026-11-01", deliveries: 2940, late_deliveries: 382, late_delivery_rate: 0.13 },
      { shipping_plant: "P-PL01", delivery_month: "2026-10-01", deliveries: 2630, late_deliveries: 342, late_delivery_rate: 0.13 },
      { shipping_plant: "P-ES01", delivery_month: "2026-10-01", deliveries: 2780, late_deliveries: 334, late_delivery_rate: 0.12 },
      { shipping_plant: "P-FR02", delivery_month: "2026-09-01", deliveries: 2310, late_deliveries: 277, late_delivery_rate: 0.12 },
    ],
    ops_quality_totals: [
      { defect_code: "DIMENSION", cases: 463 },
      { defect_code: "WRONG_ITEM", cases: 421 },
      { defect_code: "DAMAGED_IN_TRANSIT", cases: 415 },
      { defect_code: "COLOUR", cases: 406 },
      { defect_code: "SURFACE", cases: 378 },
      { defect_code: "DELAMINATION", cases: 201 },
    ],
    stories: STORIES,
  }, 46);
}

export function demoAgentOpsPage() {
  return wrap({
    pipeline: {
      name: "northvale_bronze_silver_dq",
      state: "IDLE",
      job_run_name: "northvale_e2e_bronze_to_dashboard",
      updates: [
        { update_id: "upd_9618eaa89519", creation_time: "2026-12-19T01:51:00Z", state: "COMPLETED" },
        { update_id: "upd_7a3f11c0284b", creation_time: "2026-12-18T18:20:00Z", state: "COMPLETED" },
      ],
    },
    evidence_summary: [
      { evidence_type: "shap", item_count: 1000, customer_count: 200 },
      { evidence_type: "delivery", item_count: 846, customer_count: 194 },
      { evidence_type: "crm", item_count: 258, customer_count: 142 },
      { evidence_type: "quality", item_count: 15, customer_count: 12 },
    ],
    recommendation_count: REC_LIST.length,
    review_count: REVIEWS.length,
    raci_workflow: [
      { step: 1, name: "Score and rank all accounts", kind: "Tool (XGBoost @prod)", cco: "I", ds: "R/A", kam: "I", lead: "I" },
      { step: 2, name: "Build numbered evidence pack (E1..En)", kind: "Pipeline / Agent", cco: "I", ds: "A", kam: "C", lead: "I" },
      { step: 3, name: "Commercial & market context enrichment", kind: "Feature / Agent", cco: "I", ds: "A", kam: "C", lead: "I" },
      { step: 4, name: "Recommend grounded actions from closed playbook", kind: "LLM (claude-sonnet-5-5)", cco: "C", ds: "C", kam: "C", lead: "A" },
      { step: 5, name: "Grounding filter (drop invalid citations / actions)", kind: "Tool (deterministic)", cco: "I", ds: "A", kam: "I", lead: "I" },
      { step: 6, name: "Human review (approve, edit, reject with reason)", kind: "Approval Gate", cco: "C (escalations)", ds: "I", kam: "I", lead: "R/A" },
      { step: 7, name: "Prepare engagement draft from approved actions", kind: "Draft only", cco: "I", ds: "I", kam: "C", lead: "A" },
      { step: 8, name: "Contact the customer and log field outcome", kind: "Human", cco: "I", ds: "I", kam: "R", lead: "A" },
      { step: 9, name: "Monitor outcomes, drift, and DQ expectations", kind: "Scheduled Job", cco: "I", ds: "R", kam: "C", lead: "C" },
    ],
  }, 34);
}

export function demoAuditPage() {
  return wrap({
    reviews: REVIEWS,
    stats: reviewStats(),
    guardrails: [
      { risk: "Invented facts", control: "Every claim in case_recommendation must cite verified [E1..En] IDs from case_evidence; unknown IDs are stripped." },
      { risk: "Unapproved actions", control: "suggested_action is constrained to a closed 6-action menu; any off-menu output rewrites to monitor_only." },
      { risk: "Over-trust in model score", control: "Model score shown beside rule_gap baseline, calibrated probability bands, live PR-AUC/Brier, and synthetic notice." },
      { risk: "Autonomous customer contact", control: "Human approval gate required before drafts are usable; zero external email/send tools exist in this module." },
      { risk: "Macro slowdown false alarms", control: "Country construction index (S6) included in features and surfaced in Segments so market dips are separated from churn." },
      { risk: "Data leakage", control: "Point-in-time feature joins require event_date <= as_of_date; future 90d label window strictly separated from score split." },
    ],
  }, 26);
}

export function demoDataLineagePage() {
  const ing = "2026-12-19T01:51:00Z";
  const sources = [
    ["erp", "customers", "erp_customers", 1, 2400],
    ["erp", "products", "erp_products", 1, 192],
    ["erp", "plants", "erp_plants", 1, 9],
    ["erp", "price_events", "erp_price_events", 1, 134],
    ["erp", "sales_orders", "erp_sales_orders", 71, 409626],
    ["erp", "sales_order_lines", "erp_sales_order_lines", 71, 1277959],
    ["erp", "invoices", "erp_invoices", 71, 399813],
    ["erp", "payments", "erp_payments", 71, 391627],
    ["crm", "accounts", "crm_accounts", 1, 2400],
    ["crm", "users", "crm_users", 1, 63],
    ["crm", "account_owner_history", "crm_account_owner_history", 1, 2514],
    ["crm", "interactions", "crm_interactions", 71, 80152],
    ["crm", "quotes", "crm_quotes", 71, 298158],
    ["logistics", "deliveries", "logistics_deliveries", 71, 894245],
    ["quality", "cases", "quality_cases", 71, 7278],
    ["service", "tickets", "service_tickets", 71, 34807],
    ["ext", "market_index", "ext_market_index", 1, 994],
  ].map(([source_system, entity, bronze_table, file_count, rows_landed]) => ({
    source_system,
    entity,
    bronze_table,
    file_count,
    rows_landed,
    expected_rows: rows_landed,
    row_delta: 0,
    status: "PASS",
    first_ingested_at: ing,
    last_ingested_at: ing,
  }));

  return wrap({
    kpi: {
      sources_pass: 17,
      sources_under: 0,
      sources_over: 0,
      total_files: 650,
      total_rows: 4120000,
      latest_ingested_at: ing,
      duplicate_tables: 2,
      quarantine_rows: 4815,
      unexpected_high_nulls: 0,
    },
    ontology_summary: { valid: true, validation_errors: [], entity_types: 17, relations: 24 },
    sources,
    file_quality: [
      { quality_status: "PASS", file_count: 648, total_rows: 4118900, rescued_rows: 0 },
      { quality_status: "WARN", file_count: 2, total_rows: 1100, rescued_rows: 0 },
    ],
    duplicates: [
      { bronze_table: "erp_sales_orders", business_keys: "order_no", total_rows: 409626, distinct_key_combos: 405570, duplicate_row_estimate: 4056, has_duplicates: true },
      { bronze_table: "logistics_deliveries", business_keys: "delivery_no", total_rows: 894245, distinct_key_combos: 885302, duplicate_row_estimate: 8943, has_duplicates: true },
      { bronze_table: "erp_customers", business_keys: "customer_no", total_rows: 2400, distinct_key_combos: 2400, duplicate_row_estimate: 0, has_duplicates: false },
      { bronze_table: "crm_accounts", business_keys: "crm_account_id", total_rows: 2400, distinct_key_combos: 2400, duplicate_row_estimate: 0, has_duplicates: false },
    ],
    column_profile: [
      { source_system: "service", entity: "tickets", column_name: "csat_score", null_count: 20884, null_rate: 0.6, expected_sparse: true, severity: "PASS", expected_reason: "60% missing on purpose" },
      { source_system: "crm", entity: "interactions", column_name: "note_text", null_count: 9618, null_rate: 0.12, expected_sparse: true, severity: "PASS", expected_reason: "12% missing notes" },
      { source_system: "quality", entity: "cases", column_name: "severity", null_count: 582, null_rate: 0.08, expected_sparse: true, severity: "PASS", expected_reason: "8% optional severity" },
      { source_system: "logistics", entity: "deliveries", column_name: "carrier", null_count: 26827, null_rate: 0.03, expected_sparse: false, severity: "WARN" },
      { source_system: "crm", entity: "accounts", column_name: "erp_customer_no", null_count: 48, null_rate: 0.02, expected_sparse: false, severity: "WARN" },
    ],
    quarantine: [
      { source_table: "logistics_deliveries", rule: "orphan_order_no", quarantined_rows: 4809, latest_quarantined_at: ing },
      { source_table: "crm_accounts", rule: "unmatched_erp_customer_key", quarantined_rows: 6, latest_quarantined_at: ing },
    ],
    metric_views: [
      { id: "mv_churn_risk", uc_name: "harshith_r.gold.northvale_churn_risk", grain: "customer × as_of_date", dimensions: [["region", "region"], ["risk_band", "risk_band"], ["tier", "tier"], ["top_theme", "top_theme"]], measures: [["rar", "revenue_at_risk_eur"], ["high", "high_risk_customers"], ["scored", "customers_scored"]] },
      { id: "mv_ops_delivery", uc_name: "harshith_r.gold.northvale_ops_delivery", grain: "delivery_month × shipping_plant", dimensions: [["m", "delivery_month"], ["p", "shipping_plant"]], measures: [["rate", "late_delivery_rate"], ["late", "late_deliveries"], ["days", "avg_days_late"]] },
      { id: "mv_ops_quality", uc_name: "harshith_r.gold.northvale_ops_quality", grain: "case_month × defect_code × severity", dimensions: [["m", "case_month"], ["d", "defect_code"], ["s", "severity"]], measures: [["c", "quality_cases"], ["cn", "credit_note_eur"]] },
      { id: "mv_ops_commercial", uc_name: "harshith_r.gold.northvale_ops_commercial", grain: "quote_month × status × division_code", dimensions: [["m", "quote_month"], ["st", "status"], ["dv", "division_code"]], measures: [["q", "quotes"], ["wr", "win_rate"], ["v", "quote_value_eur"]] },
    ],
    lineage: {
      pipeline: { name: "northvale_bronze_silver_dq", id: "9618eaa8-9519-49b6-9d2b-fb1b46b74438", job_run_name: "northvale_e2e_bronze_to_dashboard" },
      live_silver_schema: "sliver",
      layers: [
        { id: "source", label: "Source Systems (6)" },
        { id: "bronze", label: "Bronze (17)" },
        { id: "dq", label: "Bronze DQ Views (5)" },
        { id: "silver", label: "Curated sliver.* (18)" },
        { id: "gold_ml", label: "Gold ML & Models (7)" },
        { id: "gold_mart", label: "Dashboard Marts (9)" },
        { id: "metric_view", label: "UC Metric Views (4)" },
        { id: "ai_module", label: "AI Module (3)" },
        { id: "persona", label: "Persona KPIs (4)" },
      ],
      nodes: [
        // 1. Source Systems (6)
        { id: "src_erp", label: "ERP", layer: "source", kind: "system", description: "Customers, products, plants, price events, sales orders, lines, invoices, payments." },
        { id: "src_crm", label: "CRM", layer: "source", kind: "system", description: "Accounts, users, owner history, interactions, quotes (spelling variants & 2% missing ERP keys)." },
        { id: "src_logistics", label: "Logistics", layer: "source", kind: "system", description: "Shipments, promised vs actual delivery dates, carriers (0.5% orphan orders, 3% null carriers)." },
        { id: "src_quality", label: "Quality", layer: "source", kind: "system", description: "Defect cases, severity, batch codes (DELAMINATION at P-ES01), credit notes." },
        { id: "src_service", label: "Service", layer: "source", kind: "system", description: "Support tickets, priorities, categories, CSAT (60% missing by design, US timestamps)." },
        { id: "src_ext", label: "External Market", layer: "source", kind: "system", description: "Published country monthly construction demand index (S6 France slowdown signal)." },

        // 2. Bronze Auto Loader streaming tables (17)
        { id: "brz_erp_customers", label: "erp_customers", layer: "bronze", uc_name: "harshith_r.bronze.erp_customers", kind: "streaming_table", description: "Master ERP customer directory (key: customer_no).", live: { status: "PASS", rows_landed: 2400, expected_rows: 2400, file_count: 1, last_ingested_at: ing } },
        { id: "brz_erp_products", label: "erp_products", layer: "bronze", uc_name: "harshith_r.bronze.erp_products", kind: "streaming_table", description: "Product catalog across 4 divisions (key: material_no).", live: { status: "PASS", rows_landed: 192, expected_rows: 192, file_count: 1, last_ingested_at: ing } },
        { id: "brz_erp_plants", label: "erp_plants", layer: "bronze", uc_name: "harshith_r.bronze.erp_plants", kind: "streaming_table", description: "9 manufacturing plants (P-DE01..P-PL02, incl. P-NL01 & P-ES01).", live: { status: "PASS", rows_landed: 9, expected_rows: 9, file_count: 1, last_ingested_at: ing } },
        { id: "brz_erp_price_events", label: "erp_price_events", layer: "bronze", uc_name: "harshith_r.bronze.erp_price_events", kind: "streaming_table", description: "List-price change log incl. S2 +9% Insulation move.", live: { status: "PASS", rows_landed: 134, expected_rows: 134, file_count: 1, last_ingested_at: ing } },
        { id: "brz_erp_orders", label: "erp_sales_orders", layer: "bronze", uc_name: "harshith_r.bronze.erp_sales_orders", kind: "streaming_table", description: "Order headers (1% re-sent duplicates, 2% dd.MM.yyyy dates).", live: { status: "PASS", rows_landed: 409626, expected_rows: 409626, file_count: 71, has_duplicates: true, duplicate_rows: 4056, last_ingested_at: ing } },
        { id: "brz_erp_order_lines", label: "erp_sales_order_lines", layer: "bronze", uc_name: "harshith_r.bronze.erp_sales_order_lines", kind: "streaming_table", description: "Order line items (1% trailing spaces on material_no).", live: { status: "PASS", rows_landed: 1277959, expected_rows: 1277959, file_count: 71, last_ingested_at: ing } },
        { id: "brz_erp_invoices", label: "erp_invoices", layer: "bronze", uc_name: "harshith_r.bronze.erp_invoices", kind: "streaming_table", description: "Invoices (0.5% comma-decimal amounts e.g. 1234,56).", live: { status: "PASS", rows_landed: 399813, expected_rows: 399813, file_count: 71, last_ingested_at: ing } },
        { id: "brz_erp_payments", label: "erp_payments", layer: "bronze", uc_name: "harshith_r.bronze.erp_payments", kind: "streaming_table", description: "Payment receipts used to compute point-in-time overdue balance.", live: { status: "PASS", rows_landed: 391627, expected_rows: 391627, file_count: 71, last_ingested_at: ing } },
        { id: "brz_crm_accounts", label: "crm_accounts", layer: "bronze", uc_name: "harshith_r.bronze.crm_accounts", kind: "streaming_table", description: "CRM accounts (5% type spelling variants, 2% null erp_customer_no).", live: { status: "PASS", rows_landed: 2400, expected_rows: 2400, file_count: 1, last_ingested_at: ing } },
        { id: "brz_crm_users", label: "crm_users", layer: "bronze", uc_name: "harshith_r.bronze.crm_users", kind: "streaming_table", description: "63 account managers & regional sales teams.", live: { status: "PASS", rows_landed: 63, expected_rows: 63, file_count: 1, last_ingested_at: ing } },
        { id: "brz_crm_owner_hist", label: "crm_account_owner_history", layer: "bronze", uc_name: "harshith_r.bronze.crm_account_owner_history", kind: "streaming_table", description: "SCD ownership history tracking S4 4-month AM vacancies.", live: { status: "PASS", rows_landed: 2514, expected_rows: 2514, file_count: 1, last_ingested_at: ing } },
        { id: "brz_crm_interactions", label: "crm_interactions", layer: "bronze", uc_name: "harshith_r.bronze.crm_interactions", kind: "streaming_table", description: "CRM touches & call notes (12% null note_text).", live: { status: "PASS", rows_landed: 80152, expected_rows: 80152, file_count: 71, last_ingested_at: ing } },
        { id: "brz_crm_quotes", label: "crm_quotes", layer: "bronze", uc_name: "harshith_r.bronze.crm_quotes", kind: "streaming_table", description: "RFQs & quote win/loss lifecycle.", live: { status: "PASS", rows_landed: 298158, expected_rows: 298158, file_count: 71, last_ingested_at: ing } },
        { id: "brz_logistics", label: "logistics_deliveries", layer: "bronze", uc_name: "harshith_r.bronze.logistics_deliveries", kind: "streaming_table", description: "Shipments (1% dupes, 0.5% orphan orders, 3% null carriers).", live: { status: "PASS", rows_landed: 894245, expected_rows: 894245, file_count: 71, has_duplicates: true, duplicate_rows: 8943, last_ingested_at: ing } },
        { id: "brz_quality", label: "quality_cases", layer: "bronze", uc_name: "harshith_r.bronze.quality_cases", kind: "streaming_table", description: "Defect & return cases (8% null severity).", live: { status: "PASS", rows_landed: 7278, expected_rows: 7278, file_count: 71, last_ingested_at: ing } },
        { id: "brz_service", label: "service_tickets", layer: "bronze", uc_name: "harshith_r.bronze.service_tickets", kind: "streaming_table", description: "Support tickets (2% US MM/dd/yyyy HH:mm timestamps, 60% null CSAT).", live: { status: "PASS", rows_landed: 34807, expected_rows: 34807, file_count: 71, last_ingested_at: ing } },
        { id: "brz_ext_market", label: "ext_market_index", layer: "bronze", uc_name: "harshith_r.bronze.ext_market_index", kind: "streaming_table", description: "Monthly construction demand index by country.", live: { status: "PASS", rows_landed: 994, expected_rows: 994, file_count: 1, last_ingested_at: ing } },

        // 3. Bronze DQ Views (5)
        { id: "dq_source_summary", label: "dq_source_summary", layer: "dq", uc_name: "harshith_r.bronze.dq_source_summary", kind: "materialized_view", description: "Landed vs expected row count check per source entity (17/17 PASS).", live: { status: "PASS", rows_landed: 17, expected_rows: 17 } },
        { id: "dq_file_manifest", label: "dq_file_manifest", layer: "dq", uc_name: "harshith_r.bronze.dq_file_manifest", kind: "materialized_view", description: "Ingested Auto Loader file inventory & lineage timestamps (650 files).", live: { status: "PASS", rows_landed: 650, expected_rows: 650 } },
        { id: "dq_file_quality", label: "dq_file_quality", layer: "dq", uc_name: "harshith_r.bronze.dq_file_quality", kind: "materialized_view", description: "Empty / _rescued_data / null business-key checks per file.", live: { status: "PASS", rows_landed: 650 } },
        { id: "dq_column_profile", label: "dq_column_profile", layer: "dq", uc_name: "harshith_r.bronze.dq_column_profile", kind: "materialized_view", description: "Payload null-rate profiler separating expected-sparse columns (csat_score).", live: { status: "PASS", rows_landed: 142 } },
        { id: "dq_key_duplicates", label: "dq_key_duplicates", layer: "dq", uc_name: "harshith_r.bronze.dq_key_duplicates", kind: "materialized_view", description: "Pre-dedupe duplicate business-key detection (2 tables flagged).", live: { status: "PASS", rows_landed: 17, has_duplicates: true, duplicate_rows: 12999 } },

        // 4. Curated Silver (sliver.* — 18)
        { id: "slv_xref_customer", label: "xref_crm_erp_customer", layer: "silver", uc_name: "harshith_r.sliver.xref_crm_erp_customer", kind: "materialized_view", description: "Direct ERP key match or unique name+country fallback (xref_method).", live: { status: "PASS", rows_landed: 2394 } },
        { id: "slv_dim_customer", label: "dim_customer", layer: "silver", uc_name: "harshith_r.sliver.dim_customer", kind: "materialized_view", description: "Conformed ERP + CRM customer master with normalized crm_customer_type.", live: { status: "PASS", rows_landed: 2400 } },
        { id: "slv_dim_product", label: "dim_product", layer: "silver", uc_name: "harshith_r.sliver.dim_product", kind: "materialized_view", description: "Trimmed material_no product hierarchy.", live: { status: "PASS", rows_landed: 192 } },
        { id: "slv_dim_plant", label: "dim_plant", layer: "silver", uc_name: "harshith_r.sliver.dim_plant", kind: "materialized_view", description: "Manufacturing plants with region mapping.", live: { status: "PASS", rows_landed: 9 } },
        { id: "slv_dim_am", label: "dim_account_manager", layer: "silver", uc_name: "harshith_r.sliver.dim_account_manager", kind: "materialized_view", description: "Account manager directory & regional teams.", live: { status: "PASS", rows_landed: 63 } },
        { id: "slv_dim_owner_hist", label: "dim_account_owner_history", layer: "silver", uc_name: "harshith_r.sliver.dim_account_owner_history", kind: "materialized_view", description: "Effective-dated owner intervals powering point-in-time am_vacant feature.", live: { status: "PASS", rows_landed: 2514 } },
        { id: "slv_dim_date", label: "dim_date", layer: "silver", uc_name: "harshith_r.sliver.dim_date", kind: "materialized_view", description: "Calendar & month-end as-of grid (Jan 2021 – Nov 2026).", live: { status: "PASS", rows_landed: 2160 } },
        { id: "slv_fact_order", label: "fact_sales_order", layer: "silver", uc_name: "harshith_r.sliver.fact_sales_order", kind: "materialized_view", description: "Deduplicated orders (409,626 bronze → 405,570 silver), ISO + DE dates parsed.", live: { status: "PASS", rows_landed: 405570 } },
        { id: "slv_fact_order_line", label: "fact_sales_order_line", layer: "silver", uc_name: "harshith_r.sliver.fact_sales_order_line", kind: "materialized_view", description: "Order lines with trimmed material_no keys.", live: { status: "PASS", rows_landed: 1277959 } },
        { id: "slv_fact_delivery", label: "fact_delivery", layer: "silver", uc_name: "harshith_r.sliver.fact_delivery", kind: "materialized_view", description: "Deduplicated deliveries with days_late & late_flag (orphans removed).", live: { status: "PASS", rows_landed: 880493 } },
        { id: "slv_fact_invoice", label: "fact_invoice", layer: "silver", uc_name: "harshith_r.sliver.fact_invoice", kind: "materialized_view", description: "Invoices with comma-decimal cleanup & paid_date joined from payments.", live: { status: "PASS", rows_landed: 399813 } },
        { id: "slv_fact_quote", label: "fact_quote", layer: "silver", uc_name: "harshith_r.sliver.fact_quote", kind: "materialized_view", description: "Quotes with point-in-time win/loss expiry timestamps.", live: { status: "PASS", rows_landed: 298158 } },
        { id: "slv_fact_quality", label: "fact_quality_case", layer: "silver", uc_name: "harshith_r.sliver.fact_quality_case", kind: "materialized_view", description: "Typed quality cases, defect_code, returns & credit note EUR.", live: { status: "PASS", rows_landed: 7278 } },
        { id: "slv_fact_ticket", label: "fact_service_ticket", layer: "silver", uc_name: "harshith_r.sliver.fact_service_ticket", kind: "materialized_view", description: "Service tickets with parsed US MM/dd/yyyy HH:mm timestamps.", live: { status: "PASS", rows_landed: 34807 } },
        { id: "slv_fact_crm", label: "fact_crm_interaction", layer: "silver", uc_name: "harshith_r.sliver.fact_crm_interaction", kind: "materialized_view", description: "CRM touchpoints linked via xref_crm_erp_customer.", live: { status: "PASS", rows_landed: 80152 } },
        { id: "slv_fact_price", label: "fact_price_event", layer: "silver", uc_name: "harshith_r.sliver.fact_price_event", kind: "materialized_view", description: "Typed price-increase events joined into max_price_increase_180d_pct.", live: { status: "PASS", rows_landed: 134 } },
        { id: "slv_ext_market", label: "ext_market_index", layer: "silver", uc_name: "harshith_r.sliver.ext_market_index", kind: "materialized_view", description: "Published macro demand index with YoY change (S6 trap control).", live: { status: "PASS", rows_landed: 994 } },
        { id: "slv_quarantine", label: "quarantine", layer: "silver", uc_name: "harshith_r.sliver.quarantine", kind: "materialized_view", description: "4,809 orphan deliveries + 6 unmatched CRM accounts kept out of ML.", live: { status: "QUARANTINED", rows_landed: 4815 } },

        // 5. Gold ML & Models (7)
        { id: "gld_features", label: "ml_feature_snapshot", layer: "gold_ml", uc_name: "harshith_r.gold.ml_feature_snapshot", kind: "managed_table", description: "45 point-in-time columns per customer × month (strict event_date <= as_of_date)." },
        { id: "gld_training", label: "ml_training_set", layer: "gold_ml", uc_name: "harshith_r.gold.ml_training_set", kind: "managed_table", description: "Time-split features + seasonal 90d churn label (no future leakage)." },
        { id: "mdl_xgb", label: "churn_xgb@prod", layer: "gold_ml", uc_name: "harshith_r.gold.churn_xgb", kind: "uc_model", description: "Isotonic-calibrated XGBoost (PR-AUC 0.641, ROC-AUC 0.810, Brier 0.101)." },
        { id: "mdl_logreg", label: "churn_baseline_logreg@prod", layer: "gold_ml", uc_name: "harshith_r.gold.churn_baseline_logreg", kind: "uc_model", description: "Class-weighted logistic regression baseline (PR-AUC 0.633, Brier 0.190)." },
        { id: "gld_pred", label: "ml_prediction", layer: "gold_ml", uc_name: "harshith_r.gold.ml_prediction", kind: "managed_table", description: "Calibrated probability, risk band (thr 0.237), € at risk across val/test/score.", live: { status: "PASS", rows_landed: 47606 } },
        { id: "gld_shap", label: "ml_explanation", layer: "gold_ml", uc_name: "harshith_r.gold.ml_explanation", kind: "managed_table", description: "Top-5 SHAP log-odds contributions mapped to business themes." },
        { id: "gld_model_metric", label: "ml_model_metric", layer: "gold_ml", uc_name: "harshith_r.gold.ml_model_metric", kind: "managed_table", description: "Held-out test metrics across Rule (0.595), LogReg (0.633), XGB (0.641)." },

        // 6. Gold Dashboard Marts (9)
        { id: "mrt_portfolio_kpi", label: "mart_portfolio_kpi", layer: "gold_mart", uc_name: "harshith_r.gold.mart_portfolio_kpi", kind: "managed_table", description: "Top-line €89.72M risk, 257 High / 1,929 scored, 499 Medium." },
        { id: "mrt_risk_trend", label: "mart_risk_trend", layer: "gold_mart", uc_name: "harshith_r.gold.mart_risk_trend", kind: "managed_table", description: "Monthly risk trend by region (test grey vs score accent)." },
        { id: "mrt_worklist", label: "mart_worklist", layer: "gold_mart", uc_name: "harshith_r.gold.mart_worklist", kind: "managed_table", description: "Ranked early-warning & win-back queue with AM, plant, & top drivers.", live: { status: "PASS", rows_landed: 1929 } },
        { id: "mrt_driver_themes", label: "mart_driver_themes", layer: "gold_mart", uc_name: "harshith_r.gold.mart_driver_themes", kind: "managed_table", description: "Driver theme mentions across risk bands (Ordering 16,311)." },
        { id: "mrt_model_quality", label: "mart_model_quality", layer: "gold_mart", uc_name: "harshith_r.gold.mart_model_quality", kind: "managed_table", description: "Model comparison chart dataset powering Model Lab." },
        { id: "mrt_ops_signals", label: "mart_ops_signals", layer: "gold_mart", uc_name: "harshith_r.gold.mart_ops_signals", kind: "managed_table", description: "Operational anomaly series (P-NL01 69% peak, DELAMINATION 201)." },
        { id: "mrt_case_drivers", label: "mart_case_drivers", layer: "gold_mart", uc_name: "harshith_r.gold.mart_case_drivers", kind: "managed_table", description: "Per-customer SHAP driver bars for Customer 360." },
        { id: "mrt_case_profile", label: "mart_case_profile", layer: "gold_mart", uc_name: "harshith_r.gold.mart_case_profile", kind: "managed_table", description: "Enriched case profile joining worklist, plant, & AM context." },
        { id: "mrt_dq_health", label: "mart_dq_health", layer: "gold_mart", uc_name: "harshith_r.gold.mart_dq_health", kind: "managed_table", description: "Unified DQ health strip across bronze checks & silver quarantine." },

        // 7. UC Metric Views (4)
        { id: "mv_churn_risk", label: "northvale_churn_risk", layer: "metric_view", uc_name: "harshith_r.gold.northvale_churn_risk", kind: "metric_view", description: "Governed churn exposure measures across region, band, tier, & theme." },
        { id: "mv_ops_delivery", label: "northvale_ops_delivery", layer: "metric_view", uc_name: "harshith_r.gold.northvale_ops_delivery", kind: "metric_view", description: "Governed late-delivery rate & avg days late by plant & month." },
        { id: "mv_ops_quality", label: "northvale_ops_quality", layer: "metric_view", uc_name: "harshith_r.gold.northvale_ops_quality", kind: "metric_view", description: "Governed quality cases, severity, & credit note EUR." },
        { id: "mv_ops_commercial", label: "northvale_ops_commercial", layer: "metric_view", uc_name: "harshith_r.gold.northvale_ops_commercial", kind: "metric_view", description: "Governed quote volume, win rate, & division value." },

        // 8. AI Module (3)
        { id: "ai_evidence", label: "case_evidence", layer: "ai_module", uc_name: "harshith_r.ai_module.case_evidence", kind: "managed_table", description: "Numbered E1..En structured evidence rows (shap, delivery, crm, quality).", live: { status: "PASS", rows_landed: 2119 } },
        { id: "ai_recommendation", label: "case_recommendation", layer: "ai_module", uc_name: "harshith_r.ai_module.case_recommendation", kind: "managed_table", description: "Grounded claude-sonnet-5-5 proposals constrained to 6 approved actions.", live: { status: "PASS", rows_landed: 50 } },
        { id: "ai_review", label: "case_review", layer: "ai_module", uc_name: "harshith_r.ai_module.case_review", kind: "delta_append", description: "Immutable human approve / edit / reject audit trail.", live: { status: "PASS", rows_landed: REVIEWS.length } },

        // 9. Persona KPIs (4)
        { id: "per_cco", label: "Chief Commercial Officer", layer: "persona", kind: "persona", description: "Command center, Segments, AI Ops, Governance, Data & Lineage (dashboard/slides/doc)." },
        { id: "per_kam", label: "Key Account Manager", layer: "persona", kind: "persona", description: "AM-scoped Worklist, Customer 360, Segments, Playbooks (doc briefs only)." },
        { id: "per_lead", label: "Retention Lead", layer: "persona", kind: "persona", description: "Review queue, Worklist, C360, Playbooks, Governance, Data & Lineage." },
        { id: "per_ds", label: "Model Owner / DS", layer: "persona", kind: "persona", description: "Model lab, Data & Lineage, AI Ops, Governance, Segments (worksheet/dashboard)." },
      ],
      edges: [
        // Source -> Bronze (17)
        ["src_erp", "brz_erp_customers"],
        ["src_erp", "brz_erp_products"],
        ["src_erp", "brz_erp_plants"],
        ["src_erp", "brz_erp_price_events"],
        ["src_erp", "brz_erp_orders"],
        ["src_erp", "brz_erp_order_lines"],
        ["src_erp", "brz_erp_invoices"],
        ["src_erp", "brz_erp_payments"],
        ["src_crm", "brz_crm_accounts"],
        ["src_crm", "brz_crm_users"],
        ["src_crm", "brz_crm_owner_hist"],
        ["src_crm", "brz_crm_interactions"],
        ["src_crm", "brz_crm_quotes"],
        ["src_logistics", "brz_logistics"],
        ["src_quality", "brz_quality"],
        ["src_service", "brz_service"],
        ["src_ext", "brz_ext_market"],
        // Bronze -> DQ Views
        ["brz_erp_orders", "dq_source_summary"],
        ["brz_logistics", "dq_source_summary"],
        ["brz_crm_accounts", "dq_source_summary"],
        ["brz_quality", "dq_source_summary"],
        ["brz_service", "dq_source_summary"],
        ["brz_erp_orders", "dq_key_duplicates"],
        ["brz_logistics", "dq_key_duplicates"],
        ["brz_erp_orders", "dq_file_manifest"],
        ["brz_erp_orders", "dq_file_quality"],
        ["brz_service", "dq_column_profile"],
        ["brz_crm_interactions", "dq_column_profile"],
        ["brz_quality", "dq_column_profile"],
        ["brz_erp_customers", "dq_column_profile"],
        // Bronze -> Silver (sliver.*)
        ["brz_erp_customers", "slv_xref_customer"],
        ["brz_crm_accounts", "slv_xref_customer"],
        ["brz_erp_customers", "slv_dim_customer"],
        ["brz_crm_accounts", "slv_dim_customer"],
        ["slv_xref_customer", "slv_dim_customer"],
        ["slv_dim_owner_hist", "slv_dim_customer"],
        ["brz_erp_plants", "slv_dim_plant"],
        ["brz_erp_products", "slv_dim_product"],
        ["brz_crm_users", "slv_dim_am"],
        ["brz_crm_owner_hist", "slv_dim_owner_hist"],
        ["brz_erp_orders", "slv_fact_order"],
        ["brz_erp_orders", "slv_dim_date"],
        ["brz_erp_order_lines", "slv_fact_order_line"],
        ["brz_logistics", "slv_fact_delivery"],
        ["brz_erp_invoices", "slv_fact_invoice"],
        ["brz_erp_payments", "slv_fact_invoice"],
        ["brz_crm_quotes", "slv_fact_quote"],
        ["brz_quality", "slv_fact_quality"],
        ["brz_service", "slv_fact_ticket"],
        ["brz_crm_interactions", "slv_fact_crm"],
        ["brz_erp_price_events", "slv_fact_price"],
        ["brz_ext_market", "slv_ext_market"],
        ["brz_logistics", "slv_quarantine"],
        ["brz_crm_accounts", "slv_quarantine"],
        ["brz_erp_orders", "slv_quarantine"],
        // Silver -> Gold ML
        ["slv_dim_customer", "gld_features"],
        ["slv_dim_date", "gld_features"],
        ["slv_dim_owner_hist", "gld_features"],
        ["slv_dim_product", "gld_features"],
        ["slv_dim_plant", "gld_features"],
        ["slv_fact_order", "gld_features"],
        ["slv_fact_order_line", "gld_features"],
        ["slv_fact_delivery", "gld_features"],
        ["slv_fact_invoice", "gld_features"],
        ["slv_fact_quote", "gld_features"],
        ["slv_fact_quality", "gld_features"],
        ["slv_fact_ticket", "gld_features"],
        ["slv_fact_crm", "gld_features"],
        ["slv_fact_price", "gld_features"],
        ["slv_ext_market", "gld_features"],
        ["gld_features", "gld_training"],
        ["gld_training", "mdl_xgb"],
        ["gld_training", "mdl_logreg"],
        ["mdl_xgb", "gld_pred"],
        ["mdl_xgb", "gld_shap"],
        ["mdl_xgb", "gld_model_metric"],
        ["mdl_logreg", "gld_model_metric"],
        // Gold ML & Silver -> Dashboard Marts
        ["gld_pred", "mrt_portfolio_kpi"],
        ["gld_pred", "mrt_risk_trend"],
        ["gld_pred", "mrt_worklist"],
        ["gld_shap", "mrt_worklist"],
        ["slv_dim_customer", "mrt_worklist"],
        ["slv_dim_am", "mrt_worklist"],
        ["slv_dim_plant", "mrt_worklist"],
        ["slv_fact_invoice", "mrt_worklist"],
        ["slv_fact_quote", "mrt_worklist"],
        ["gld_shap", "mrt_driver_themes"],
        ["gld_model_metric", "mrt_model_quality"],
        ["slv_fact_delivery", "mrt_ops_signals"],
        ["slv_fact_quality", "mrt_ops_signals"],
        ["gld_shap", "mrt_case_drivers"],
        ["mrt_worklist", "mrt_case_profile"],
        ["dq_source_summary", "mrt_dq_health"],
        ["slv_quarantine", "mrt_dq_health"],
        // Silver / Gold -> UC Metric Views
        ["gld_pred", "mv_churn_risk"],
        ["slv_fact_delivery", "mv_ops_delivery"],
        ["slv_fact_quality", "mv_ops_quality"],
        ["slv_fact_quote", "mv_ops_commercial"],
        // Gold + Silver -> AI Module
        ["mrt_case_drivers", "ai_evidence"],
        ["slv_fact_delivery", "ai_evidence"],
        ["slv_fact_quality", "ai_evidence"],
        ["slv_fact_crm", "ai_evidence"],
        ["mrt_worklist", "ai_recommendation"],
        ["ai_evidence", "ai_recommendation"],
        ["ai_recommendation", "ai_review"],
        // Marts / Metric Views / AI -> Personas
        ["mrt_portfolio_kpi", "per_cco"],
        ["mrt_risk_trend", "per_cco"],
        ["mrt_driver_themes", "per_cco"],
        ["mv_churn_risk", "per_cco"],
        ["mrt_dq_health", "per_cco"],
        ["ai_review", "per_cco"],
        ["mrt_worklist", "per_kam"],
        ["mrt_case_profile", "per_kam"],
        ["mrt_case_drivers", "per_kam"],
        ["ai_evidence", "per_kam"],
        ["mv_ops_commercial", "per_kam"],
        ["ai_recommendation", "per_lead"],
        ["ai_evidence", "per_lead"],
        ["ai_review", "per_lead"],
        ["mrt_worklist", "per_lead"],
        ["mrt_dq_health", "per_lead"],
        ["mrt_model_quality", "per_ds"],
        ["gld_pred", "per_ds"],
        ["mv_ops_delivery", "per_ds"],
        ["mv_ops_quality", "per_ds"],
        ["mrt_dq_health", "per_ds"],
        ["dq_column_profile", "per_ds"],
        ["dq_key_duplicates", "per_ds"],
        ["slv_quarantine", "per_ds"],
      ],
    },
  }, 52);
}

export const DEMO_ACCOUNTS = ALL_ACCOUNTS;
export const DEMO_HERO_MAP = ACCOUNT_MAP;
export const DEMO_EVIDENCE_FOR = evidenceFor;
export const DEMO_REVIEW_STATS = reviewStats;
export { AS_OF_DATE, CATALOG };
