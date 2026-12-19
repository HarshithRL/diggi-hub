// Seeded synthetic dataset and scoring helpers for Retail AI (customer retention prototype).
// Pure JS module — no React or DOM dependencies — so it can be unit-tested with `node --test`.

export const AS_OF = "15 Dec 2026";
export const HORIZON_DAYS = 90;
export const MARGIN = 0.28;
export const ME = "Lena Hoffmann";
export const BASE_PATH = "/retail-ai";

export const TYPES = [
  ["National distributor", 8, [900, 3500], ["Distribution", "Handel", "Supply"]],
  ["Regional merchant", 14, [300, 1200], ["Baustoffe", "Merchants", "Materiales"]],
  ["Installer / contractor", 22, [40, 300], ["Bau", "Contractors", "Installations"]],
  ["Prefab / OEM", 8, [200, 900], ["Prefab", "Modular"]],
  ["Retail chain", 4, [1500, 5000], ["Home Centres", "Retail"]],
  ["Large contractor", 10, [300, 1500], ["Construction", "Group"]],
  ["Export agent", 6, [80, 500], ["Export Agents", "Trading"]],
];

const NA = [
  "Nord", "Kessler", "Alpina", "Rhein", "Batimat", "Iberia", "Delta", "Vista", "Hanse", "Polar",
  "Terra", "Mistral", "Orion", "Baltic", "Cobalt", "Lumen", "Granit", "Sierra", "Nova", "Helix",
  "Atlas", "Fjord", "Ridge", "Borealis", "Cascade", "Sunrise", "Quartz", "Ember", "Tundra",
  "Meridian", "Vistula", "Tagus", "Alder", "Birch", "Cedar", "Dune",
];

export const REG = {
  DACH: ["Germany", "Austria", "Switzerland"],
  Benelux: ["Netherlands", "Belgium"],
  France: ["France"],
  Iberia: ["Spain", "Portugal"],
  Nordics: ["Sweden", "Norway", "Denmark"],
  CEE: ["Poland", "Czechia", "Hungary"],
};

export const PLANT = {
  DACH: ["DE-1", "DE-2"],
  Benelux: ["NL-1"],
  France: ["FR-1", "FR-2"],
  Iberia: ["ES-1"],
  Nordics: ["SE-1"],
  CEE: ["PL-1", "PL-2"],
};

export const DIV = ["Interior Systems", "Insulation", "Facade & Cladding", "Roofing & Waterproofing"];
export const MGR = ["Lena Hoffmann", "Marc Dubois", "Sofia Alvarez", "Jonas Weber", "Anna Kowalska", "Erik Lindqvist"];
export const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export const STORY = {
  S1: "Plant outage",
  S2: "Price increase",
  S3: "Defective batch",
  S4: "Account manager left",
  S5: "New competitor",
  S6: "Housing slowdown (trap)",
};

export const SEG = {
  "Service-hit": {
    col: "#d1495b",
    d: "Late deliveries or repeat complaints. Often traced to one plant or one batch.",
    play: "R2 logistics review, R3 quality visit",
    why: "Fix the service failure first; discounts do not help.",
  },
  "Silent erosion": {
    col: "#8c6ec9",
    d: "Order value falling with no complaints and good service. Share of wallet is leaking to another supplier.",
    play: "R1 manager call, R7 cross-sell workshop",
    why: "Needs a conversation, not a service fix. Hardest to see in dashboards.",
  },
  "Price-sensitive": {
    col: "#d98a00",
    d: "Low quote conversion and falling value after a price move.",
    play: "R6 pricing review",
    why: "Check price position before offering anything.",
  },
  "Project-driven": {
    col: "#2f8f9d",
    d: "OEM and contractor accounts where long gaps are normal.",
    play: "Monitor, do not over-flag",
    why: "Long gaps follow the project calendar. Compare to their own pattern.",
  },
  "Loyal core": {
    col: "#2e8b57",
    d: "Stable ordering, low risk.",
    play: "Protect with normal service",
    why: "Do not spend retention effort here.",
  },
  "Watch list": {
    col: "#8a94a3",
    d: "Mild or mixed signals that do not fit another pattern.",
    play: "Review monthly",
    why: "Re-score next cycle.",
  },
};

