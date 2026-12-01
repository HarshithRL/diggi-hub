import { get, streamChat as streamModuleChat } from "./client.js";

export const MODULE_ID = "aladdin";

/** Home dashboard — GET /api/modules/aladdin/dashboard */
export function dashboard() {
  return get(`/modules/${MODULE_ID}/dashboard`);
}

/** Seeded conversations — GET /api/modules/aladdin/conversations */
export function conversations() {
  return get(`/modules/${MODULE_ID}/conversations`);
}

/** SSE chat — POST /api/modules/aladdin/chat/stream */
export function streamChat(payload, handlers, signal) {
  return streamModuleChat(MODULE_ID, payload, handlers, signal);
}
