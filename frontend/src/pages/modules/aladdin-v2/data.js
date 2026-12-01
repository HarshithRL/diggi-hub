/** Dummy figures from the Athy Aladdin V2 wireframe — keep values as given. */

export const CONTEXT = {
  division: "Fiber Cement",
  plantAthy: "Athy (IE)",
  plantKob: "KOB (BE)",
  week: "Week 47 · 16–22 Nov 2026",
  weekShort: "W47",
  period4wk: "Last 4 weeks · W44–W47",
  period26wk: "26 weeks · W22–W47",
  sourceCockpit: "MDP refreshed 23 Nov 06:00 · SAP PP + OE app",
  sourceDowntime: "OE app (HM) + SAP PP",
  sourceScrap: "SAP PP order confirmations + goods movements",
  sourceMatrix: "€ thousands · cost sizing by cost centre",
  sourceBlocks: 'FY Apr 2025 – Mar 2026 · k€ · source: CD KOB Cost Model, sheet "Blocks"',
};

export const COCKPIT = {
  kpis: [
    {
      label: "Total loss · W47",
      value: "€193.3k",
      delta: "−3.5% vs 4-wk avg (€200.3k)",
      deltaTone: "down",
      sub: "Downtime + scrap + material variance",
    },
    {
      label: "Downtime",
      value: "€98.0k",
      delta: "+0.6% vs 4-wk avg",
      deltaTone: "up",
      sub: "HM2 availability 73.3% (4 wk)",
      series: "downtime",
    },
    {
      label: "Scrap",
      value: "€87.4k",
      delta: "−7.2% vs 4-wk avg",
      deltaTone: "down",
      sub: "Scrap rate 6.8% of gross m²",
      series: "scrap",
    },
    {
      label: "Raw-material variance",
      value: "€7.9k",
      delta: "+56% vs pre-W41 baseline",
      deltaTone: "up",
      sub: "Cellulose overuse since W41",
      series: "material",
    },
    {
      label: "Annualised loss",
      value: "€9.4M",
      delta: "28.5% of conversion cost",
      deltaTone: "mute",
      sub: "Plant conversion cost €33.0M / yr",
    },
  ],
  downtime: [
    66194, 55134, 85014, 88316, 62336, 84699, 87425, 64001, 68771, 69384, 79293, 88104, 76194, 117658,
    112013, 59529, 72177, 75202, 84771, 78256, 95191, 68223, 84346, 130252, 106669, 97974,
  ],
  scrap: [
    92879, 100203, 88776, 99611, 100537, 90152, 90784, 98336, 96404, 90580, 90574, 89819, 95112, 77567,
    76992, 97177, 99120, 94635, 82979, 92977, 84277, 94609, 93376, 90130, 98870, 87436,
  ],
  material: [
    4880, 5166, 5595, 4611, 5091, 5545, 4433, 5571, 4470, 5490, 5382, 5275, 5374, 5039, 4746, 5097, 5431,
    5402, 3626, 8605, 7846, 9758, 9069, 8113, 7784, 7891,
  ],
  markers: {
    41: "W41 · cellulose supplier change",
    43: "W43 · new HM1 stacker program",
    45: "W45 · paint-line oven fault",
  },
  alerts: [
    {
      sev: "High · open",
      tone: "high",
      eur: "€91.1k / 4 wk",
      title: "HM2 vacuum pump failures rising",
      body: "8 stops a week in W45–W46 vs 2.2 normal; 31 h lost in W46 alone. Still elevated in W47 (4 stops, 16 h). ≈ €0.9M a year above normal.",
      owner: "Owner: Maintenance · HM2",
    },
    {
      sev: "High · open",
      tone: "high",
      eur: "€53k since W41",
      title: "Tectiva delamination 3× normal",
      body: "3.0% of gross output vs 1.0% (limit 1.24%) for 7 weeks. Started the same week cellulose use rose 6% over standard.",
      owner: "Owner: Quality + Purchasing",
    },
    {
      sev: "Watch",
      tone: "watch",
      eur: "32 jams / wk",
      title: "HM1 stacker jams after W43 program change",
      body: "Minor stops up from 18 to 32 a week in W43–W46. W47 back to 15: confirm the fix holds.",
      owner: "Owner: Production · HM1",
    },
    {
      sev: "Resolved",
      tone: "ok",
      eur: "€56.3k",
      title: "Paint-line oven fault (W45–W46)",
      body: "€10.7k downtime plus €45.7k coating scrap on Cedral. Normal again in W47.",
      owner: "Closed by: Coating team",
    },
  ],
  top: [
    {
      rank: "1",
      name: "Vacuum box / pump failure",
      type: "Breakdown",
      where: "HM2, HM1",
      eur: "€117.8k",
      pct: 100,
      series: "downtime",
      trend: "▲ rising",
      trendTone: "up",
    },
    {
      rank: "2",
      name: "Edge trim (forming)",
      type: "Scrap",
      where: "HM1, HM2",
      eur: "€78.2k",
      pct: 66,
      series: "scrap",
      trend: "▼ improving",
      trendTone: "down",
    },
    {
      rank: "3",
      name: "Paint / coating defect",
      type: "Scrap",
      where: "PL1",
      eur: "€70.3k",
      pct: 60,
      series: "scrap",
      trend: "● resolved",
      trendTone: "down",
    },
    {
      rank: "4",
      name: "Product changeover",
      type: "Changeover",
      where: "All lines",
      eur: "€63.0k",
      pct: 53,
      series: "downtime",
      trend: "— stable",
      trendTone: "mute",
    },
    {
      rank: "5",
      name: "Cracks after autoclave",
      type: "Scrap",
      where: "AC1",
      eur: "€60.4k",
      pct: 51,
      series: "scrap",
      trend: "— stable",
      trendTone: "mute",
    },
  ],
  starters: [
    "What did HM2 vacuum failures cost this quarter?",
    "Draft the weekly CD summary",
    "Which cost centre is furthest from target?",
  ],
};

