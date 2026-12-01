import { useEffect, useState } from "react";
import { api } from "../../api/index.js";

/**
 * Fetch frontend (ui.*) logs from a recent server-side run.
 *
 * Calls GET /api/frontend-logs which reads backend.log from
 * logs/<run_id>/ on the backend and returns only lines containing
 * frontend ui.* events.
 *
 * @param {Object} [options]
 * @param {string} [options.runId] - Specific run folder id; defaults to latest run.
 * @param {number} [options.limit=100] - Max log lines to return (capped by backend at 1000).
 * @param {boolean} [options.enabled=true] - Auto-fetch on mount when true.
 * @returns {{ logs: string[], loading: boolean, error: Error|null, refetch: () => Promise<void> }}
 */
export function useFrontendLogs({ runId, limit = 100, enabled = true } = {}) {
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(enabled);
  const [error, setError] = useState(null);

  const fetchLogs = async () => {
    if (!enabled) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (runId) params.set("run_id", runId);
      params.set("limit", String(limit));
      const data = await api.get(`/frontend-logs?${params}`);
      setLogs(data.logs || []);
    } catch (err) {
      setError(err);
      setLogs([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void fetchLogs();
  }, [enabled, runId, limit]);

  return { logs, loading, error, refetch: fetchLogs };
}
