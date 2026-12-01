// Holds the Assistant mock state for the whole Aladdin V2 module, so it survives moves between module pages.
// Only this hook (and the dummy data) needs to change when a real API arrives. Timers live here; the reducer stays pure.
import { createContext, useContext, useEffect, useMemo, useReducer } from "react";
import { COPY_RESET_MS, SEND_DELAY_MS } from "./dummyData.js";
import { assistantReducer, createInitialState } from "./assistantReducer.js";

const StoreContext = createContext(null);
const SIDEBAR_KEY = "aladdin-v2.assistant.sidebar";

// Per-viewer convenience only. Storage can be blocked, so every access is guarded.
function readSidebarPref() {
  try {
    const v = window.localStorage.getItem(SIDEBAR_KEY);
    return v === "open" || v === "closed" ? v : null;
  } catch {
    return null;
  }
}

function writeSidebarPref(value) {
  try {
    if (value) window.localStorage.setItem(SIDEBAR_KEY, value);
    else window.localStorage.removeItem(SIDEBAR_KEY);
  } catch {
    // Storage unavailable: the choice simply lasts for this visit.
  }
}

export function AssistantStoreProvider({ children }) {
  const [state, dispatch] = useReducer(assistantReducer, undefined, () => createInitialState(readSidebarPref()));

  // One thought step per tick while a run is playing.
  useEffect(() => {
    if (!state.running) return undefined;
    const id = setTimeout(() => dispatch({ type: "tick" }), SEND_DELAY_MS);
    return () => clearTimeout(id);
  }, [state.running]);

  useEffect(() => {
    if (!state.copiedTurnId) return undefined;
    const id = setTimeout(() => dispatch({ type: "copy-turn-clear" }), COPY_RESET_MS);
    return () => clearTimeout(id);
  }, [state.copiedTurnId]);

  useEffect(() => {
    if (!state.artifactCopied) return undefined;
    const id = setTimeout(() => dispatch({ type: "copy-artifact-clear" }), COPY_RESET_MS);
    return () => clearTimeout(id);
  }, [state.artifactCopied]);

  useEffect(() => {
    writeSidebarPref(state.sidePref);
  }, [state.sidePref]);

  const value = useMemo(() => ({ state, dispatch }), [state]);
  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>;
}

export function useAssistantStore() {
  const value = useContext(StoreContext);
  if (!value) throw new Error("useAssistantStore must be used inside AssistantStoreProvider");
  return value;
}
