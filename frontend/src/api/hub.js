import { get } from "./client.js";

/** Hub catalog — GET /api/modules */
export function modules(params = {}) {
  return get("/modules?" + new URLSearchParams(params));
}

/** Single module card — GET /api/modules/:id */
export function module(id) {
  return get(`/modules/${id}`);
}

/** Conversation detail — GET /api/conversations/:id */
export function conversation(cid) {
  return get(`/conversations/${cid}`);
}
