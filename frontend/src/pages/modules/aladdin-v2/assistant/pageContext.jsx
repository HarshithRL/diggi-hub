import { createContext, useCallback, useContext, useEffect, useMemo, useRef } from "react";
import { useLocation } from "react-router-dom";
import { usePlant } from "../plant.jsx";
import { buildSnapshot } from "./chatApi.js";

// Each page sets its id, its starter questions and the scope label shown to the reader.
// Keep the starters in sync with the agent's cost pack (`pack.py`).
const SAVINGS_ABC = "What are the A, B and C savings opportunities for scrap?";
const FIRST_PROJECT = "Which scrap project should we do first?";

export const PAGES = [
  {
    id: "blocks",
    path: "/aladdin-v2/blocks",
    label: "Cost blocks",
    starters: ["Which cost centres drive it?", "Where does scrap cost sit?"],
  },
  { id: "matrix", path: "/aladdin-v2/matrix", label: "Matrix", starters: ["Which cost centres drive it?"] },
  {
    id: "scrap",
    path: "/aladdin-v2/scrap",
    label: "Scrap",
    starters: [SAVINGS_ABC, FIRST_PROJECT, "Where does scrap cost sit?", "Show scrap for December"],
  },
  { id: "downtime", path: "/aladdin-v2/downtime", label: "Downtime", starters: ["What can you answer here?"] },
  { id: "data", path: "/aladdin-v2/data", label: "Data", starters: ["What can you answer here?"] },
];
export const COCKPIT = {
  id: "cockpit",
  label: "Cockpit",
  starters: [
    "Why is December's occupation variance so high?",
    SAVINGS_ABC,
    FIRST_PROJECT,
    "Which cost centres drive it?",
  ],
};

export function pageFor(pathname) {
  const hit = PAGES.find((p) => pathname === p.path || pathname.startsWith(p.path + "/"));
  return hit || COCKPIT;
}

const AladdinV2AssistantContext = createContext(null);

/**
 * Shared by every cost page and the ChatDock: pages publish what they show (useAladdinV2PageSnapshot),
 * and any page can open the dock or ask it a question (ask / open).
 */
export function AladdinV2AssistantProvider({ children }) {
  const location = useLocation();
  const [plant] = usePlant();
  const page = useRef(null); // { owner, value: {page_id, ui, visible} }
  const where = useRef({ pathname: location.pathname, plant });
  where.current = { pathname: location.pathname, plant };
  const dock = useRef(null); // () => {open, ask}, set by the ChatDock
  const pending = useRef(null); // a request made before the dock was mounted

  const getSnapshot = useCallback(() => {
    const { pathname, plant: p } = where.current;
    const info = pageFor(pathname);
    return buildSnapshot({ page: page.current?.value, path: pathname, title: info.label, plant: p, fallbackId: info.id });
  }, []);

  const request = useCallback((req) => {
    if (dock.current) dock.current().handle(req);
    else pending.current = req;
  }, []);

  const value = useMemo(
    () => ({
      getSnapshot,
      /** Opens the dock and sends `draft` as a question. */
      ask: (draft) => request({ draft: String(draft || "").trim() }),
      /** Opens the dock; `{conversationId}` reloads that stored conversation. */
      open: (opts) => request({ conversationId: opts?.conversationId || null }),
      setPage: (owner, snapshot) => {
        page.current = { owner, value: snapshot };
      },
      clearPage: (owner) => {
        if (page.current?.owner === owner) page.current = null;
      },
      bindDock: (getHandlers) => {
        dock.current = getHandlers;
        const req = pending.current;
        pending.current = null;
        // Handled after the mount settles, so StrictMode's trial unmount can't cancel the reply.
        if (req) setTimeout(() => request(req), 0);
        return () => {
          if (dock.current === getHandlers) dock.current = null;
        };
      },
    }),
    [getSnapshot, request],
  );

  return <AladdinV2AssistantContext.Provider value={value}>{children}</AladdinV2AssistantContext.Provider>;
}

export function useAladdinV2Assistant() {
  const ctx = useContext(AladdinV2AssistantContext);
  if (!ctx) throw new Error("useAladdinV2Assistant must be used inside <AladdinV2AssistantProvider>");
  return ctx;
}

/**
 * Publishes what this page shows to the assistant: `{page_id, ui, visible}`. The latest value is
 * kept in a ref and read when a message is sent, so updating it never re-renders anything.
 * Pass `deps` like an effect's dependency list; without it the snapshot refreshes every render.
 */
export function useAladdinV2PageSnapshot(snapshot, deps) {
  const ctx = useContext(AladdinV2AssistantContext);
  const owner = useRef({});
  const latest = useRef(snapshot);
  latest.current = snapshot;

  useEffect(() => {
    ctx?.setPage(owner.current, latest.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  useEffect(() => {
    const me = owner.current;
    return () => ctx?.clearPage(me);
  }, [ctx]);
}