export const RULE = {
  R1: { n: "Account-manager call within 5 working days", t: "Order value down more than 30%", f: "trend", save: 0.45, own: "Account manager" },
  R2: { n: "Logistics review and delivery-priority check", t: "Late-delivery rate above 15%", f: "late", save: 0.5, own: "Supply chain" },
  R3: { n: "Quality follow-up visit", t: "4+ complaints or returns above 8%", f: "comp", save: 0.4, own: "Quality" },
  R4: { n: "Review payment terms with credit control", t: "Payment delay above 15 days", f: "pay", save: 0.3, own: "Finance" },
  R5: { n: "Re-engagement offer", t: "No order in 90+ days", f: "rec", save: 0.35, own: "Account manager" },
  R6: { n: "Pricing review", t: "Quote conversion below 20%", f: "quote", save: 0.38, own: "Pricing" },
  R7: { n: "Cross-sell workshop", t: "Shrinking product mix", f: "mix", save: 0.28, own: "Marketing" },
};

export const ruleOf = {
  trend: "R1",
  late: "R2",
  comp: "R3",
  ret: "R3",
  pay: "R4",
  rec: "R5",
  quote: "R6",
  mix: "R7",
};

export const SRC = {
  trend: "gold.fact_order_line",
  late: "gold.fact_delivery",
  comp: "gold.fact_ticket",
  ret: "gold.fact_credit_note",
  rec: "gold.fact_order_line",
  quote: "gold.fact_quote",
  pay: "gold.fact_invoice",
  mix: "gold.customer_mix_monthly",
};

export const ROLES = {
  exec: {
    n: "Chief Commercial Officer",
    short: "Chief Commercial Officer",
    home: "command",
    nav: ["assistant", "command", "segments", "agentops", "review", "audit", "data"],
  },
  kam: {
    n: "Key Account Manager",
    short: "Key Account Manager",
    home: "worklist",
    nav: ["assistant", "worklist", "c360", "segments", "playbooks"],
  },
  lead: {
    n: "Retention Lead",
    short: "Retention Lead",
    home: "review",
    nav: ["assistant", "review", "worklist", "c360", "segments", "agentops", "playbooks", "audit", "data"],
  },
  ds: {
    n: "Data Scientist / Model owner",
    short: "Data Scientist",
    home: "model",
    nav: ["assistant", "model", "data", "agentops", "audit", "segments"],
  },
};

export const PAGE_META = {
  assistant: { id: "assistant", label: "Assistant", path: `${BASE_PATH}/assistant`, desc: "Full-page Retail AI retention assistant with history and artifacts." },
  command: { id: "command", label: "Command center", path: `${BASE_PATH}/command`, desc: "Portfolio churn exposure, trends, and top priority accounts." },
  segments: { id: "segments", label: "Customer segments", path: `${BASE_PATH}/segments`, desc: "Risk × revenue distribution grouped by behaviour, type, or tier." },
  worklist: { id: "worklist", label: "Worklist", path: `${BASE_PATH}/worklist`, desc: "Ranked retention queue ordered by expected margin to save." },
  c360: { id: "c360", label: "Customer 360", path: `${BASE_PATH}/c360`, desc: "Account score drivers, evidence-linked brief, playbook, and timeline." },
  agentops: { id: "agentops", label: "AI operations", path: `${BASE_PATH}/agentops`, desc: "Fixed 7-step retention workflow, guardrails, and run history." },
  review: { id: "review", label: "Review queue", path: `${BASE_PATH}/review`, desc: "Human approval gate for AI-proposed actions and engagement drafts." },
  playbooks: { id: "playbooks", label: "Playbooks", path: `${BASE_PATH}/playbooks`, desc: "Approved retention action menu (R1–R7) and live triggers." },
  model: { id: "model", label: "Model lab", path: `${BASE_PATH}/model`, desc: "Global threshold control, baseline comparison, calibration, and truth check." },
  data: { id: "data", label: "Data & lineage", path: `${BASE_PATH}/data`, desc: "Data quality, source inventory, quarantine, metric views, and end-to-end semantic lineage." },
  audit: { id: "audit", label: "Governance & audit", path: `${BASE_PATH}/audit`, desc: "Every AI and human step logged with active guardrails." },
};