export const DOWNTIME = {
  lines: [
    { id: "HM2", desc: "Hatschek 2", avail: 73.3, h: 164, eur: "€177.5k", n: 165, rate: "€1,080" },
    { id: "HM1", desc: "Hatschek 1", avail: 81.4, h: 115, eur: "€132.1k", n: 192, rate: "€1,150" },
    { id: "PL1", desc: "Paint line", avail: 82.9, h: 66, eur: "€47.1k", n: 42, rate: "€720" },
    { id: "PK1", desc: "Packing", avail: 88.1, h: 46, eur: "€11.9k", n: 23, rate: "€260" },
    { id: "FL1", desc: "Finishing", avail: 90.6, h: 36, eur: "€23.0k", n: 42, rate: "€640" },
    { id: "AC1", desc: "Autoclaves", avail: 91.8, h: 53, eur: "€27.6k", n: 27, rate: "€520" },
  ],
  pareto: [
    { name: "Vacuum box / pump failure", eur: "€117.8k", pct: 100, cum: "28%" },
    { name: "Product changeover", eur: "€63.0k", pct: 53, cum: "43%" },
    { name: "Felt change / felt wash", eur: "€53.1k", pct: 45, cum: "56%" },
    { name: "Sieve cylinder blockage", eur: "€45.9k", pct: 39, cum: "67%" },
    { name: "Stacker / transfer jam", eur: "€42.4k", pct: 36, cum: "77%" },
    { name: "Planned maintenance", eur: "€36.2k", pct: 31, cum: "86%", muted: true },
    { name: "Electrical / PLC fault", eur: "€18.2k", pct: 15, cum: "90%" },
    { name: "Coating gun / oven fault", eur: "€14.0k", pct: 12, cum: "93%" },
  ],
  vacuumHours: [
    0.6, 4.1, 11.2, 0, 0, 0.4, 16.4, 0, 10.9, 4.2, 7.5, 0, 4.9, 12.2, 1.0, 11.9, 3.5, 2.0, 9.9, 10.5, 9.6,
    4.2, 12.3, 25.5, 30.7, 15.8,
  ],
  vacuumStops: [1, 2, 3, 0, 0, 1, 4, 0, 4, 3, 3, 0, 1, 5, 1, 7, 3, 2, 3, 5, 2, 1, 4, 8, 8, 4],
  vacuumMeta: {
    normal: "5.0 h / wk",
    stops: "Stops / week (W45–46)",
    stopsVs: "vs 2.2",
    mttr: "3.5 h",
    mttrVs: "vs 2.3 h",
    cost4wk: "€91.1k",
    excess: "≈ €0.9M / yr excess",
    threshold: 15.3,
  },
  events: [
    {
      id: "DT102699",
      ts: "22 Nov 00:28",
      line: "HM2",
      reason: "Vacuum box / pump failure",
      shift: "C",
      min: "397",
      eur: "7,148",
      src: "OE_APP",
    },
    {
      id: "DT102700",
      ts: "22 Nov 02:06",
      line: "HM2",
      reason: "Vacuum box / pump failure",
      shift: "C",
      min: "278",
      eur: "4,999",
      src: "OE_APP",
    },
    {
      id: "DT102693",
      ts: "22 Nov 08:49",
      line: "HM1",
      reason: "Vacuum box / pump failure",
      shift: "B",
      min: "225",
      eur: "4,311",
      src: "OE_APP",
    },
    {
      id: "DT102697",
      ts: "22 Nov 18:15",
      line: "HM1",
      reason: "Electrical / PLC fault",
      shift: "C",
      min: "104",
      eur: "1,991",
      src: "OE_APP",
    },
    {
      id: "DT102692",
      ts: "22 Nov 18:38",
      line: "HM1",
      reason: "Sieve cylinder blockage",
      shift: "A",
      min: "98",
      eur: "1,878",
      src: "OE_APP",
    },
    {
      id: "DT102674",
      ts: "21 Nov 07:12",
      line: "HM1",
      reason: "Felt change / felt wash",
      shift: "C",
      min: "84",
      eur: "1,610",
      src: "OE_APP",
    },
    {
      id: "DT102690",
      ts: "21 Nov 05:12",
      line: "PK1",
      reason: "Product changeover",
      shift: "A",
      min: "66",
      eur: "284",
      src: "SAP_PP",
    },
  ],
};

