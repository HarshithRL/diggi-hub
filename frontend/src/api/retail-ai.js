import { post, request } from "./client.js";
import {
  demoAgentOpsPage,
  demoAuditPage,
  demoC360Page,
  demoCommandPage,
  demoDataLineagePage,
  demoMeta,
  demoModelPage,
  demoPlaybooksPage,
  demoReviewPage,
  demoSegmentsPage,
  demoSubmitReview,
  demoWarmup,
  demoWorklistPage,
} from "../pages/modules/retail-ai/demoModeData.js";

export const MODULE_ID = "retail-ai";
// Set VITE_RETAIL_LIVE=1 to reconnect live Databricks API wiring.
export const DEMO_FAST_MODE = import.meta.env.VITE_RETAIL_LIVE !== "1";

function buildQs(params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "" && v !== false) {
      qs.set(k, v === true ? "1" : String(v));
    }
  });
  const s = qs.toString();
  return s ? `?${s}` : "";
}

function getPage(path, params, signal) {
  return request(`/modules/${MODULE_ID}${path}${buildQs(params)}`, signal ? { signal } : undefined);
}

export function meta({ refresh = false, signal } = {}) {
  if (DEMO_FAST_MODE) return demoMeta();
  return getPage("/meta", { refresh }, signal);
}

export function warmup() {
  if (DEMO_FAST_MODE) return demoWarmup();
  return post(`/modules/${MODULE_ID}/warmup`, {});
}

export function commandPage({ refresh = false, signal } = {}) {
  if (DEMO_FAST_MODE) return demoCommandPage();
  return getPage("/pages/command", { refresh }, signal);
}

export function segmentsPage({ refresh = false, signal } = {}) {
  if (DEMO_FAST_MODE) return demoSegmentsPage();
  return getPage("/pages/segments", { refresh }, signal);
}

export function worklistPage(params = {}, signal) {
  if (DEMO_FAST_MODE) return demoWorklistPage(params);
  return getPage("/pages/worklist", params, signal);
}

export function c360Page(customerId, { refresh = false, signal } = {}) {
  if (DEMO_FAST_MODE) return demoC360Page(customerId);
  const path = customerId ? `/pages/c360/${encodeURIComponent(customerId)}` : "/pages/c360";
  return getPage(path, { refresh }, signal);
}

export function reviewPage({ refresh = false, signal } = {}) {
  if (DEMO_FAST_MODE) return demoReviewPage();
  return getPage("/pages/review", { refresh }, signal);
}

export function submitReview(customerId, payload) {
  if (DEMO_FAST_MODE) return demoSubmitReview(customerId, payload);
  return post(`/modules/${MODULE_ID}/review/${encodeURIComponent(customerId)}`, payload);
}

export function playbooksPage({ refresh = false, signal } = {}) {
  if (DEMO_FAST_MODE) return demoPlaybooksPage();
  return getPage("/pages/playbooks", { refresh }, signal);
}

export function modelPage({ refresh = false, signal } = {}) {
  if (DEMO_FAST_MODE) return demoModelPage();
  return getPage("/pages/model", { refresh }, signal);
}

export function agentopsPage({ refresh = false, signal } = {}) {
  if (DEMO_FAST_MODE) return demoAgentOpsPage();
  return getPage("/pages/agentops", { refresh }, signal);
}

export function auditPage({ refresh = false, signal } = {}) {
  if (DEMO_FAST_MODE) return demoAuditPage();
  return getPage("/pages/audit", { refresh }, signal);
}

export function dataLineagePage({ refresh = false, signal } = {}) {
  if (DEMO_FAST_MODE) return demoDataLineagePage();
  return getPage("/pages/data-lineage", { refresh }, signal);
}
