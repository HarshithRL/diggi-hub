import { AlertTriangle, Inbox } from "lucide-react";

export function EvidenceChip({ id, onClick }) {
  return (
    <button
      type="button"
      className="rt-ev-chip"
      onClick={() => onClick(id)}
      title={`Highlight evidence ${id}`}
    >
      {id}
    </button>
  );
}

export function RiskPill({ band, label }) {
  const cls = band === "High" ? "is-high" : band === "Medium" ? "is-medium" : "is-low";
  return <span className={`rt-pill ${cls}`}>{label ?? band ?? "—"}</span>;
}

export function StatusPill({ status, label }) {
  const s = String(status || "").toUpperCase();
  let cls = "";
  if (["PASS", "OK", "APPROVED", "APPROVED (EDITED)", "COMPLETED", "LIVE"].includes(s)) cls = "is-ok";
  else if (["WARN", "CAUTION", "PENDING", "QUARANTINED", "OVER", "UNDER", "STALE", "RUNNING"].includes(s)) cls = "is-warn";
  else if (["FAIL", "ERROR", "REJECTED", "NULL_KEYS", "RESCUED_ROWS", "EMPTY"].includes(s)) cls = "is-bad";
  return <span className={`rt-tag ${cls}`}>{label ?? status ?? "—"}</span>;
}

export function LoadingGrid({ cards = 4 }) {
  return (
    <div className="rt-stack" aria-busy="true" aria-label="Loading Databricks data">
      <div className={`rt-grid rt-g${Math.min(4, cards)}`}>
        {Array.from({ length: cards }).map((_, i) => (
          <div key={i} className="rt-card rt-skel-card">
            <div className="rt-skel rt-skel-sm" />
            <div className="rt-skel rt-skel-lg" />
            <div className="rt-skel rt-skel-xs" />
          </div>
        ))}
      </div>
      <div className="rt-grid rt-g2">
        <div className="rt-card rt-skel-panel" />
        <div className="rt-card rt-skel-panel" />
      </div>
    </div>
  );
}

export function ErrorPanel({ message, onRetry }) {
  return (
    <div className="rt-card rt-state-panel is-error" role="alert">
      <AlertTriangle size={20} aria-hidden="true" />
      <div>
        <strong>Unable to load live Databricks data</strong>
        <div className="rt-sub">{message}</div>
      </div>
      {onRetry ? (
        <button type="button" className="rt-btn-ghost" onClick={onRetry}>
          Retry
        </button>
      ) : null}
    </div>
  );
}

export function EmptyPanel({ title = "No matching rows", detail = "Adjust your filters and try again." }) {
  return (
    <div className="rt-state-panel">
      <Inbox size={18} aria-hidden="true" />
      <div>
        <strong>{title}</strong>
        <div className="rt-sub">{detail}</div>
      </div>
    </div>
  );
}
