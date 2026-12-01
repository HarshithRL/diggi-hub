import { test } from "node:test";
import assert from "node:assert/strict";
import {
  preferenceFromStorage,
  resolveTheme,
  DEFAULT_THEME_PREFERENCE,
} from "./themePreference.js";

test("resolveTheme maps system to the OS theme", () => {
  assert.equal(resolveTheme("system", "dark"), "dark");
  assert.equal(resolveTheme("system", "light"), "light");
});

test("resolveTheme keeps an explicit light or dark preference", () => {
  assert.equal(resolveTheme("dark", "light"), "dark");
  assert.equal(resolveTheme("light", "dark"), "light");
});

test("preferenceFromStorage keeps a valid stored preference", () => {
  assert.equal(preferenceFromStorage("dark"), "dark");
  assert.equal(preferenceFromStorage("system"), "system");
});

test("preferenceFromStorage falls back to System for invalid stored values", () => {
  assert.equal(preferenceFromStorage("Dark"), "system");
  assert.equal(preferenceFromStorage(""), "system");
});

test("preferenceFromStorage uses the Light default when nothing is stored", () => {
  assert.equal(preferenceFromStorage(null), DEFAULT_THEME_PREFERENCE);
  assert.equal(preferenceFromStorage(undefined), DEFAULT_THEME_PREFERENCE);
});
