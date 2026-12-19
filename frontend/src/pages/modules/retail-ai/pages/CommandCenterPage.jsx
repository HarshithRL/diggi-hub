import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { retailAi } from "../../../../api/index.js";
import { ErrorPanel, LoadingGrid, RiskPill, StatusPill } from "../components/Badges.jsx";
import { HBar, TrendAreaChart } from "../components/Charts.jsx";
import PageHead from "../components/PageHead.jsx";
import { BASE_PATH } from "../data.js";
import { fmtEur, fmtEurM, fmtInt, fmtPctInt, fmtRatio, humanizeCustomerType } from "../format.js";
import { useRetailAI, useRetailQuery } from "../store.jsx";

export default function CommandCenterPage() {
  const navigate = useNavigate();
  const { setSelectedId, setPendingCount, setLastHeaderMeta, setLiveSnapshot } = useRetailAI();
  const { data, meta, loading, refreshing, error, refresh } = useRetailQuery(
    (opts) => retailAi.commandPage(opts),
    [],
  );

  useEffect(() => {
    if (meta) setLastHeaderMeta(meta);
    if (data) {
      setPendingCount(data.review_stats?.pending ?? 0);
      setLiveSnapshot(data);
    }
  }, [data, meta, setPendingCount, setLastHeaderMeta, setLiveSnapshot]);

  if (loading) {
    return (
      <div className="rt-page">
        <PageHead title="Command center" />
        <LoadingGrid cards={4} />
      </div>
    );
  }

  if (error && !data) {
    return (
      <div className="rt-page">
        <PageHead title="Command center" onRefresh={refresh} />
        <ErrorPanel message={error} onRetry={refresh} />
      </div>
    );
  }

  const kpi = data?.kpi || {};
  const revStats = data?.review_stats || {};
  const regions = data?.by_region || [];
  const tiers = data?.by_tier || [];
  const types = data?.by_type || [];
  const trend = data?.trend || [];
  const themes = data?.driver_themes_high || [];
  const topAccounts = data?.top_accounts || [];
  const model = data?.model_summary || {};
  const dq = data?.dq_summary || {};
  const themeColors = data?.theme_colors || {};

  const maxRegRev = Math.max(...regions.map((r) => Number(r.revenue_at_risk_eur) || 0), 1);
  const maxTheme = Math.max(...themes.map((t) => Number(t.driver_mentions) || 0), 1);
  const maxTypeRev = Math.max(...types.map((t) => Number(t.revenue_at_risk_eur) || 0), 1);

  return (
    <div className="rt-page">
      <PageHead
        title="Command center"
        meta={meta}
        onRefresh={refresh}
        refreshing={refreshing}
      />

      <section className="rt-grid rt-g4" aria-label="Key retention metrics">
        <div className="rt-card">
          <h2 className="rt-h2">Revenue at risk</h2>
          <div className="rt-kpi-val is-danger">{fmtEurM(kpi.expected_revenue_at_risk_m_eur)}</div>
          <div className="rt-sub">
            {fmtEurM(kpi.high_risk_annual_revenue_m_eur)} in High band
          </div>
        </div>
        <div className="rt-card">
          <h2 className="rt-h2">High-risk accounts</h2>
          <div className="rt-kpi-val">{fmtInt(kpi.high_risk_customers)}</div>
          <div className="rt-sub">
            of {fmtInt(kpi.customers_scored)} scored · {fmtInt(kpi.medium_risk_customers)} Medium
          </div>
        </div>
        <div className="rt-card">
          <h2 className="rt-h2">Pending review</h2>
          <div className="rt-kpi-val is-accent">{fmtInt(revStats.pending)}</div>
          <div className="rt-sub">
            <button type="button" className="rt-link" onClick={() => navigate(`${BASE_PATH}/review`)}>
              Open review queue ({fmtInt(revStats.total)})
            </button>
          </div>
        </div>
        <div className="rt-card">
          <h2 className="rt-h2">Expected margin protected</h2>
          <div className="rt-kpi-val is-success">{fmtEur(revStats.approved_expected_margin_eur)}</div>
          <div className="rt-sub">{fmtInt(revStats.approved)} approved · illustrative</div>
        </div>
      </section>

      <div className="rt-grid rt-g2">
        <div className="rt-card">
          <div className="rt-row" style={{ marginBottom: 6 }}>
            <h2 className="rt-h2 rt-grow" style={{ marginBottom: 0 }}>
              Revenue at risk trend (€M)
            </h2>
            <span className="rt-sub">grey = test · accent = score</span>
          </div>
          <TrendAreaChart series={trend} valueKey="revenue_at_risk_m_eur" labelSuffix="M" />

          <h2 className="rt-h2 rt-mt">High-band driver themes</h2>
          {themes.slice(0, 6).map((t) => (
            <HBar
              key={t.theme}
              label={t.theme}
              value={t.driver_mentions}
              max={maxTheme}
              color={themeColors[t.theme] || "var(--c1)"}
              right={fmtInt(t.driver_mentions)}
              labelWidth={120}
            />
          ))}
        </div>

        <div className="rt-card">
          <h2 className="rt-h2">Exposure by region (metric view)</h2>
          {regions.map((r) => (
            <HBar
              key={r.region}
              label={r.region}
              value={r.revenue_at_risk_eur}
              max={maxRegRev}
              color={r.region === "DACH" ? "var(--danger)" : "var(--brand)"}
              right={`${fmtEur(r.revenue_at_risk_eur)} · ${fmtInt(r.high_risk_customers)}`}
              labelWidth={96}
            />
          ))}

          <h2 className="rt-h2 rt-mt">Exposure by customer type</h2>
          {types.slice(0, 6).map((t) => (
            <HBar
              key={t.customer_type}
              label={humanizeCustomerType(t.customer_type)}
              value={t.revenue_at_risk_eur}
              max={maxTypeRev}
              color="var(--c1)"
              right={fmtEur(t.revenue_at_risk_eur)}
              labelWidth={154}
            />
          ))}
        </div>
      </div>

      <div className="rt-grid rt-g2">
        <div className="rt-card">
          <h2 className="rt-h2">Chase first (High / Medium · ranked by € at risk)</h2>
          <div className="rt-table-wrap">
            <table className="rt-table">
              <thead>
                <tr>
                  <th>Account</th>
                  <th>Theme</th>
                  <th>Risk</th>
                  <th className="is-num">At risk</th>
                </tr>
              </thead>
              <tbody>
                {topAccounts.map((c) => (
                  <tr
                    key={c.customer_id}
                    className="is-click"
                    onClick={() => {
                      setSelectedId(c.customer_id);
                      navigate(`${BASE_PATH}/c360/${c.customer_id}`);
                    }}
                  >
                    <td>
                      <strong>{c.customer_name}</strong>
                      <div className="rt-sub">
                        {humanizeCustomerType(c.customer_type)} · {c.region} · {c.tier}
                      </div>
                    </td>
                    <td>{c.top_theme}</td>
                    <td>
                      <RiskPill band={c.risk_band} label={fmtPctInt(c.churn_probability)} />
                    </td>
                    <td className="is-num">{fmtEur(c.revenue_at_risk_eur)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rt-stack">
          <div className="rt-card">
            <h2 className="rt-h2">Exposure by tier</h2>
            <div className="rt-table-wrap">
              <table className="rt-table">
                <thead>
                  <tr>
                    <th>Tier</th>
                    <th className="is-num">Scored</th>
                    <th className="is-num">High</th>
                    <th className="is-num">At risk</th>
                  </tr>
                </thead>
                <tbody>
                  {tiers.map((t) => (
                    <tr key={t.tier}>
                      <td><strong>{t.tier}</strong></td>
                      <td className="is-num">{fmtInt(t.customers_scored)}</td>
                      <td className="is-num">{fmtInt(t.high_risk_customers)}</td>
                      <td className="is-num">{fmtEur(t.revenue_at_risk_eur)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="rt-card">
            <h2 className="rt-h2">Trust strip (live Databricks)</h2>
            <div className="rt-row">
              <StatusPill status="PASS" label={`XGB PR-AUC ${fmtRatio(model.xgb_pr_auc)}`} />
              <span className="rt-tag">Rule {fmtRatio(model.rule_pr_auc)}</span>
              <span className="rt-tag">Brier {fmtRatio(model.xgb_brier)}</span>
              <StatusPill
                status={dq.sources_under === 0 && dq.sources_over === 0 ? "PASS" : "WARN"}
                label={`DQ ${dq.sources_pass}/17 PASS`}
              />
              <span className="rt-tag">{fmtInt(dq.quarantine_rows)} quarantined</span>
            </div>
            <div className="rt-row rt-mt-sm">
              <button type="button" className="rt-link" onClick={() => navigate(`${BASE_PATH}/model`)}>
                Open Model lab
              </button>
              <button type="button" className="rt-link" onClick={() => navigate(`${BASE_PATH}/data`)}>
                Open Data quality &amp; lineage
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
