import { del, get, post, put } from "./client.js";

/** Full access snapshot — GET /api/admin/users (admin only). */
export function users() {
  return get("/admin/users");
}

/** Alias for the access-management page. */
export function access() {
  return get("/admin/access");
}

/** { email, name?, modules?, module_models? } — POST /api/admin/users */
export function createUser(body) {
  return post("/admin/users", body);
}

/** { name?, is_active?, modules?, module_models? } — PUT /api/admin/users/:id */
export function updateUser(id, body) {
  return put(`/admin/users/${id}`, body);
}

/** DELETE /api/admin/users/:id */
export function deleteUser(id) {
  return del(`/admin/users/${id}`);
}

/** Replace module-level model allowlist — PUT /api/admin/modules/:id/models */
export function setModuleModels(moduleId, modelIds) {
  return put(`/admin/modules/${moduleId}/models`, { model_ids: modelIds });
}
