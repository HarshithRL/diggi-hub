import { get, streamChat as streamModuleChat } from "./client.js";

export const MODULE_ID = "aladdin-v2";

/** Seeded conversations — GET /api/modules/aladdin-v2/conversations */
export function conversations() {
  return get(`/modules/${MODULE_ID}/conversations`);
}

/** SSE chat — POST /api/modules/aladdin-v2/chat/stream */
export function streamChat(payload, handlers, signal) {
  return streamModuleChat(MODULE_ID, payload, handlers, signal);
}

/** One Aladdin V2 dashboard page — GET /api/modules/aladdin-v2/dashboard/pages/<page>?plant=<id> */
function costPage(page, plant) {
  const q = plant ? `?plant=${encodeURIComponent(plant)}` : "";
  return get(`/modules/${MODULE_ID}/dashboard/pages/${page}${q}`);
}

/** Plant cost blocks (workbook seed, live overlay where reconciled). */
export function blocksPage(plant) {
  return costPage("blocks", plant);
}

/** Cost centre × cost-element group, year to date; row totals tie to Cost Blocks. */
export function matrixPage(plant) {
  return costPage("matrix", plant);
}

/** Monthly loss series, KPIs and 3σ abnormalities for the plant. */
export function cockpitPage(plant) {
  return costPage("cockpit", plant);
}

/** SFC waste Pareto (L1 → L2, m² and € at avg PCO), SAP cross-checks and gaps for the plant. */
export function scrapPage(plant) {
  return costPage("scrap", plant);
}

/** AI comment themes + project suggestions; figures computed server-side from the Pareto. */
export function scrapAiPage(plant) {
  return costPage("scrap_ai", plant);
}
