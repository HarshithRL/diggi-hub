/**
 * Frontend route homes for hub modules.
 * Add an entry here when a new module page ships.
 * Backend catalog still lives in backend/hub.py.
 */
export const MODULE_HOME = {
  "aladdin-v2": "/aladdin-v2",
  "retail-ai": "/retail-ai",
};

export function moduleHomePath(moduleId) {
  return MODULE_HOME[moduleId] || `/m/${moduleId}`;
}
