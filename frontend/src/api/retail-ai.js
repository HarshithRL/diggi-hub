import { post, request } from "./client.js";

export const MODULE_ID = "retail-ai";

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
  return getPage("/meta", { refresh }, signal);
}

export function warmup() {
  return post(`/modules/${MODULE_ID}/warmup`, {});
}

export function commandPage({ refresh = false, signal } = {}) {
  return getPage("/pages/command", { refresh }, signal);
}

export function segmentsPage({ refresh = false, signal } = {}) {
  return getPage("/pages/segments", { refresh }, signal);
}

export function worklistPage(params = {}, signal) {
  return getPage("/pages/worklist", params, signal);
}

export function c360Page(customerId, { refresh = false, signal } = {}) {
  const path = customerId ? `/pages/c360/${encodeURIComponent(customerId)}` : "/pages/c360";
  return getPage(path, { refresh }, signal);
}

export function reviewPage({ refresh = false, signal } = {}) {
  return getPage("/pages/review", { refresh }, signal);
}

export function submitReview(customerId, payload) {
  return post(`/modules/${MODULE_ID}/review/${encodeURIComponent(customerId)}`, payload);
}

export function playbooksPage({ refresh = false, signal } = {}) {
  return getPage("/pages/playbooks", { refresh }, signal);
}

export function modelPage({ refresh = false, signal } = {}) {
  return getPage("/pages/model", { refresh }, signal);
}

export function agentopsPage({ refresh = false, signal } = {}) {
  return getPage("/pages/agentops", { refresh }, signal);
}

export function auditPage({ refresh = false, signal } = {}) {
  return getPage("/pages/audit", { refresh }, signal);
}

export function dataLineagePage({ refresh = false, signal } = {}) {
  return getPage("/pages/data-lineage", { refresh }, signal);
}