export const SCRAP = {
  kpis: [
    { label: "Scrap cost · 4 wk", value: "€369.8k", sub: "net of recycled green trim" },
    { label: "Scrap rate · 4 wk", value: "7.5%", sub: "26-wk average 7.1%" },
    { label: "Worst product · scrap rate", value: "8.7%", sub: "Equitone Tectiva (HM2)" },
    { label: "Raw-material variance · 4 wk", value: "€32.9k", sub: "cellulose €18.5k of it" },
  ],
  defects: [
    { name: "Edge trim (forming)", origin: "HM", eur: "€78.2k", pct: 100 },
    { name: "Paint / coating defect", origin: "PL1", eur: "€70.3k", pct: 90 },
    { name: "Cracks after autoclave", origin: "AC1", eur: "€60.4k", pct: 77 },
    { name: "Handling breakage", origin: "FL1", eur: "€50.8k", pct: 65 },
    { name: "Delamination", origin: "HM", eur: "€50.0k", pct: 64, hot: true },
    { name: "Dimensional (cut) error", origin: "FL1", eur: "€34.9k", pct: 45 },
    { name: "Thickness out of spec", origin: "HM", eur: "€25.3k", pct: 32 },
  ],
  products: [
    { name: "Equitone Tectiva", rate: "8.7%", eur: "€102.8k", hot: true },
    { name: "Cedral Lap", rate: "7.5%", eur: "€80.2k" },
    { name: "Cedral Click", rate: "7.3%", eur: "€69.8k" },
    { name: "Equitone Natura", rate: "6.7%", eur: "€117.0k" },
  ],
  delam: [
    1.08, 0.94, 1.09, 1.09, 1.02, 1.04, 1.05, 1.01, 0.99, 0.94, 0.94, 1.04, 0.99, 1.1, 1.21, 0.99, 0.94,
    0.97, 0.98, 3.38, 2.9, 2.71, 2.82, 3.01, 3.12, 3.08,
  ],
  cellulose: [
    1363, 1526, 1278, 1176, 1255, 1181, 1203, 1209, 1172, 1200, 1467, 1333, 1390, 1185, 1136, 1189, 925,
    982, 1209, 4766, 4174, 5458, 5012, 3987, 4493, 5035,
  ],
  delamMeta: {
    upper: 1.24,
    mean: 1.02,
    note: "Both shifted in W41. Delamination tripled (1.0% → 3.0%) and cellulose use rose to 8% over standard (normal 2%). Natura, on the same machine, is unchanged at 1.05%, so the machine is less likely the cause.",
    impact: "€28.9k scrap + €24.2k cellulose",
  },
  raw: [
    { name: "Cellulose", std: "250.8", act: "270.9", pct: "+8.0%", base: "+2.0%", eur: "€18.5k", hot: true },
    { name: "Cement", std: "2,956.8", act: "3,020.0", pct: "+2.1%", base: "+2.1%", eur: "€7.3k" },
    { name: "PVA fibre", std: "84.5", act: "86.2", pct: "+2.0%", base: "+2.1%", eur: "€5.8k" },
    { name: "Silica", std: "1,082.4", act: "1,108.3", pct: "+2.4%", base: "+2.1%", eur: "€1.2k" },
  ],
};

