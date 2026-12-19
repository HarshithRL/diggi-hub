import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { retailAi } from "../../../../api/index.js";
import { EmptyPanel, ErrorPanel, LoadingGrid, RiskPill, StatusPill } from "../components/Badges.jsx";
import PageHead from "../components/PageHead.jsx";
import { BASE_PATH } from "../data.js";
import { fmtEur, fmtInt, fmtPctInt, humanizeAction, humanizeCustomerType } from "../format.js";
import { useRetailAI, useRetailQuery } from "../store.jsx";

export default function WorklistPage() {
  const navigate = useNavigate();
  const { role, accountManagers, activeAm, setActiveAm, setSelectedId, setLastHeaderMeta } = useRetailAI();

  const [riskBand, setRiskBand] = useState("High");
  const [actionType, setActionType] = useState("early_warning");
  const [region, setRegion] = useState("");
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [offset, setOffset] = useState(0);
  const limit = 50;

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(search.trim());
      setOffset(0);
    }, 250);
    return () => clearTimeout(t);
  }, [search]);

  const effectiveAm = role === "kam" ? activeAm : "";
  const { data, meta, loading, refreshing, error, refresh } = useRetailQuery(
    (opts) =>
      retailAi.worklistPage(
        {
          risk_band: riskBand === "All" ? "" : riskBand,
          action_type: actionType === "All" ? "" : actionType,
          region,
          am_name: effectiveAm,
          search: debouncedSearch,
          limit,
          offset,
          refresh: opts.refresh,
        },
        opts.signal,
      ),
    [riskBand, actionType, region, effectiveAm, debouncedSearch, offset],
  );

  useEffect(() => {
    if (meta) setLastHeaderMeta(meta);
  }, [meta, setLastHeaderMeta]);

  const rows = data?.rows || [];
  const total = data?.total_matching || 0;
  const amOptions = data?.account_managers?.length ? data.account_managers : accountManagers;

  return (
    <div className="rt-page">
      <PageHead
        title="Worklist"
        subtitle={
          role === "kam" && effectiveAm
            ? `${effectiveAm} · ${fmtInt(total)} accounts`
            : `${fmtInt(total)} matching accounts`
        }
        meta={meta}
        onRefresh={refresh}
        refreshing={refreshing}
      >
        {role === "kam" && amOptions.length > 0 ? (
          <select
            className="rt-select"
            value={activeAm}
            onChange={(e) => {
              setActiveAm(e.target.value);
              setOffset(0);
            }}
            aria-label="Select account manager"
          >
            {amOptions.map((am) => (
              <option key={am.account_manager_id || am.am_name} value={am.am_name}>
                {am.am_name} ({am.high_risk_count} High total)
              </option>
            ))}
          </select>
        ) : null}

        <div className="rt-seg-group" role="tablist" aria-label="Filter by risk band">
          {["All", "High", "Medium", "Low"].map((b) => (
            <button
              key={b}
              type="button"
              role="tab"
              aria-selected={riskBand === b}
              className={`rt-seg-btn ${riskBand === b ? "is-on" : ""}`}
              onClick={() => {
                setRiskBand(b);
                setOffset(0);
              }}
            >
              {b}
            </button>
          ))}
        </div>

        <select
          className="rt-select"
          value={actionType}
          onChange={(e) => {
            setActionType(e.target.value);
            setOffset(0);
          }}
          aria-label="Filter by action type"
        >
          <option value="All">All types</option>
          <option value="early_warning">Early warning</option>
          <option value="win_back">Win-back</option>
        </select>

        <select
          className="rt-select"
          value={region}
          onChange={(e) => {
            setRegion(e.target.value);
            setOffset(0);
          }}
          aria-label="Filter by region"
        >
          <option value="">All regions</option>
          {["DACH", "BENELUX", "FRANCE", "IBERIA", "NORDICS", "CEE", "Unassigned"].map((r) => (
            <option key={r} value={r}>
              {r}
            </option>
          ))}
        </select>

        <input
          type="search"
          className="rt-input"
          placeholder="Search account or ID…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          style={{ width: 185 }}
          aria-label="Search customer"
        />
      </PageHead>

      {loading ? (
        <LoadingGrid cards={3} />
      ) : error && !data ? (
        <ErrorPanel message={error} onRetry={refresh} />
      ) : (
        <div className="rt-card">
          <div className="rt-row" style={{ marginBottom: 8 }}>
            <h2 className="rt-h2 rt-grow" style={{ marginBottom: 0 }}>
              Ranked retention queue · gold.mart_worklist
            </h2>
            <span className="rt-sub">
              Showing {rows.length ? offset + 1 : 0}–{offset + rows.length} of {fmtInt(total)}
            </span>
          </div>

          {rows.length === 0 ? (
            <EmptyPanel title="No accounts match filters" detail="Try widening the risk band, region, or search term." />
          ) : (
            <div className="rt-table-wrap">
              <table className="rt-table">
                <thead>
                  <tr>
                    <th className="is-num">#</th>
                    <th>Account</th>
                    <th>Region / Plant</th>
                    <th className="is-num">Annual rev</th>
                    <th className="is-num">At risk</th>
                    <th>Risk</th>
                    <th>Top theme</th>
                    <th>AI Action / Status</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((c) => (
                    <tr
                      key={c.customer_id}
                      className="is-click"
                      onClick={() => {
                        setSelectedId(c.customer_id);
                        navigate(`${BASE_PATH}/c360/${c.customer_id}`);
                      }}
                    >
                      <td className="is-num rt-sub">{c.priority_rank}</td>
                      <td>
                        <strong>{c.customer_name}</strong>
                        <div className="rt-sub">
                          {c.customer_id} · {humanizeCustomerType(c.customer_type)} · {c.tier}
                        </div>
                      </td>
                      <td>
                        {c.region}
                        <div className="rt-sub">{c.shipping_plant || "—"}</div>
                      </td>
                      <td className="is-num">{fmtEur(c.annual_revenue_eur)}</td>
                      <td className="is-num"><strong>{fmtEur(c.revenue_at_risk_eur)}</strong></td>
                      <td><RiskPill band={c.risk_band} label={fmtPctInt(c.churn_probability)} /></td>
                      <td>{c.top_theme}</td>
                      <td>
                        {c.has_recommendation ? (
                          <div className="rt-row" style={{ gap: 6 }}>
                            <StatusPill status={c.review_status} label={c.action_label || humanizeAction(c.suggested_action)} />
                          </div>
                        ) : (
                          <span className="rt-sub">{c.action_type === "win_back" ? "Win-back" : "Early warning"}</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {total > limit ? (
            <div className="rt-row rt-mt-sm" style={{ justifyContent: "space-between" }}>
              <button
                type="button"
                className="rt-btn-ghost"
                disabled={offset === 0}
                onClick={() => setOffset((o) => Math.max(0, o - limit))}
              >
                Previous
              </button>
              <button
                type="button"
                className="rt-btn-ghost"
                disabled={offset + limit >= total}
                onClick={() => setOffset((o) => o + limit)}
              >
                Next {limit}
              </button>
            </div>
          ) : null}
        </div>
      )}
    </div>
  );
}
