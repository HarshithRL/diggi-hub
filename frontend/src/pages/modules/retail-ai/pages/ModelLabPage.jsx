import { useEffect } from "react";
import { retailAi } from "../../../../api/index.js";
import { ErrorPanel, LoadingGrid, StatusPill } from "../components/Badges.jsx";
import { HBar, PlantLateChart } from "../components/Charts.jsx";
import PageHead from "../components/PageHead.jsx";
import { fmtInt, fmtPct, fmtRatio, humanizeModel } from "../format.js";
import { useRetailAI, useRetailQuery } from "../store.jsx";

export default function ModelLabPage() {
  const { setLastHeaderMeta } = useRetailAI();
  const { data, meta, loading, refreshing, error, refresh } = useRetailQuery(
    (opts) => retailAi.modelPage(opts),
    [],
  );

  useEffect(() => {
    if (meta) setLastHeaderMeta(meta);
  }, [meta, setLastHeaderMeta]);

  if (loading) {
    return (
      <div className="rt-page">
        <PageHead title="Model lab" />
        <LoadingGrid cards={4} />
      </div>
    );
  }
  if (error && !data) {
    return (
      <div className="rt-page">
        <PageHead title="Model lab" onRefresh={refresh} />
        <ErrorPanel message={error} onRetry={refresh} />
      </div>
    );
  }

  const comparison = data?.comparison || [];
  const splits = data?.splits || [];
  const calibration = data?.calibration || [];
  const franceTrap = data?.france_trap || [];
  const deliveryRows = data?.ops_delivery || [];
  const qualityTotals = data?.ops_quality_totals || [];
  const stories = data?.stories || [];
  const xgb = comparison.find((m) => m.model === "xgboost_calibrated") || {};
  const maxQual = Math.max(...qualityTotals.map((q) => Number(q.cases) || 0), 1);

  return (
    <div className="rt-page">
      <PageHead
        title="Model lab"
        subtitle="Held-out test evaluation & operational anomaly signals"
        meta={meta}
        onRefresh={refresh}
        refreshing={refreshing}
      />

      <section className="rt-grid rt-g4">
        <div className="rt-card">
          <h2 className="rt-h2">XGBoost PR-AUC</h2>
          <div className="rt-kpi-val is-success">{fmtRatio(xgb.pr_auc)}</div>
          <div className="rt-sub">Test split (@prod)</div>
        </div>
        <div className="rt-card">
          <h2 className="rt-h2">ROC-AUC</h2>
          <div className="rt-kpi-val">{fmtRatio(xgb.roc_auc)}</div>
          <div className="rt-sub">Discrimination</div>
        </div>
        <div className="rt-card">
          <h2 className="rt-h2">Brier score</h2>
          <div className="rt-kpi-val">{fmtRatio(xgb.brier)}</div>
          <div className="rt-sub">Lower is better calibrated</div>
        </div>
        <div className="rt-card">
          <h2 className="rt-h2">High threshold</h2>
          <div className="rt-kpi-val">{fmtRatio(xgb.threshold)}</div>
          <div className="rt-sub">Precision@10% {fmtPct(xgb.precision_at_top10pct)}</div>
        </div>
      </section>

      <div className="rt-grid rt-g2">
        <div className="rt-card">
          <h2 className="rt-h2">Model comparison · gold.mart_model_quality</h2>
          <div className="rt-table-wrap">
            <table className="rt-table">
              <thead>
                <tr>
                  <th>Model</th>
                  <th className="is-num">PR-AUC</th>
                  <th className="is-num">ROC-AUC</th>
                  <th className="is-num">P@10%</th>
                  <th className="is-num">R@10%</th>
                  <th className="is-num">Brier</th>
                  <th className="is-num">Thr</th>
                </tr>
              </thead>
              <tbody>
                {comparison.map((m) => (
                  <tr key={m.model}>
                    <td>
                      <strong>{humanizeModel(m.model)}</strong>{" "}
                      {m.model === "xgboost_calibrated" ? <StatusPill status="LIVE" label="@prod" /> : null}
                    </td>
                    <td className="is-num">{fmtRatio(m.pr_auc)}</td>
                    <td className="is-num">{fmtRatio(m.roc_auc)}</td>
                    <td className="is-num">{fmtPct(m.precision_at_top10pct)}</td>
                    <td className="is-num">{fmtPct(m.recall_at_top10pct)}</td>
                    <td className="is-num">{fmtRatio(m.brier)}</td>
                    <td className="is-num">{fmtRatio(m.threshold)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h2 className="rt-h2 rt-mt">Time-based splits · gold.ml_prediction</h2>
          <div className="rt-table-wrap">
            <table className="rt-table">
              <thead>
                <tr>
                  <th>Split</th>
                  <th>Window</th>
                  <th className="is-num">Rows</th>
                  <th className="is-num">Avg prob</th>
                  <th className="is-num">Actual churn</th>
                </tr>
              </thead>
              <tbody>
                {splits.map((s) => (
                  <tr key={s.split}>
                    <td><strong>{s.split}</strong></td>
                    <td className="rt-sub">{s.min_date} → {s.max_date}</td>
                    <td className="is-num">{fmtInt(s.row_count)}</td>
                    <td className="is-num">{fmtPct(s.avg_prob)}</td>
                    <td className="is-num">{s.actual_churn_rate === null ? "—" : fmtPct(s.actual_churn_rate)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rt-stack">
          <div className="rt-card">
            <h2 className="rt-h2">Calibration (test split)</h2>
            <div className="rt-table-wrap">
              <table className="rt-table">
                <thead>
                  <tr>
                    <th>Predicted band</th>
                    <th className="is-num">Rows</th>
                    <th className="is-num">Avg predicted</th>
                    <th className="is-num">Actual churn</th>
                  </tr>
                </thead>
                <tbody>
                  {calibration.map((b) => (
                    <tr key={b.bucket}>
                      <td>{b.bucket}</td>
                      <td className="is-num">{fmtInt(b.row_count)}</td>
                      <td className="is-num">{fmtPct(b.avg_predicted)}</td>
                      <td className="is-num">{fmtPct(b.actual_churn)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="rt-card">
            <h2 className="rt-h2">France market trap check (S6)</h2>
            <div className="rt-table-wrap">
              <table className="rt-table">
                <thead>
                  <tr>
                    <th>Cohort</th>
                    <th className="is-num">Rows</th>
                    <th className="is-num">High rate</th>
                    <th className="is-num">Actual churn</th>
                  </tr>
                </thead>
                <tbody>
                  {franceTrap.map((row) => (
                    <tr key={row.cohort}>
                      <td><strong>{row.cohort}</strong></td>
                      <td className="is-num">{fmtInt(row.rows_scored)}</td>
                      <td className="is-num">{fmtPct(row.high_rate)}</td>
                      <td className="is-num">{fmtPct(row.actual_churn_rate)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>

      <div className="rt-grid rt-g2">
        <div className="rt-card">
          <h2 className="rt-h2">Plant peak late-delivery rate · northvale_ops_delivery</h2>
          <PlantLateChart rows={deliveryRows} />
          <div className="rt-sub rt-mt-sm">S1 outage at P-NL01 highlighted in red when peak exceeds 25%.</div>
        </div>
        <div className="rt-card">
          <h2 className="rt-h2">Quality cases by defect code · northvale_ops_quality</h2>
          {qualityTotals.slice(0, 8).map((q) => (
            <HBar
              key={q.defect_code}
              label={q.defect_code}
              value={q.cases}
              max={maxQual}
              color={q.defect_code === "DELAMINATION" ? "var(--danger)" : "var(--c1)"}
              right={fmtInt(q.cases)}
              labelWidth={145}
            />
          ))}
        </div>
      </div>

      <div className="rt-card">
        <h2 className="rt-h2">Synthetic scenario inventory (answer-key design, never features)</h2>
        <div className="rt-table-wrap">
          <table className="rt-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Scenario</th>
                <th>Window</th>
                <th>Expected theme</th>
                <th>Kind</th>
              </tr>
            </thead>
            <tbody>
              {stories.map((st) => (
                <tr key={st.id}>
                  <td><strong>{st.id}</strong></td>
                  <td>{st.title}</td>
                  <td className="rt-sub">{st.window}</td>
                  <td>{st.expected_theme}</td>
                  <td><span className="rt-tag">{st.kind}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
