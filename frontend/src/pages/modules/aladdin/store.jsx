import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { api } from "../../../api/index.js";
import { VENDOR_PROPOSAL } from "../../../modules/aladdin/flows.js";

const EMPTY_HOME = {
  counts: { active: 0, onHold: 0, completed: 0 },
  kpis: [],
  rows: [],
  stageBars: [],
  attention: [],
  spendTotal: "€0",
  spendLine: "",
  spendByCategory: [],
  topVendors: [],
};

const AladdinContext = createContext(null);

export function AladdinProvider({ children }) {
  const [home, setHome] = useState(EMPTY_HOME);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    api.aladdin
      .dashboard()
      .then((data) => {
        if (!cancelled) setHome(data || EMPTY_HOME);
      })
      .catch((err) => {
        if (!cancelled) setError(err?.message || "Failed to load dashboard.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const value = useMemo(
    () => ({
      flow: VENDOR_PROPOSAL,
      home,
      loading,
      error,
      nextCode: "PRJ-2026-0003",
      createProject: async () => {
        throw new Error("Project creation is not wired in this shell yet. Use Assistant.");
      },
    }),
    [home, loading, error],
  );

  return (
    <AladdinContext.Provider value={value}>
      {children}
    </AladdinContext.Provider>
  );
}

export function useAladdin() {
  const ctx = useContext(AladdinContext);
  if (!ctx) throw new Error("useAladdin must be used within AladdinProvider");
  return ctx;
}