export const AGENT_STAGES = [
  {
    name: "Risk Intelligence",
    kind: "Tool",
    desc: "Scores all accounts with the churn model, computes SHAP drivers and ranks by expected margin to save.",
    reads: "gold.customer_features_90d, model @prod",
    produces: "Score, band, drivers",
    guardrail: "No LLM: a model call is deterministic and cheap",
    time: "1.2 s · 2,400 rows",
  },
  {
    name: "Customer Investigation",
    kind: "LLM agent A",
    desc: "Reads orders, deliveries, tickets and CRM notes for the top N accounts and writes numbered evidence items.",
    reads: "Genie / SQL tools over gold tables",
    produces: "Evidence JSON (E1…En)",
    guardrail: "Read-only tools, row limits, no free web access",
    time: "9 s · N calls",
  },
  {
    name: "Commercial Intelligence",
    kind: "LLM agent + tools",
    desc: "Adds price position, share-of-wallet trend, product-mix shrinkage and market index context.",
    reads: "gold.fact_quote, ext_market_index",
    produces: "Commercial facts as evidence",
    guardrail: "Market-wide falls tagged so trap cases are not over-flagged",
    time: "6 s",
  },
  {
    name: "Retention Strategy",
    kind: "LLM agent B",
    desc: "Picks actions from the approved playbook, ranks by expected value, cites rule and evidence IDs. Then a grounding check removes unsupported claims.",
    reads: "Playbook R1–R7, evidence store",
    produces: "Proposal with cited claims",
    guardrail: "Closed action menu; ungrounded claims dropped",
    time: "11 s",
  },
  {
    name: "Human review",
    kind: "Approval gate",
    desc: "Retention lead approves, edits or rejects with a reason. High-value or low-evidence cases escalate to a senior reviewer.",
    reads: "Review queue (this app)",
    produces: "Decision + audit entry",
    guardrail: "Nothing is sent without approval",
    time: "Human time",
  },
  {
    name: "Account Engagement",
    kind: "LLM agent C",
    desc: "Drafts a call brief or email from approved actions only. Draft only, never sent from the module.",
    reads: "Approved actions",
    produces: "Draft message",
    guardrail: "No send tool in the demo",
    time: "5 s",
  },
  {
    name: "Retention Monitoring",
    kind: "Scheduled job (vision)",
    desc: "Logs outcomes, checks drift and feeds back which actions worked. Shown as the roadmap, needs weeks of outcomes.",
    reads: "Outcome table, MLflow monitoring",
    produces: "Outcome + drift report",
    guardrail: "Planned, not built for the event",
    time: "Weekly",
  },
];

export function segOf(c) {
  if (c.late > 0.2 || c.comp >= 4) return "Service-hit";
  if (c.quote < 0.3 && c.trend < -0.15) return "Price-sensitive";
  if (c.trend < -0.22 && c.comp <= 1 && c.late < 0.12) return "Silent erosion";
  if ((c.type === "Prefab / OEM" || c.type === "Large contractor") && c.p < 0.5 && c.rec > 45) return "Project-driven";
  if (c.p < 0.2) return "Loyal core";
  return "Watch list";
}