export const MATRIX = {
  columns: ["Breakdown", "Minor stop", "Changeover", "Planned stop", "Logistics", "Scrap", "Raw material"],
  rows: [
    {
      cc: "CC-4120",
      name: "Hatschek 2",
      vals: [402.0, 94.8, 102.0, 250.7, 32.0, 681.6, 72.3],
      total: 1635.5,
      pct: "37.2%",
      tgt: "14%",
      save: "€458k",
    },
    {
      cc: "CC-4110",
      name: "Hatschek 1",
      vals: [294.7, 123.6, 98.3, 208.9, 38.2, 333.1, 83.0],
      total: 1179.8,
      pct: "24.8%",
      tgt: "14%",
      save: "€330k",
    },
    {
      cc: "CC-4310",
      name: "Finishing",
      vals: [21.0, 0, 50.7, 73.9, 22.6, 603.9, 0],
      total: 772.1,
      pct: "36.8%",
      tgt: "10%",
      save: "€154k",
    },
    {
      cc: "CC-4210",
      name: "Autoclaves",
      vals: [55.6, 0, 42.0, 19.3, 0, 420.6, 0],
      total: 537.5,
      pct: "29.9%",
      tgt: "8%",
      save: "€86k",
    },
    {
      cc: "CC-4410",
      name: "Paint line",
      vals: [61.8, 0, 57.4, 54.6, 0, 354.7, 0],
      total: 528.4,
      pct: "22.0%",
      tgt: "10%",
      save: "€106k",
    },
    {
      cc: "CC-4510",
      name: "Packing",
      vals: [8.5, 0, 23.5, 21.1, 0, 0, 0],
      total: 53.1,
      pct: "5.1%",
      tgt: "5%",
      save: "€5k",
    },
  ],
  totals: ["843.6", "218.4", "373.9", "628.5", "92.8", "2,393.9", "155.3", "4,706.3"],
  kpis: [
    {
      label: "Total loss · 26 wk",
      value: "€4.71M",
      sub: "€9.4M annualised · 28.5% of conversion cost",
    },
    {
      label: "Biggest cost centre",
      value: "CC-4120 · 35%",
      sub: "Hatschek 2 carries €1.64M of the €4.71M",
    },
    {
      label: "Biggest loss type",
      value: "Scrap · 51%",
      sub: "€2.39M; breakdowns next at €0.84M",
    },
    {
      label: "Proposed FY27 savings target",
      value: "€1.14M / yr",
      sub: "sum of cost-centre reduction targets",
    },
  ],
  note: "Scrap is charged to the cost centre where the defect started (edge trim and delamination → forming; cracks → autoclave; handling and cut errors → finishing).",
};

