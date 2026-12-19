import { useEffect } from "react";
import { retailAi } from "../../../../api/index.js";
import { EmptyPanel, ErrorPanel, LoadingGrid, StatusPill } from "../components/Badges.jsx";
import PageHead from "../components/PageHead.jsx";
import { fmtInt, fmtTimestamp } from "../format.js";
import { useRetailAI, useRetailQuery } from "../store.jsx";

export default function AuditPage() {
  const { setLastHeaderMeta } = useRetailAI();
  const { data, meta, loading, refreshing, error, refresh } = useRetailQuery(
    (opts) => retailAi.auditPage(opts),
    [],
  );

  useEffect(() => {
    if (meta) setLastHeaderMeta(meta);
  }, [meta, setLastHeaderMeta]);

  if (loading) {
    return (
      <div className="rt-page">
        <PageHead title="Governance & audit" />
        <LoadingGrid cards={4} />
      </div>
    );
  }
  if (error && !data) {
    return (
      <div className="rt-page">
        <PageHead title="Governance & audit" onRefresh={refresh} />
        <ErrorPanel message={error} onRetry={refresh} />
      </div>
    );
  }

  const reviews = data?.reviews || [];
  const stats = data?.stats || {};
  const guardrails = data?.guardrails || [];

  return (
    <div className="rt-page">
      <PageHead
        title="Governance & audit"
        subtitle="Human review trail · ai_module.case_review"
        meta={meta}
        onRefresh={refresh}
        refreshing={refreshing}
      />

      <section className="rt-grid rt-g4">
        <div className="rt-card">
          <h2 className="rt-h2">Pending</h2>
          <div className="rt-kpi-val is-accent">{fmtInt(stats.pending)}</div>
        </div>
        <div className="rt-card">
          <h2 className="rt-h2">Approved</h2>
          <div className="rt-kpi-val is-success">{fmtInt(stats.approved)}</div>
        </div>
        <div className="rt-card">
          <h2 className="rt-h2">Edited</h2>
          <div className="rt-kpi-val">{fmtInt(stats.edited)}</div>
        </div>
        <div className="rt-card">
          <h2 className="rt-h2">Rejected</h2>
          <div className="rt-kpi-val is-danger">{fmtInt(stats.rejected)}</div>
        </div>
      </section>

      <div className="rt-grid rt-g2">
        <div className="rt-card">
          <h2 className="rt-h2">Review decision audit log</h2>
          {reviews.length === 0 ? (
            <EmptyPanel
              title="No review decisions recorded yet"
              detail="Approve, edit, or reject a recommendation in Review queue to append to harshith_r.ai_module.case_review."
            />
          ) : (
            <div className="rt-table-wrap">
              <table className="rt-table">
                <thead>
                  <tr>
                    <th>When</th>
                    <th>Account</th>
                    <th>Decision</th>
                    <th>Reviewer</th>
                    <th>Note</th>
                  </tr>
                </thead>
                <tbody>
                  {reviews.map((rv, idx) => (
                    <tr key={`${rv.customer_id}-${rv.reviewed_at}-${idx}`}>
                      <td className="rt-sub" style={{ whiteSpace: "nowrap" }}>{fmtTimestamp(rv.reviewed_at)}</td>
                      <td style={{ fontFamily: "var(--mono)", fontSize: 12 }}>{rv.customer_id}</td>
                      <td><StatusPill status={rv.decision} /></td>
                      <td>{rv.reviewer}</td>
                      <td className="rt-sub">{rv.reviewer_note || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="rt-card">
          <h2 className="rt-h2">Active guardrails · ontology/domain.yml</h2>
          <div className="rt-table-wrap">
            <table className="rt-table">
              <thead>
                <tr>
                  <th>Risk</th>
                  <th>Control</th>
                </tr>
              </thead>
              <tbody>
                {guardrails.map((g) => (
                  <tr key={g.risk}>
                    <td><strong>{g.risk}</strong></td>
                    <td className="rt-sub">{g.control}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