export function generateCustomers(seed = 11) {
  let s = seed;
  const rnd = () => {
    s = (s * 1664525 + 1013904223) % 4294967296;
    return s / 4294967296;
  };
  const pick = (a) => a[Math.floor(rnd() * a.length)];

  const names = new Set();
  const customers = [];
  const shuf = NA.map((n) => [rnd(), n])
    .sort((a, b) => a[0] - b[0])
    .map((x) => x[1]);
  let idx = 0;

  TYPES.forEach((t) => {
    for (let k = 0; k < t[1]; k++) {
      const r = pick(Object.keys(REG));
      let region = r;
      const story = (() => {
        const x = rnd();
        return x < 0.14 ? "S1" : x < 0.26 ? "S2" : x < 0.36 ? "S3" : x < 0.44 ? "S4" : x < 0.54 ? "S5" : x < 0.68 ? "S6" : null;
      })();
      if (story === "S1") region = pick(["DACH", "Benelux"]);
      if (story === "S5") region = pick(["Iberia", "CEE"]);
      if (story === "S6") region = "CEE";

      let name;
      do {
        name = `${shuf[idx % shuf.length]} ${pick(t[3])}`;
        if (names.has(name)) name += " II";
      } while (names.has(name));
      names.add(name);

      const rev = Math.round(t[2][0] + rnd() * (t[2][1] - t[2][0]));
      let trend = -(rnd() * 0.14) + 0.05;
      let late = rnd() * 0.09;
      let comp = Math.floor(rnd() * 2.4);
      let ret = rnd() * 0.03;
      let rec = Math.round(8 + rnd() * 48);
      let quote = 0.4 + rnd() * 0.4;
      const pay = Math.floor(rnd() * 8);
      let mix = Math.round(5 + rnd() * 7);
      const plant = pick(PLANT[region]);
      let div = pick(DIV);

      if (story === "S1") {
        late += 0.17 + rnd() * 0.2;
        trend -= 0.12 + rnd() * 0.2;
      }
      if (story === "S2") {
        quote -= 0.28;
        trend -= 0.18 + rnd() * 0.2;
        div = "Insulation";
        mix -= 2;
      }
      if (story === "S3") {
        comp += 3 + Math.floor(rnd() * 4);
        ret += 0.06 + rnd() * 0.06;
        trend -= 0.08 + rnd() * 0.15;
      }
      if (story === "S4") {
        rec += 40 + Math.round(rnd() * 60);
        trend -= 0.1 + rnd() * 0.2;
      }
      if (story === "S5") {
        trend -= 0.24 + rnd() * 0.24;
        mix -= 2;
      }
      if (story === "S6") {
        trend -= 0.14 + rnd() * 0.1;
      }

      const z =
        -2.1 +
        3.2 * -trend +
        5 * late +
        0.25 * comp +
        6 * ret +
        0.014 * rec -
        1.5 * quote +
        0.04 * pay -
        0.08 * mix +
        (rnd() - 0.5) * 0.9;
      const p = 1 / (1 + Math.exp(-z));
      const churned = rnd() < (story === "S6" ? p * 0.3 : p) ? 1 : 0;
      const pb = Math.max(0, Math.min(1, 0.45 * (rec / 110) + 0.55 * Math.max(0, -trend) + (rnd() - 0.5) * 0.35));
      const series = MONTHS.map((m, i) => {
        let v = (rev / 12) * (0.88 + rnd() * 0.24);
        if (i >= 9) v *= 1 + trend;
        else if (i === 8) v *= 1 + trend * 0.4;
        return Math.max((rev / 12) * 0.05, v);
      });

      customers.push({
        id: `C-${1001 + customers.length}`,
        name,
        type: t[0],
        region,
        country: pick(REG[region]),
        plant,
        div,
        story,
        mgr: story === "S4" ? "Jonas Weber (left)" : MGR[customers.length % 3 === 0 ? 0 : customers.length % 6],
        rev,
        trend: Math.max(-0.85, trend),
        late: Math.min(0.7, late),
        comp,
        ret: Math.min(0.3, ret),
        rec,
        quote: Math.max(0.05, quote),
        pay,
        mix: Math.max(2, mix),
        p,
        pb,
        churned,
        missing: rnd() < 0.1,
        series,
      });
      idx += 1;
    }
  });

  customers.forEach((c) => {
    c.tier = c.rev >= 2500 ? "Strategic" : c.rev >= 900 ? "Key" : c.rev >= 250 ? "Core" : "Tail";
    c.seg = segOf(c);
  });

  return customers;
}

export const CUSTOMERS = generateCustomers(11);

export const pct = (x) => `${Math.round(x * 100)}%`;
export const fm = (k) => (k >= 1000 ? `€${(k / 1000).toFixed(1)}M` : `€${Math.round(k)}k`);
export const bandOf = (p, t) => (p >= t ? "High" : p >= t * 0.5 ? "Medium" : "Low");
export const priority = (c) => c.p * c.rev * MARGIN * 0.45;
export const atRisk = (c) => c.p * c.rev;