export const BLOCKS = {
  totalCogs: "€30.35M",
  inBlocks: "€24.45M",
  inBlocksPct: "80.6%",
  centres: 18,
  outsideTotal: "€5.89M",
  outsidePct: "19.4%",
  blocks: [
    {
      step: "BLOCK 1",
      name: "Raw material preparation",
      v: 13075.55,
      tone: "ink",
      cd: "Module: raw-material usage vs standard, recipe yield, recycled trim.",
      ccs: [
        ["Raw materials (purchased)", "material cost", 9165.62, ""],
        ["Raw materials preparation", "7000010000", 2341.66, "6,008.8 M25"],
        ["Expanderen perliet", "7000010100", 1079.58, "2,146.1 kg"],
        ["Grinding sand", "7000010300", 373.35, "10,437.8 kg"],
        ["Exfoliation vermic", "7000010200", 115.33, "214.8 kg"],
      ],
    },
    {
      step: "BLOCK 2",
      name: "Hatschek machine",
      v: 4122.9,
      tone: "downtime",
      cd: "Module: downtime from the OE app, valued per hour; forming scrap (edge trim, delamination).",
      ccs: [
        ["Hatschek machine 2", "7000011020", 3398.82, "5,505.6 M25"],
        ["Fibecop", "7000011400", 315.02, "503.2 M25"],
        ["Teamleaders fabric", "7000013190", 313.8, ""],
        ["Depiling M12-Fibecop", "7000011115", 95.26, "503.2 M25"],
      ],
    },
    {
      step: "BLOCK 3",
      name: "Autoclave & drying",
      v: 3664.12,
      tone: "cure",
      cd: "Module: curing cracks, autoclave and oven downtime, energy per m².",
      ccs: [
        ["Drying oven H5", "7000013125", 2010.76, "5,988.1 M25"],
        ["Autoclaves M5", "7000013115", 1653.36, "5,964.3 M25"],
      ],
    },
    {
      step: "BLOCK 4",
      name: "Finishing",
      v: 2453.92,
      tone: "scrap",
      cd: "Module: handling breakage, cut and coating defects, sanding-line stops.",
      ccs: [
        ["Schuren", "7000013130", 1960.18, "5,600.2 M25"],
        ["Teamleaders finish.", "7000013095", 308.86, "5,690.9 M25"],
        ["Sanding line 2-Costa", "7000013000", 72.7, "120.7 M25"],
        ["Afstap. vlakke platen", "7000013160", 60.43, "450.5 M25"],
        ["Atelier", "7000013030", 51.75, "17.9 M25"],
        ["Paints", "material cost", 0, "€0 in the model · check"],
      ],
    },
    {
      step: "BLOCK 5",
      name: "Other (general, warehouse)",
      v: 1135.55,
      tone: "other",
      cd: "Module: packaging use and internal-transport damage.",
      ccs: [
        ["Packagings", "material cost", 598.28, ""],
        ["Training", "7000013140", 229.41, ""],
        ["Sorting", "7000013030", 166.34, ""],
        ["Internal transport", "7000013150", 141.51, ""],
      ],
    },
  ],
  outside: [
    { name: "IPC", keur: 3486.05 },
    { name: "Logistic charge", keur: 1362.31 },
    { name: "Technical claims", keur: 770.42 },
    { name: "Transport to customer", keur: 275.91 },
  ],
  insights: [
    {
      lead: "Raw-material preparation is 43% of COGS",
      rest: ", and 30% is the raw materials themselves. Scrap and material overuse are worth more here than anywhere else.",
    },
    {
      lead: "Hatschek machine 2 is the largest cost centre",
      rest: " (€3.40M, 11.2%), so it is the first place to value downtime.",
    },
    {
      lead: null,
      rest: "Drying oven H5 (€2.01M) costs more than Autoclaves M5 (€1.65M).",
    },
    {
      lead: "To check with finance:",
      rest: " Paints shows €0. The production-flow sheet also lists HM4, HM10, HM12 and Autoclave M4, which have no line in Blocks. Sorting and Training have different cost-centre codes here than in the Data Base sheet.",
    },
  ],
  askCta: "Ask: what is a 1% scrap cut worth in each block? →",
};

