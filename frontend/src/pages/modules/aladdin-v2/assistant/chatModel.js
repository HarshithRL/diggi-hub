// Mock assistant for the cost module. UI only: no network calls.
// A "plan" is an ordered list of { at, event } where `at` is milliseconds from the start.
// runMockStream() schedules the plan and returns a cancel function, so the UI can stop a reply.

const DEFAULT_TIMERS = {
  setTimeout: (fn, ms) => globalThis.setTimeout(fn, ms),
  clearTimeout: (handle) => globalThis.clearTimeout(handle),
};

const SCENARIOS = {
  occupation: {
    id: "occupation",
    steps: [
      "Reading the cockpit for Delfzijl",
      "Pulling occupation variance by period",
      "Checking the 3σ limits",
    ],
    answer:
      "December's **occupation variance** is **€423.1k**, against a mean of €12k over the earlier periods.\n\n" +
      "What stands out:\n\n" +
      "- It is the only point above 3σ this year. The limit is €155k.\n" +
      "- October was also high at €141.9k.\n" +
      "- The other months sit inside the limits.\n\n" +
      "Ask which cost centres drive it and I will break it down.",
    table: {
      head: ["Period", "Occupation", "Mean, earlier", "Limit (3σ)"],
      rows: [
        ["Dec", "€423.1k", "€12k", "€155k"],
        ["Oct", "€141.9k", "−€7k", "€52k"],
        ["Aug", "€43.0k", "−€12k", "€14k"],
      ],
    },
    sources: [
      { label: "Cockpit · Dec", to: "/aladdin-v2" },
      { label: "Cost blocks · Block 5", to: "/aladdin-v2/blocks" },
    ],
    followUps: ["Which cost centres drive it?", "Compare with KOB (BE)", "Draft a note for finance"],
  },
  centres: {
    id: "centres",
    steps: ["Reading the matrix for December", "Ranking cost centres by occupation", "Checking the workbook tie"],
    answer:
      "Three cost centres make up all of December's occupation variance.\n\n" +
      "- **Plasterboard line** is about 61%.\n" +
      "- **Calcination** is about 22%.\n" +
      "- **Packaging** is the remaining 17%.\n\n" +
      "The three rows add up to €423.1k and tie to the workbook.",
    table: {
      head: ["Cost centre", "Dec occupation", "Share"],
      rows: [
        ["Plasterboard line", "€257.0k", "61%"],
        ["Calcination", "€93.1k", "22%"],
        ["Packaging", "€73.0k", "17%"],
      ],
    },
    sources: [{ label: "Matrix · Dec", to: "/aladdin-v2/matrix" }],
    followUps: ["Show the series", "Open the matrix"],
  },
  scrap: {
    id: "scrap",
    steps: ["Reading SFC waste", "Ranking causes by m²"],
    answer:
      "SFC waste for 2025 is **1.21M m²**, which is 6.16% of gross output.\n\n" +
      "- Boards to sort is the largest cause at 42%.\n" +
      "- Dry and wet waste together make up 52%.\n\n" +
      "Against the workbook, the gap is +339k m², mostly sorting loss.",
    sources: [{ label: "Scrap · Pareto", to: "/aladdin-v2/scrap" }],
    followUps: ["Show scrap for December", "Compare with KOB (BE)"],
  },
  help: {
    id: "help",
    steps: ["Understanding the question"],
    answer:
      "I can answer questions about the **cost cockpit**, **cost blocks**, **matrix** and **scrap** for the plant you have selected.\n\n" +
      "Try one of these:\n\n" +
      "- Why is December's occupation variance so high?\n" +
      "- Which cost centres drive it?\n" +
      "- Where does scrap cost sit?",
    followUps: ["Why is December's occupation variance so high?", "Where does scrap cost sit?"],
  },
  error: {
    id: "error",
    steps: ["Querying Databricks", "Waiting for the warehouse"],
    error: "The warehouse did not answer within 30 seconds. Nothing was lost. Retry when you are ready.",
  },
};

