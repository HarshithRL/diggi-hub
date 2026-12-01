import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { useUser } from "../../context/index.js";
import { log } from "../../lib/log.js";
import {
  DEFAULT_THEME_PREFERENCE,
  THEME_PREFERENCES,
  THEME_STORAGE_KEY,
  preferenceFromStorage,
  resolveTheme as resolveStoredTheme,
} from "./themePreference.js";

export { DEFAULT_THEME_PREFERENCE, THEME_PREFERENCES, THEME_STORAGE_KEY };

const ThemeContext = createContext(null);

function getSystemTheme() {
  return window.matchMedia("(prefers-color-scheme: dark)").matches
    ? "dark"
    : "light";
}

function resolveTheme(preference) {
  return resolveStoredTheme(preference, getSystemTheme());
}

function readStoredPreference() {
  try {
    return preferenceFromStorage(localStorage.getItem(THEME_STORAGE_KEY));
  } catch {
    return "system";
  }
}

function writeStoredPreference(preference) {
  try {
    localStorage.setItem(THEME_STORAGE_KEY, preference);
  } catch {
    /* ignore */
  }
}

function applyThemeAttributes(preference, resolved) {
  document.documentElement.setAttribute("data-theme", resolved);
  document.documentElement.setAttribute("data-theme-preference", preference);
}

export function ThemeProvider({ children }) {
  const { user, status, updatePreferences } = useUser();
  const [preference, setPreferenceState] = useState(readStoredPreference);
  const [resolvedTheme, setResolvedTheme] = useState(() =>
    resolveTheme(readStoredPreference())
  );
  const skipPersist = useRef(false);

  const applyPreference = useCallback((next) => {
    if (!THEME_PREFERENCES.includes(next)) return;
    setPreferenceState(next);
    writeStoredPreference(next);
    const resolved = resolveTheme(next);
    setResolvedTheme(resolved);
    applyThemeAttributes(next, resolved);
  }, []);

  const setPreference = useCallback(async (next) => {
    if (!THEME_PREFERENCES.includes(next)) return;
    applyPreference(next);
    if (status !== "success" || skipPersist.current) return;
    try {
      await updatePreferences({ preferred_mode: next });
    } catch (err) {
      log.error("theme_preference_failed", err, { op: "preferences" });
    }
  }, [applyPreference, status, updatePreferences]);

  useEffect(() => {
    if (status !== "success") return;
    const fromDb = user?.preferredMode;
    if (!THEME_PREFERENCES.includes(fromDb)) return;
    skipPersist.current = true;
    applyPreference(fromDb);
    skipPersist.current = false;
  }, [status, user?.preferredMode, applyPreference]);

  useEffect(() => {
    const resolved = resolveTheme(preference);
    setResolvedTheme(resolved);
    applyThemeAttributes(preference, resolved);

    if (preference !== "system") {
      return undefined;
    }

    const media = window.matchMedia("(prefers-color-scheme: dark)");

    const onChange = () => {
      const nextResolved = getSystemTheme();
      setResolvedTheme(nextResolved);
      applyThemeAttributes("system", nextResolved);
    };

    media.addEventListener("change", onChange);
    return () => media.removeEventListener("change", onChange);
  }, [preference]);

  const value = useMemo(
    () => ({
      preference,
      resolvedTheme,
      setPreference,
    }),
    [preference, resolvedTheme, setPreference]
  );

  return (
    <ThemeContext.Provider value={value}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  const context = useContext(ThemeContext);

  if (!context) {
    throw new Error("useTheme must be used within ThemeProvider");
  }

  return context;
}
