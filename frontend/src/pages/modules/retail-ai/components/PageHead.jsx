import { RefreshCw } from "lucide-react";
import { fmtDateShort } from "../format.js";
import { useRetailAI } from "../store.jsx";

export default function PageHead({
  title,
  subtitle,
  meta,
  onRefresh,
  refreshing = false,
  children,
}) {
  const { lastHeaderMeta } = useRetailAI();
  const activeMeta = meta || lastHeaderMeta;
  const asOf = fmtDateShort(activeMeta?.as_of_date);
  const queryMs = activeMeta?.query_ms;
  const cached = activeMeta?.cached;
  const stale = activeMeta?.stale;

  return (
    <header className="rt-page-head">
      <div>
        <p className="rt-eyebrow">Retail AI · Northvale Retain AI</p>
        <h1>{title}</h1>
        <div className="rt-page-meta">
          <span className="rt-chip-meta">
            <span
              className={`rt-live-dot ${stale ? "is-stale" : ""}`}
              aria-hidden="true"
            />
            <strong>harshith_r</strong> · {asOf !== "—" ? `as-of ${asOf}` : "live"}
            {cached ? " · cached" : queryMs ? ` · ${queryMs}ms` : ""}
          </span>
          <span className="rt-chip-meta">Live data from Databricks</span>
          {subtitle ? <span>{subtitle}</span> : null}
        </div>
      </div>
      <div className="rt-controls">
        {children}
        {onRefresh ? (
          <button
            type="button"
            className="rt-btn-ghost rt-refresh-btn"
            onClick={onRefresh}
            disabled={refreshing}
            title="Refresh from Databricks"
            aria-label="Refresh from Databricks"
          >
            <RefreshCw size={14} className={refreshing ? "rt-spin" : ""} aria-hidden="true" />
            {refreshing ? "Refreshing…" : "Refresh"}
          </button>
        ) : null}
      </div>
    </header>
  );
}
