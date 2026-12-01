// Dummy data for the Assistant mock page. Values come from the "Cost assistant chat" design.
// Replace this file (or the store that reads it) when a real API arrives; the chat components do not change.

export const DEFAULT_CHAT_ID = "week47";
export const NEW_CHAT_ID = "new";

export const SEND_DELAY_MS = 700; // one thought step every 700 ms, as in the design
export const COPY_RESET_MS = 1800;

export const PROJECTS = [
  { id: "p1", name: "Plant A loss review" },
  { id: "p2", name: "Scrap reduction" },
  { id: "p3", name: "Raw-material variance" },
];

// `group` places a chat in Recents ("Today", "Yesterday", "Previous 7 days"). No group means project-only.
export const CHAT_META = {
  week47: { id: "week47", title: "Week 47 loss drivers", projectId: "p1", group: "Today" },
  line2: { id: "line2", title: "Line 2 availability", projectId: "p1", group: "Previous 7 days" },
  oven: { id: "oven", title: "W45 oven fault follow-up", projectId: "p1" },
  savings: { id: "savings", title: "Savings A, B and C options", projectId: "p2", group: "Yesterday" },
  first: { id: "first", title: "Which scrap project first", projectId: "p2" },
  supplier: { id: "supplier", title: "W41 supplier change", projectId: "p3", group: "Previous 7 days" },
  valuation: { id: "valuation", title: "How downtime is valued", group: "Today" },
  filters: { id: "filters", title: "Week view filters", group: "Yesterday" },
  annual: { id: "annual", title: "Annualised loss figure", group: "Previous 7 days" },
};

export const RECENT_GROUPS = ["Today", "Yesterday", "Previous 7 days"];

export const ARTIFACTS = {
  summary: {
    id: "summary",
    kind: "table",
    kindLabel: "Table",
    title: "W47 loss summary",
    data: {
      columns: ["Loss type", "Week 47", "Share", "vs 4-wk avg"],
      rows: [
        ["Downtime", "€98.0k", "50.7%", "+0.6%"],
        ["Scrap", "€87.4k", "45.2%", "−7.2%"],
        ["Raw-material variance", "€7.9k", "4.1%", "not shown"],
        ["Total", "€193.3k", "100%", "−3.5%"],
      ],
      totalRow: true,
      text: "Downtime €98.0k; Scrap €87.4k; Raw-material variance €7.9k; Total €193.3k (demo data)",
    },
  },
  chart: {
    id: "chart",
    kind: "chart",
    kindLabel: "Chart",
    title: "Weekly losses, W40–W47",
    data: {
      axisMax: 250,
      note: "W41 supplier change · W43 new stacker program · W45 oven fault",
      // Values in € thousands. Stack order from top: raw material, scrap, downtime.
      series: [
        { week: "W40", downtime: 85, scrap: 80, raw: 4 },
        { week: "W41", downtime: 77, scrap: 91, raw: 8 },
        { week: "W42", downtime: 95, scrap: 82, raw: 8 },
        { week: "W43", downtime: 68, scrap: 90, raw: 8 },
        { week: "W44", downtime: 84, scrap: 92, raw: 8 },
        { week: "W45", downtime: 130, scrap: 89, raw: 8 },
        { week: "W46", downtime: 106, scrap: 98, raw: 8 },
        { week: "W47", downtime: 98, scrap: 87, raw: 8, label: "€193k" },
      ],
      text: "Weekly losses, W40–W47 (demo data)",
    },
  },
  query: {
    id: "query",
    kind: "query",
    kindLabel: "SQL",
    title: "Weekly losses query",
    data: {
      sql: [
        "SELECT week, loss_type,",
        "       SUM(loss_eur) AS loss_eur",
        "FROM sample.cost.weekly_losses",
        "WHERE product_line = 'A'",
        "  AND plant = 'A'",
        "  AND week BETWEEN 40 AND 47",
        "GROUP BY week, loss_type",
        "ORDER BY week, loss_type;",
      ].join("\n"),
      note: "Example only. The table name is a placeholder.",
      text: "SELECT week, loss_type, SUM(loss_eur) AS loss_eur FROM sample.cost.weekly_losses WHERE product_line = 'A' AND plant = 'A' AND week BETWEEN 40 AND 47 GROUP BY week, loss_type ORDER BY week, loss_type;",
    },
  },
  brief: {
    id: "brief",
    kind: "doc",
    kindLabel: "Document",
    title: "Week 47 loss brief",
    data: {
      heading: "Week 47 loss brief",
      meta: "Product line A · Plant A · 16–22 Nov 2026",
      warning: "Draft from demo data. Check against the live cockpit before sending.",
      blocks: [
        { p: "Total loss was €193.3k, 3.5% below the 4-week average of €200.3k." },
        {
          ul: [
            "Downtime: €98.0k, up 0.6%. The largest share.",
            "Scrap: €87.4k, down 7.2%. Scrap rate 6.8% of gross m².",
            "Raw-material variance: €7.9k.",
          ],
        },
        { p: "To watch: Line 2 availability was 73.3% over the last 4 weeks." },
      ],
      text: "Week 47 loss brief (demo data): total loss €193.3k, 3.5% below the 4-week average of €200.3k.",
    },
  },
  rules: {
    id: "rules",
    kind: "doc",
    kindLabel: "Document",
    title: "How losses are valued",
    data: {
      heading: "How losses are valued",
      blocks: [
        { p: "**Downtime:** lost contribution per line-hour." },
        { p: "**Scrap:** material plus conversion cost, net of recycled trim." },
      ],
      text: "Downtime: lost contribution per line-hour. Scrap: material plus conversion cost, net of recycled trim.",
    },
  },
};

