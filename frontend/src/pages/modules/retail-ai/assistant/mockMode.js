/** Runtime mock switch — no Vite restart required. */
export const RETAIL_MOCK_KEY = "diggi.retail-ai.assistant.mock";

function readStored() {
  try {
    return window.localStorage.getItem(RETAIL_MOCK_KEY);
  } catch {
    return null;
  }
}

/** Default local/dev to mock so chat docs work without Databricks. Set "0" to force live. */
if (typeof window !== "undefined" && import.meta.env.DEV) {
  try {
    if (readStored() == null) window.localStorage.setItem(RETAIL_MOCK_KEY, "1");
  } catch {
    // Ignore storage errors.
  }
}

export function isRetailAssistantMock() {
  const stored = readStored();
  if (stored === "1" || stored === "true") return true;
  if (stored === "0" || stored === "false") return false;
  return import.meta.env.VITE_RETAIL_ASSISTANT_MOCK === "1";
}

export function setRetailAssistantMock(on) {
  try {
    window.localStorage.setItem(RETAIL_MOCK_KEY, on ? "1" : "0");
  } catch {
    // Ignore storage errors.
  }
  try {
    window.dispatchEvent(new CustomEvent("diggi-retail-mock", { detail: { on: Boolean(on) } }));
  } catch {
    // Ignore.
  }
}