export const ARCHITECTURE = {
  stages: [
    {
      step: "1 · Sources",
      title: "SAP & shop floor",
      items: [
        "SAP PP: production orders, confirmations, scrap",
        "OE app: downtime events with reason codes (Hatschek lines)",
        "SAP MM: goods issues for raw material",
        "Finance: cost-centre budgets and rates (restricted access)",
      ],
    },
    {
      step: "2 · MDP bronze → silver",
      title: "Ingest & clean",
      items: [
        "Land the existing MDP extracts as they are",
        "Map reason and defect codes onto one CD loss tree",
        "Align shifts and ISO weeks, remove duplicate events",
      ],
    },
    {
      step: "3 · Gold",
      title: "Star schema",
      items: [
        "5 dimension tables, 4 fact tables",
        "€ valuation done here, the same way for every plant",
        "Row filter by plant, column mask on cost rates",
      ],
    },
    {
      step: "4 · Semantic layer",
      title: "Metric views",
      items: [
        "loss_eur, availability_pct, scrap_rate",
        "rm_variance_eur, mttr_h, abnormality_flag",
        "One definition used by both the dashboard and the assistant",
      ],
    },
    {
      step: "5 · Databricks App",
      title: "Dashboard + assistant",
      items: [
        "Dashboards read the metric views as the signed-in user",
        "Assistant turns questions into SQL on the same metrics",
        "Weekly job: abnormality scan and summary for the plant manager",
      ],
      dark: true,
    },
  ],
  tables: [
    {
      name: "fact_downtime_event",
      rows: "2,706",
      src: "OE app + SAP PP · one row per stop",
      cols: "plant_id, event_id, line_id, cost_centre, start_ts, duration_min, reason_code, shift, source_system, downtime_cost_eur, iso_week",
      series: "downtime",
    },
    {
      name: "fact_production_order",
      rows: "726",
      src: "SAP PP confirmations · one row per order",
      cols: "plant_id, order_id, posting_date, material_id, line_id, gross_qty_m2, good_qty_m2, run_hours, iso_week",
      series: "downtime",
    },
    {
      name: "fact_scrap",
      rows: "5,082",
      src: "SAP PP scrap · order × defect",
      cols: "plant_id, order_id, posting_date, material_id, line_id, defect_code, scrap_qty_m2, scrap_cost_eur, recovered_value_eur, iso_week",
      series: "scrap",
    },
    {
      name: "fact_raw_material",
      rows: "2,904",
      src: "SAP MM goods issues · order × component",
      cols: "plant_id, order_id, posting_date, material_id, component, std_qty_kg, actual_qty_kg, std_price_eur_kg, variance_eur, iso_week",
      series: "material",
    },
    {
      name: "dim_line",
      rows: "6",
      src: "Master data + finance rate",
      cols: "plant_id, division, line_id, line_desc, cost_centre, area, planned_hours_per_day, nominal_rate_m2_h, downtime_cost_eur_h",
    },
    {
      name: "dim_material",
      rows: "4",
      src: "SAP material master + standard cost",
      cols: "material_id, material_desc, forming_line, mix_share, std_material_cost_eur_m2, std_conversion_cost_eur_m2",
    },
    {
      name: "dim_downtime_reason",
      rows: "12",
      src: "OE app reason tree → CD loss category",
      cols: "reason_code, reason_desc, loss_category, applies_to, events_per_day, mean_minutes",
    },
    {
      name: "dim_defect",
      rows: "7",
      src: "Quality defect catalogue",
      cols: "defect_code, defect_desc, origin_area, defect_class, base_rate",
    },
    {
      name: "dim_cost_centre",
      rows: "6",
      src: "Finance (restricted)",
      cols: "plant_id, cost_centre, line_id, area, annual_conversion_cost_eur, target_loss_reduction_pct",
    },
  ],
  rules: [
    {
      title: "Downtime €",
      formula: "duration_min / 60 × downtime_cost_eur_h",
      body: "The hourly rate is lost contribution plus fixed cost the line doesn't recover while stopped. It is set per line in dim_line, and finance signs it off.",
    },
    {
      title: "Scrap €",
      formula: "m² × (material + conversion to that step) − recycled value",
      body: "Green edge trim from forming is 55% recycled into slurry. A defect found after curing carries its full cost.",
    },
    {
      title: "Abnormality",
      formula: "weekly value > baseline mean + 3σ",
      body: "Checked every week for each line, reason, defect and component. The alert carries the € impact, so the biggest problems come first.",
    },
  ],
};

export function weekLabel(i) {
  return `W${22 + i}`;
}

export function formatKeur(v) {
  if (v >= 1000) return `€${(v / 1000).toFixed(2)}M`;
  return `€${v.toFixed(1)}k`;
}

export function pctOf(v, total = 30346.73) {
  const x = (v / total) * 100;
  return `${x < 1 ? x.toFixed(2) : x.toFixed(1)}%`;
}