// Artifacts listed for each chat, in panel order.
export const CHAT_ARTIFACT_IDS = {
  week47: ["summary", "chart", "query", "brief"],
  valuation: ["rules"],
};

// Turns that exist at start. Each `steps` entry is [title, detail].
export const INITIAL_THREADS = {
  week47: [
    {
      id: "a",
      ask: "What drove the loss in week 47?",
      secs: "6 s",
      openByDefault: true,
      artifactIds: ["chart", "summary", "query"],
      steps: [
        ["Read the cockpit filters", "Product line A, Plant A, week 47"],
        ["Tried the live cockpit", "The request failed (504), so I used the demo data"],
        ["Looked up losses by type", "Downtime, scrap and raw-material variance"],
        ["Compared week 47 with the 4-week average", "Scrap moved the most"],
        ["Made a chart, a table and the query", "Added to Artifacts"],
      ],
      paragraphs: [
        "Downtime was the largest loss in week 47: €98.0k of €193.3k (50.7%). Scrap added €87.4k and raw-material variance €7.9k.",
        "The total was 3.5% below the 4-week average of €200.3k, mainly because scrap fell 7.2% while downtime was nearly flat (+0.6%). Line 2 availability over the last 4 weeks was 73.3%.",
      ],
    },
    {
      id: "b",
      ask: "Draft a short brief I can send to the plant manager.",
      secs: "4 s",
      openByDefault: false,
      artifactIds: ["brief"],
      steps: [
        ["Reused the week 47 figures", "Same filters as the answer above"],
        ["Wrote the brief", "Headline, three loss types and one item to watch"],
        ["Marked it as a draft", "The figures are demo data"],
      ],
      paragraphs: [
        "I drafted a short brief from the same figures. It is marked as demo data, so check the numbers against the live cockpit before you send it.",
      ],
    },
  ],
  valuation: [
    {
      id: "c",
      ask: "How is downtime turned into euros?",
      secs: "2 s",
      openByDefault: true,
      artifactIds: ["rules"],
      steps: [
        ["Read the definitions on the cockpit", "Weekly losses section"],
        ["Wrote a short explanation", "No rate is shown, so none is quoted"],
      ],
      paragraphs: [
        "Downtime is valued at the contribution lost for each hour a line is stopped. Scrap is valued differently: material plus conversion cost, net of recycled trim.",
        "The cockpit does not show the rate per line-hour, so I have not given a number for it.",
      ],
    },
  ],
};

export const NEW_CHAT_SUBTITLE = "Product line A · Plant A · Week 47";

export const NEW_CHAT_SUGGESTIONS = [
  "What drove the loss in week 47?",
  "What are the A, B and C savings opportunities for scrap?",
  "Which scrap project should we do first?",
  "Which cost centres drive it?",
];

export const CHAT_SUGGESTIONS = {
  week47: ["Why was downtime high in W45?", "Which cost centres drive it?"],
};

// Used when the user sends a message: a plain placeholder run, because live answers are not connected.
export const SENT_STEPS = [
  ["Read the cockpit filters", "Product line A, Plant A, week 47"],
  ["Checked the demo data", "No live answer is connected in this mock"],
  ["Wrote a reply", "Sample text only"],
];

export const SENT_REPLY =
  "This is a mock reply. Live answers are not connected yet, so there are no figures to check. Your question has been saved to this chat.";

export const COMPOSER = {
  placeholder: "Ask about costs, downtime or scrap",
  scope: "Scope: Cockpit",
  disclaimer: "Check figures against the live cockpit before you share them.",
  noProjectLabel: "No project",
  addToProjectLabel: "Add to a project",
};

export const DEMO_LABEL = "Demo data";
