import { get, put, request } from "./client.js";

export function me() {
  return get("/me");
}

export function usage() {
  return get("/me/usage");
}

export function memory() {
  return get("/me/memory");
}

export function updatePreferences(body) {
  return put("/me/preferences", body);
}

export function uploadAvatar(file) {
  const body = new FormData();
  body.append("file", file);
  return request("/me/avatar", { method: "PUT", body });
}

export function deleteAvatar() {
  return request("/me/avatar", { method: "DELETE" });
}

export function models() {
  return get("/models");
}

export function msStatus() {
  return get("/connectors/microsoft/status");
}

export function msDisconnect() {
  return request("/connectors/microsoft", { method: "DELETE" });
}

export function spStatus() {
  return get("/connectors/microsoft/sharepoint/status");
}

export function getFrontendLogs(runId, limit = 100) {
  const params = new URLSearchParams();
  if (runId) params.set("run_id", runId);
  params.set("limit", String(limit));
  return get(`/frontend-logs?${params}`);
}