export function drivers(c) {
  const rows = [
    ["trend", "Order value trend (90d vs 12m)", 3.2 * -c.trend, `${c.trend >= 0 ? "+" : ""}${pct(c.trend)}`],
    ["late", "Late-delivery rate", 5 * c.late, `${pct(c.late)} of deliveries`],
    ["comp", "Complaints (90d)", 0.25 * c.comp, `${c.comp} tickets`],
    ["ret", "Return rate", 6 * c.ret, pct(c.ret)],
    ["rec", "Days since last order", 0.014 * c.rec, `${c.rec} d`],
    ["quote", "Quote-to-order conversion", -1.5 * c.quote, pct(c.quote)],
    ["pay", "Payment delay", 0.04 * c.pay, `${c.pay} d`],
    ["mix", "Product-line breadth", -0.08 * c.mix, `${c.mix} lines`],
  ];
  return rows
    .map((x) => ({ f: x[0], name: x[1], v: x[2], val: x[3] }))
    .sort((a, b) => Math.abs(b.v) - Math.abs(a.v));
}

export function evidence(c) {
  const up = drivers(c)
    .filter((x) => x.v > 0.12)
    .slice(0, 4);
  const ev = up.map((x, i) => {
    const suffix =
      x.f === "trend"
        ? " (90d vs 12-month average)"
        : x.f === "late"
          ? ` in the last 90 days, mostly shipped from Plant ${c.plant}`
          : "";
    return {
      id: `E${i + 1}`,
      f: x.f,
      t: `${x.name}: ${x.val}${suffix}`,
      src: `${SRC[x.f]} · as-of 15 Dec`,
      v: x.v,
    };
  });
  if (c.story === "S4") {
    ev.push({
      id: `E${ev.length + 1}`,
      f: "crm",
      t: `CRM: no logged contact for ${c.rec + 14} days; account manager left the company`,
      src: "gold.fact_crm_contact",
      v: 0.3,
    });
  }
  return ev;
}

export function dropped(c) {
  if (c.story === "S5") return "“A competitor has opened a depot nearby.”";
  if (c.story === "S2") return "“The customer is unhappy about our pricing.”";
  return "“The customer is evaluating other suppliers.”";
}

export function timelineFor(c) {
  const evts = [];
  if (c.late > 0.12) {
    evts.push([5, `Late delivery shipped from Plant ${c.plant} (one of ${Math.round(c.late * 26)} in 90d)`]);
  }
  if (c.comp >= 2) {
    evts.push([12, `Complaint ticket #${4400 + c.comp} opened`]);
  }
  if (c.story === "S1") {
    evts.push([38, `Plant ${c.plant} outage, backlog on this product family`]);
  }
  if (c.story === "S2") {
    evts.push([49, "Price increase announced on Insulation"]);
  }
  if (c.story === "S3") {
    evts.push([27, "Defective batch notified, credit note raised"]);
  }
  if (c.story === "S4") {
    evts.push([c.rec + 14, "Last CRM contact; account manager left"]);
  }
  evts.push([c.rec, "Last order placed"]);
  return evts.sort((a, b) => a[0] - b[0]);
}

export function metrics(customers, t, key = "p") {
  let tp = 0;
  let fp = 0;
  let fn = 0;
  let tn = 0;
  customers.forEach((c) => {
    const pr = c[key] >= t;
    if (pr && c.churned) tp += 1;
    else if (pr) fp += 1;
    else if (c.churned) fn += 1;
    else tn += 1;
  });
  return {
    tp,
    fp,
    fn,
    tn,
    prec: tp / (tp + fp || 1),
    rec: tp / (tp + fn || 1),
    flag: tp + fp,
    f1: (2 * tp) / (2 * tp + fp + fn || 1),
  };
}

export function baseThr(customers, t) {
  const n = metrics(customers, t).flag;
  const sorted = [...customers].sort((a, b) => b.pb - a.pb);
  return sorted[Math.max(0, n - 1)] ? sorted[Math.max(0, n - 1)].pb : 1;
}

