export const THEME_STORAGE_KEY = "nexus-theme";
export const THEME_PREFERENCES = ["light", "system", "dark"];
export const DEFAULT_THEME_PREFERENCE = "light";

export function resolveTheme(preference, systemTheme) {
  return preference === "system" ? systemTheme : preference;
}

export function preferenceFromStorage(stored) {
  if (THEME_PREFERENCES.includes(stored)) return stored;
  if (stored == null) return DEFAULT_THEME_PREFERENCE;
  return "system";
}
