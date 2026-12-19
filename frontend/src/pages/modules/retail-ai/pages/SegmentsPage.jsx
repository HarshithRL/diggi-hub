import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { retailAi } from "../../../../api/index.js";
import { ErrorPanel, LoadingGrid, RiskPill } from "../components/Badges.jsx";
import { RiskValueScatter } from "../components/Charts.jsx";
import PageHead from "../components/PageHead.jsx";
import { BASE_PATH } from "../data.js";
import { fmtEur, fmtInt, fmtPctInt, humanizeCustomerType } from "../format.js";
import { useRetailAI, useRetailQuery } from "../store.jsx";

const PALETTE = ["#3e63dd", "#7a5fb0", "#0f7f57", "#d98a00", "#d1495b", "#2f8f9d", "#6b7686"];

export default function SegmentsPage() {
  const navigate = useNavigate();
  const { setSelectedId, setLastHeaderMeta } = useRetailAI();
  const [segMode, setSegMode] = useState("top_theme");
  const [segF, setSegF] = useState(null);

  const { data, meta, loading, refreshing, error, refresh } = useRetailQuery(
    (opts) => retailAi.segmentsPage(opts),
    [],
  );

  useEffect(() => {
    if (meta) setLastHeaderMeta(meta);
  }, [meta, setLastHeaderMeta]);

  if (loading) {
    return (
      <div className="rt-page">
        <PageHead title="Customer segments" />
        <LoadingGrid cards={2} />
      </div>
    );
  }
  if (error && !data) {
    return (
      <div className="rt-page">
        <PageHead title="Customer segments" onRefresh={refresh} />
        <ErrorPanel message={error} onRetry={refresh} />
      </div>
    );
  }

  const scatter = data?.scatter || [];
  const summary = data?.summary || [];
  const themeColors = data?.theme_colors || {};
  const themeDescriptions = data?.theme_descriptions || {};
  const threshold = Number(data?.threshold || 0.237);

  // Aggregate summary by selected dimension
  const grouped = {};
  summary.forEach((row) => {
    const k = String(row[segMode] ?? "—");
    if (!grouped[k]) grouped[k] = { key: k, count: 0, high: 0, rev: 0, rar: 0 };
    const cnt = Number(row.customer_count) || 0;
    grouped[k].count += cnt;
    if (row.risk_band === "High") grouped[k].high += cnt;
    grouped[k].rev += Number(row.annual_revenue_eur) || 0;
    grouped[k].rar += Number(row.revenue_at_risk_eur) || 0;
  });
  const groups = Object.values(grouped).sort((a, b) => b.rar - a.rar);
  const colorOf = (g) => {
    if (segMode === "top_theme" && themeColors[g]) return themeColors[g];
    const idx = groups.findIndex((x) => x.key === String(g));
    return PALETTE[Math.max(0, idx) % PALETTE.length];
  };

  const list = scatter
    .filter((c) => !segF || String(c[segMode] ?? "—") === segF)
    .slice(0, 12);

  function openAccount(id) {
    setSelectedId(id);
    navigate(`${BASE_PATH}/c360/${id}`);
  }

  return (
    <div className="rt-page">
      <PageHead title="Customer segments" meta={meta} onRefresh={refresh} refreshing={refreshing}>
        <div className="rt-seg-group" role="tablist" aria-label="Group accounts by">
          {[
            ["top_theme", "Driver theme"],
            ["region", "Region"],
            ["customer_type", "Customer type"],
            ["tier", "Value tier"],
          ].map(([mode, label]) => (
            <button
              key={mode}
              type="button"
              role="tab"
              aria-selected={segMode === mode}
              className={`rt-seg-btn ${segMode === mode ? "is-on" : ""}`}
              onClick={() => {
                setSegMode(mode);
                setSegF(null);
              }}
            >
              {label}
            </button>
          ))}
        </div>
        {segF ? (
          <button type="button" className="rt-btn-ghost" onClick={() => setSegF(null)}>
            {segF} ×
          </button>
        ) : null}
      </PageHead>

      <div className="rt-grid rt-g2">
        <div className="rt-card">
          <h2 className="rt-h2">Risk × value map (top 360 accounts across bands)</h2>
          <RiskValueScatter
            rows={scatter}
            keyName={segMode}
            filterVal={segF}
            colorOf={colorOf}
            threshold={threshold}
            onPick={openAccount}
          />
          <div className="rt-sub rt-mt-sm">
            Top-right = high risk &amp; high revenue. Click any point to open Customer 360.
          </div>
        </div>

        <div className="rt-card">
          <h2 className="rt-h2">Full book breakdown</h2>
          {groups.map((g) => {
            const active = segF === g.key;
            const displayLabel = segMode === "customer_type" ? humanizeCustomerType(g.key) : g.key;
            return (
              <div
                key={g.key}
                className={`rt-seg-item ${active ? "is-sel" : ""}`}
                role="button"
                tabIndex={0}
                onClick={() => setSegF(active ? null : g.key)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    setSegF(active ? null : g.key);
                  }
                }}
              >
                <span className="rt-swatch" style={{ background: colorOf(g.key) }} />
                <strong style={{ width: 148, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                  {displayLabel}
                </strong>
                <span className="rt-sub rt-grow">
                  {fmtInt(g.count)} accts · {fmtEur(g.rar)} at risk
                </span>
                <span className={`rt-tag ${g.high ? "is-warn" : ""}`}>{fmtInt(g.high)} High</span>
              </div>
            );
          })}
          {segMode === "top_theme" && segF && themeDescriptions[segF] ? (
            <div className="rt-ev rt-mt-sm">
              <strong>{segF}:</strong> {themeDescriptions[segF]}
            </div>
          ) : null}
        </div>
      </div>

      <div className="rt-card">
        <h2 className="rt-h2">{segF || "All"} · highest exposed accounts</h2>
        <div className="rt-table-wrap">
          <table className="rt-table">
            <thead>
              <tr>
                <th>Account</th>
                <th>Type</th>
                <th>Region</th>
                <th>Theme</th>
                <th>Risk</th>
                <th className="is-num">At risk</th>
              </tr>
            </thead>
            <tbody>
              {list.map((c) => (
                <tr key={c.customer_id} className="is-click" onClick={() => openAccount(c.customer_id)}>
                  <td><strong>{c.customer_name}</strong></td>
                  <td>{humanizeCustomerType(c.customer_type)}</td>
                  <td>{c.region}</td>
                  <td>{c.top_theme}</td>
                  <td><RiskPill band={c.risk_band} label={fmtPctInt(c.churn_probability)} /></td>
                  <td className="is-num">{fmtEur(c.revenue_at_risk_eur)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
