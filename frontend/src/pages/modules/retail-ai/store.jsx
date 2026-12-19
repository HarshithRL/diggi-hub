import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { retailAi } from "../../../api/index.js";
import { BASE_PATH, PAGE_META, ROLES } from "./data.js";

const RetailAIContext = createContext(null);

export function useRetailQuery(fetcher, deps = []) {
  const [state, setState] = useState({
    data: null,
    meta: null,
    loading: true,
    refreshing: false,
    error: null,
  });
  const [tick, setTick] = useState(0);
  const fetcherRef = useRef(fetcher);
  fetcherRef.current = fetcher;
  const forceNext = useRef(false);

  const refresh = useCallback(() => {
    forceNext.current = true;
    setTick((t) => t + 1);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const isForce = forceNext.current;
    forceNext.current = false;

    setState((prev) => ({
      ...prev,
      loading: prev.data === null,
      refreshing: prev.data !== null,
      error: null,
    }));

    fetcherRef
      .current({ refresh: isForce, signal: controller.signal })
      .then((res) => {
        if (controller.signal.aborted) return;
        setState({
          data: res?.data ?? null,
          meta: res?.meta ?? null,
          loading: false,
          refreshing: false,
          error: null,
        });
      })
      .catch((err) => {
        if (controller.signal.aborted || err?.name === "AbortError") return;
        setState((prev) => ({
          ...prev,
          loading: false,
          refreshing: false,
          error: err?.message || "Failed to load Databricks data.",
        }));
      });

    return () => controller.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);

  return { ...state, refresh };
}

export function RetailAIProvider({ children }) {
  const [role, setRoleState] = useState("exec");
  const [liveMeta, setLiveMeta] = useState(null);
  const [metaError, setMetaError] = useState(null);
  const [activeAm, setActiveAm] = useState("");
  const [selectedId, setSelectedId] = useState("");
  const [openProposalId, setOpenProposalId] = useState("");
  const [highlightedEv, setHighlightedEv] = useState(null);
  const [bandF, setBandF] = useState("All");
  const [segF, setSegF] = useState("");
  const [pendingCount, setPendingCount] = useState(0);
  const [lastHeaderMeta, setLastHeaderMeta] = useState(null);
  const [rulesEnabled, setRulesEnabled] = useState({
    R1: true,
    R2: true,
    R3: true,
    R4: true,
    R5: true,
    R6: true,
    R7: true,
  });
  const [liveSnapshot, setLiveSnapshot] = useState(null);
  const [toast, setToast] = useState("");

  const toastTimer = useRef(null);
  const evTimer = useRef(null);
  const dockRef = useRef(null);
  const pendingDockOpen = useRef(false);

  const showToast = useCallback((msg) => {
    setToast(msg);
    if (toastTimer.current) clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToast(""), 2800);
  }, []);

  const highlightEvidence = useCallback(
    (evId, fallbackToast = true) => {
      if (!evId) return;
      setHighlightedEv(evId);
      if (evTimer.current) clearTimeout(evTimer.current);
      evTimer.current = setTimeout(() => setHighlightedEv(null), 2600);
      requestAnimationFrame(() => {
        const el = document.getElementById(`rt-ev-${evId}`);
        if (el) {
          el.scrollIntoView({ block: "center", behavior: "smooth" });
        } else if (fallbackToast) {
          showToast(`Evidence ${evId} shown in Customer 360`);
        }
      });
    },
    [showToast],
  );

  // Load YAML metadata + live AM list + non-blocking warmup once on mount
  useEffect(() => {
    const controller = new AbortController();
    retailAi
      .meta({ signal: controller.signal })
      .then((res) => {
        if (controller.signal.aborted) return;
        setLiveMeta(res?.data ?? null);
        setLastHeaderMeta(res?.meta ?? null);
        const ams = res?.data?.account_managers || [];
        if (ams.length > 0 && !activeAm) {
          setActiveAm(ams[0].am_name);
        }
      })
      .catch((err) => {
        if (controller.signal.aborted || err?.name === "AbortError") return;
        setMetaError(err?.message || "Could not load Retail AI configuration.");
      });

    // Fire-and-forget warmup so switching pages feels instant
    retailAi.warmup().catch(() => {});

    return () => {
      controller.abort();
      if (toastTimer.current) clearTimeout(toastTimer.current);
      if (evTimer.current) clearTimeout(evTimer.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Merge YAML persona configs over fallback shape so nav always reflects YAML
  const roles = useMemo(() => {
    const yamlPersonas = liveMeta?.personas;
    if (!Array.isArray(yamlPersonas) || yamlPersonas.length === 0) return ROLES;
    const map = {};
    yamlPersonas.forEach((p) => {
      map[p.id] = {
        n: p.name,
        short: p.short_name || p.name,
        tagline: p.tagline,
        accent: p.accent_color,
        home: p.home_page,
        nav: p.nav_pages,
        mission: p.mission,
        kpis: p.kpis,
        assistant_prompts: p.assistant_prompts,
      };
    });
    return map;
  }, [liveMeta]);

  const setRole = useCallback(
    (nextRole, navigate) => {
      if (!roles[nextRole]) return;
      setRoleState(nextRole);
      showToast(`Viewing as ${roles[nextRole].n}`);
      if (navigate && PAGE_META[roles[nextRole].home]) {
        navigate(PAGE_META[roles[nextRole].home].path);
      }
    },
    [roles, showToast],
  );

  const toggleRule = useCallback(
    (ruleId) => {
      setRulesEnabled((prev) => {
        const next = !prev[ruleId];
        showToast(`Playbook ${ruleId} ${next ? "enabled" : "disabled"} (session preview)`);
        return { ...prev, [ruleId]: next };
      });
    },
    [showToast],
  );

  const bindDock = useCallback((fn) => {
    dockRef.current = fn;
    if (pendingDockOpen.current) {
      pendingDockOpen.current = false;
      setTimeout(() => dockRef.current?.open(), 0);
    }
    return () => {
      if (dockRef.current === fn) dockRef.current = null;
    };
  }, []);

  const openAssistant = useCallback((draft) => {
    if (dockRef.current) dockRef.current.open(draft);
    else pendingDockOpen.current = true;
  }, []);

  const value = useMemo(
    () => ({
      role,
      roles,
      setRole,
      liveMeta,
      metaError,
      accountManagers: liveMeta?.account_managers || [],
      activeAm,
      setActiveAm,
      selectedId,
      setSelectedId,
      openProposalId,
      setOpenProposalId,
      bandF,
      setBandF,
      segF,
      setSegF,
      pendingCount,
      setPendingCount,
      lastHeaderMeta,
      setLastHeaderMeta,
      liveSnapshot,
      setLiveSnapshot,
      rulesEnabled,
      toggleRule,
      highlightedEv,
      highlightEvidence,
      toast,
      showToast,
      bindDock,
      openAssistant,
      basePath: BASE_PATH,
    }),
    [
      role,
      roles,
      setRole,
      liveMeta,
      metaError,
      activeAm,
      selectedId,
      openProposalId,
      bandF,
      segF,
      pendingCount,
      lastHeaderMeta,
      liveSnapshot,
      rulesEnabled,
      toggleRule,
      highlightedEv,
      highlightEvidence,
      toast,
      showToast,
      bindDock,
      openAssistant,
    ],
  );

  return <RetailAIContext.Provider value={value}>{children}</RetailAIContext.Provider>;
}

export function useRetailAI() {
  const ctx = useContext(RetailAIContext);
  if (!ctx) throw new Error("useRetailAI must be used inside <RetailAIProvider>");
  return ctx;
}