export function netValue(customers, t, costC, saveR) {
  return customers.reduce((acc, c) => acc + (c.p >= t ? (c.churned ? c.rev * MARGIN * saveR : 0) - costC : 0), 0);
}

export function optimalThreshold(customers, costC, saveR) {
  let best = { t: 0.05, v: -1e9 };
  for (let t = 0.05; t <= 0.9; t += 0.01) {
    const v = netValue(customers, t, costC, saveR);
    if (v > best.v) best = { t: Number(t.toFixed(2)), v };
  }
  return best;
}

export function buildProposalFor(c, id, top5Set) {
  const ev = evidence(c);
  const rs = [];
  drivers(c)
    .filter((x) => x.v > 0.12)
    .forEach((x) => {
      const r = ruleOf[x.f];
      if (!rs.includes(r) && rs.length < 2) rs.push(r);
    });
  if (!rs.length) rs.push("R1");
  const acts = rs.map((r) => {
    const e = ev.filter((x) => ruleOf[x.f] === r).map((x) => x.id);
    return { rule: r, ev: e.length ? e : ["E1"], ev$: atRisk(c) * MARGIN * RULE[r].save };
  });
  return {
    id,
    cid: c.id,
    acts,
    text: acts.map((a) => RULE[a.rule].n).join("; then "),
    status: "pending",
    claims: ev.length + 3,
    drop: dropped(c),
    escalate: top5Set.has(c.id) || c.missing,
    reason: "",
    edited: false,
  };
}

export function buildProposals(customers, n, oldProposals = []) {
  const top = [...customers].sort((a, b) => priority(b) - priority(a)).slice(0, n);
  const top5 = new Set(
    [...customers]
      .sort((a, b) => b.rev - a.rev)
      .slice(0, 5)
      .map((c) => c.id),
  );
  return top.map((c, i) => {
    const prev = oldProposals.find((o) => o.cid === c.id);
    if (prev && prev.status !== "pending") return prev;
    return buildProposalFor(c, `P-${100 + i}`, top5);
  });
}

export function buildTables(proposalCount, logCount) {
  return {
    "gold.customer_risk_score": ["Gold", "2,400", "15 Dec 05:40", "pass", "customer_id, as_of, churn_prob, band, value_at_risk, model_version"],
    "gold.customer_shap": ["Gold", "19,200", "15 Dec 05:40", "pass", "customer_id, feature, shap_value"],
    "gold.evidence_items": ["Gold", "9,830", "15 Dec 05:52", "pass", "evidence_id, customer_id, text, source_table, source_key"],
    "gold.fact_order_line": ["Silver→Gold", "150,412", "15 Dec 04:10", "pass", "order_id, customer_id, sku, plant, net_value, order_date"],
    "gold.fact_delivery": ["Silver→Gold", "61,230", "15 Dec 04:10", "warn", "delivery_id, order_id, plant, promised, delivered, late_flag"],
    "gold.fact_ticket": ["Silver→Gold", "7,410", "15 Dec 04:12", "pass", "ticket_id, customer_id, type, batch, opened"],
    "gold.fact_crm_contact": ["Silver→Gold", "22,880", "14 Dec 22:00", "pass", "contact_id, customer_id, manager, date"],
    "gold.retention_proposals": ["App (Lakebase)", String(proposalCount), "live", "pass", "proposal_id, customer_id, rules, evidence_ids, status"],
    "gold.audit_log": ["App (Lakebase)", String(logCount), "live", "pass", "ts, actor, action, ref"],
  };
}

export const INITIAL_LOG = [
  ["14 Dec 06:00", "Orchestrator", "Run RUN-0412 completed: 14 proposals sent to review"],
  ["12 Dec 15:40", "Model owner", "Model v7 promoted to @prod after backtest"],
  ["10 Dec 09:12", "Rules", "Playbook R5 threshold reviewed and kept at 90 days"],
];

export const INITIAL_RUNS = [{ id: "RUN-0412", t: "14 Dec 06:00", n: 14, props: 14, drop: 11, ms: "41 s" }];
export const INITIAL_RULES_ENABLED = { R1: true, R2: true, R3: true, R4: true, R5: true, R6: true, R7: true };
