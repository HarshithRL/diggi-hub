import { useEffect } from "react";
import { retailAi } from "../../../../api/index.js";
import { ErrorPanel, LoadingGrid, StatusPill } from "../components/Badges.jsx";
import PageHead from "../components/PageHead.jsx";
import { fmtInt, fmtTimestamp } from "../format.js";
import { useRetailAI, useRetailQuery } from "../store.jsx";

export default function AgentOpsPage() {
  const { setLastHeaderMeta } = useRetailAI();
  const { data, meta, loading, refreshing, error, refresh } = useRetailQuery(
    (opts) => retailAi.agentopsPage(opts),
    [],
  );

  useEffect(() => {
    if (meta) setLastHeaderMeta(meta);
  }, [meta, setLastHeaderMeta]);

  if (loading) {
    return (
      <div className="rt-page">
        <PageHead title="AI operations" />
        <LoadingGrid cards={4} />
      </div>
    );
  }
  if (error && !data) {
    return (
      <div className="rt-page">
        <PageHead title="AI operations" onRefresh={refresh} />
        <ErrorPanel message={error} onRetry={refresh} />
      </div>
    );
  }

  const pipe = data?.pipeline || {};
  const raci = data?.raci_workflow || [];
  const evSummary = data?.evidence_summary || [];
  const totalEvidence = evSummary.reduce((a, r) => a + (Number(r.item_count) || 0), 0);

  return (
    <div className="rt-page">
      <PageHead
        title="AI operations"
        subtitle={`Pipeline ${pipe.name || "northvale_bronze_silver_dq"}`}
        meta={meta}
        onRefresh={refresh}
        refreshing={refreshing}
      />

      <section className="rt-grid rt-g4">
        <div className="rt-card">
          <h2 className="rt-h2">SDP pipeline state</h2>
          <div style={{ marginTop: 6 }}><StatusPill status={pipe.state || "IDLE"} /></div>
          <div className="rt-sub rt-mt-sm">{pipe.job_run_name || "northvale_e2e_bronze_to_dashboard"}</div>
        </div>
        <div className="rt-card">
          <h2 className="rt-h2">Evidence items</h2>
          <div className="rt-kpi-val">{fmtInt(totalEvidence)}</div>
          <div className="rt-sub">ai_module.case_evidence</div>
        </div>
        <div className="rt-card">
          <h2 className="rt-h2">AI recommendations</h2>
          <div className="rt-kpi-val is-accent">{fmtInt(data?.recommendation_count)}</div>
          <div className="rt-sub">ai_module.case_recommendation</div>
        </div>
        <div className="rt-card">
          <h2 className="rt-h2">Logged reviews</h2>
          <div className="rt-kpi-val is-success">{fmtInt(data?.review_count)}</div>
          <div className="rt-sub">ai_module.case_review</div>
        </div>
      </section>

      <div className="rt-grid rt-g2">
        <div className="rt-card">
          <h2 className="rt-h2">Recent pipeline updates</h2>
          {(pipe.updates || []).length === 0 ? (
            <div className="rt-sub">Pipeline update history unavailable.</div>
          ) : (
            <div className="rt-table-wrap">
              <table className="rt-table">
                <thead>
                  <tr>
                    <th>Update ID</th>
                    <th>Created</th>
                    <th>State</th>
                  </tr>
                </thead>
                <tbody>
                  {pipe.updates.map((u) => (
                    <tr key={u.update_id}>
                      <td style={{ fontFamily: "var(--mono)", fontSize: 12 }}>
                        {String(u.update_id).slice(0, 12)}…
                      </td>
                      <td className="rt-sub">{fmtTimestamp(u.creation_time)}</td>
                      <td><StatusPill status={u.state} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="rt-card">
          <h2 className="rt-h2">Evidence breakdown · case_evidence</h2>
          <div className="rt-table-wrap">
            <table className="rt-table">
              <thead>
                <tr>
                  <th>Type</th>
                  <th className="is-num">Items</th>
                  <th className="is-num">Customers</th>
                </tr>
              </thead>
              <tbody>
                {evSummary.map((r) => (
                  <tr key={r.evidence_type}>
                    <td><strong>{r.evidence_type}</strong></td>
                    <td className="is-num">{fmtInt(r.item_count)}</td>
                    <td className="is-num">{fmtInt(r.customer_count)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div className="rt-card">
        <h2 className="rt-h2">Workflow RACI matrix · ontology/domain.yml</h2>
        <div className="rt-table-wrap">
          <table className="rt-table">
            <thead>
              <tr>
                <th>#</th>
                <th>Step</th>
                <th>Kind</th>
                <th>CCO</th>
                <th>Model Owner</th>
                <th>KAM</th>
                <th>Retention Lead</th>
              </tr>
            </thead>
            <tbody>
              {raci.map((s) => (
                <tr key={s.step}>
                  <td className="rt-sub">{s.step}</td>
                  <td><strong>{s.name}</strong></td>
                  <td><span className="rt-tag">{s.kind}</span></td>
                  <td>{s.cco}</td>
                  <td>{s.ds}</td>
                  <td>{s.kam}</td>
                  <td>{s.lead}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