/** Picks the scripted reply for a question. Pure: the same text always gives the same scenario. */
export function pickScenario(text) {
  const q = String(text || "").toLowerCase();
  if (/fail|error|break/.test(q)) return SCENARIOS.error;
  if (/centre|center|drive/.test(q)) return SCENARIOS.centres;
  if (/scrap|waste/.test(q)) return SCENARIOS.scrap;
  if (/occupation|december|variance|why/.test(q)) return SCENARIOS.occupation;
  return SCENARIOS.help;
}

/** Splits text into word-sized chunks. Joined back together they give the original text exactly. */
export function tokenize(text) {
  return String(text).match(/\S+\s*|\s+/g) || [];
}

/**
 * Turns a scenario into the timed events a real stream would send:
 * thinking steps first, then the answer token by token, then tables, sources and follow-ups.
 * Timings are fixed (not random) so the same question always streams the same way.
 */
export function buildPlan(scenario) {
  const plan = [];
  let t = 0;
  scenario.steps.forEach((label, i) => {
    const id = `step-${i + 1}`;
    plan.push({ at: t, event: { type: "step", id, label } });
    t += 650;
    plan.push({ at: t, event: { type: "step-done", id } });
    t += 120;
  });

  if (scenario.error) {
    plan.push({ at: t + 200, event: { type: "error", message: scenario.error } });
    return plan;
  }

  plan.push({ at: t, event: { type: "thought-done", seconds: Math.round(t / 100) / 10 } });
  t += 180;

  tokenize(scenario.answer).forEach((text, i) => {
    plan.push({ at: t, event: { type: "token", text } });
    t += 14 + ((i * 37) % 26);
  });
  t += 120;

  if (scenario.table) plan.push({ at: t, event: { type: "table", table: scenario.table } });
  if (scenario.sources) plan.push({ at: t, event: { type: "sources", items: scenario.sources } });
  if (scenario.followUps) plan.push({ at: t, event: { type: "followups", items: scenario.followUps } });
  plan.push({ at: t, event: { type: "done" } });
  return plan;
}

/** Schedules every event of a plan. Returns cancel(), which drops anything not yet emitted. */
export function runMockStream(plan, emit, timers = DEFAULT_TIMERS) {
  const handles = plan.map(({ at, event }) => timers.setTimeout(() => emit(event), at));
  let stopped = false;
  return function cancel() {
    if (stopped) return;
    stopped = true;
    handles.forEach((h) => timers.clearTimeout(h));
  };
}

/** Splits one line into text parts; **bold** becomes { text, bold: true }. Never returns HTML. */
export function parseInline(line) {
  const parts = [];
  const re = /\*\*(.+?)\*\*/g;
  let last = 0;
  let m;
  while ((m = re.exec(line))) {
    if (m.index > last) parts.push({ text: line.slice(last, m.index) });
    parts.push({ text: m[1], bold: true });
    last = re.lastIndex;
  }
  if (last < line.length) parts.push({ text: line.slice(last) });
  return parts;
}

/**
 * Turns the mock markdown subset (paragraphs, "- " bullets, **bold**) into blocks.
 * Rendered by React text nodes only, so streamed text can never inject markup.
 */
export function parseRichText(text) {
  const blocks = [];
  String(text)
    .split(/\n\s*\n/)
    .forEach((para) => {
      let current = null;
      para.split("\n").forEach((raw) => {
        const line = raw.trim();
        if (!line) return;
        if (line.startsWith("- ")) {
          if (!current || current.type !== "ul") {
            current = { type: "ul", items: [] };
            blocks.push(current);
          }
          current.items.push(parseInline(line.slice(2)));
        } else {
          if (!current || current.type !== "p") {
            current = { type: "p", lines: [] };
            blocks.push(current);
          }
          current.lines.push(parseInline(line));
        }
      });
    });
  return blocks;
}
