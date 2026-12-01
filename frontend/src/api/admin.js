import { del, get, post, put } from "./client.js";

/** Users, their module grants and the module list. Admin only — GET /api/admin/users */
export function users() {
  return get("/admin/users");
}

/** { email, name?, hub_access, modules: { slug: permission } } — POST /api/admin/users */
export function createUser(body) {
  return post("/admin/users", body);
}

/** Any of { name, hub_access, modules } — PUT /api/admin/users/:id. `modules` replaces all grants. */
export function updateUser(id, body) {
  return put(`/admin/users/${id}`, body);
}

/** DELETE /api/admin/users/:id */
export function deleteUser(id) {
  return del(`/admin/users/${id}`);
}

/** Hub-wide settings — GET /api/admin/settings */
export function settings() {
  return get("/admin/settings");
}

/** Partial update of allowlisted hub settings — PUT /api/admin/settings */
export function updateSettings(body) {
  return put("/admin/settings", body);
}
