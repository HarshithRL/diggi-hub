/**
 * Frontend route homes for hub modules.
 * Add an entry here when a new module page ships.
 * Backend catalog still lives in backend/hub.py.
 */
export const MODULE_HOME = {
  aladdin: "/aladdin",
  "aladdin-v2": "/aladdin-v2",
};

export function moduleHomePath(moduleId) {
  return MODULE_HOME[moduleId] || `/m/${moduleId}`;
}
