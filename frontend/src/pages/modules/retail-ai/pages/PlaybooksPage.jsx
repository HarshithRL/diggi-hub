import { useEffect } from "react";
import { retailAi } from "../../../../api/index.js";
import { ErrorPanel, LoadingGrid } from "../components/Badges.jsx";
import PageHead from "../components/PageHead.jsx";
import { fmtInt, fmtPct, humanizeAction } from "../format.js";
import { useRetailAI, useRetailQuery } from "../store.jsx";

export default function PlaybooksPage() {
  const { rulesEnabled, toggleRule, setLastHeaderMeta } = useRetailAI();
  const { data, meta, loading, refreshing, error, refresh } = useRetailQuery(
    (opts) => retailAi.playbooksPage(opts),
    [],
  );

  useEffect(() => {
    if (meta) setLastHeaderMeta(meta);
  }, [meta, setLastHeaderMeta]);

  if (loading) {
    return (
      <div className="rt-page">
        <PageHead title="Playbooks" />
        <LoadingGrid cards={2} />
      </div>
    );
  }
  if (error && !data) {
    return (
      <div className="rt-page">
        <PageHead title="Playbooks" onRefresh={refresh} />
        <ErrorPanel message={error} onRetry={refresh} />
      </div>
    );
  }

  const rules = data?.rules || [];
  const escalations = data?.escalation_rules || [];

  return (
    <div className="rt-page">
      <PageHead
        title="Playbooks"
        subtitle="YAML-governed closed action menu · playbooks.yml"
        meta={meta}
        onRefresh={refresh}
        refreshing={refreshing}
      />

      <div className="rt-card">
        <h2 className="rt-h2">Approved retention rules (R1–R7 ↔ ai_module action codes)</h2>
        <div className="rt-table-wrap">
          <table className="rt-table">
            <thead>
              <tr>
                <th>Rule</th>
                <th>AI Action Code</th>
                <th>Action</th>
                <th>Trigger</th>
                <th>Owner</th>
                <th className="is-num">Save rate*</th>
                <th className="is-num">Live AI recs</th>
                <th>Active</th>
              </tr>
            </thead>
            <tbody>
              {rules.map((r) => {
                const enabled = rulesEnabled[r.id] ?? true;
                return (
                  <tr key={r.id}>
                    <td><strong>{r.id}</strong></td>
                    <td style={{ fontFamily: "var(--mono)", fontSize: 12 }}>
                      {humanizeAction(r.action_code)}
                    </td>
                    <td>{r.title}</td>
                    <td className="rt-sub">{r.trigger}</td>
                    <td>{r.owner}</td>
                    <td className="is-num">{fmtPct(r.illustrative_save_rate, 0)}</td>
                    <td className="is-num"><strong>{fmtInt(r.live_recommendation_count)}</strong></td>
                    <td>
                      <button
                        type="button"
                        className={`rt-btn-ghost ${enabled ? "is-on" : ""}`}
                        style={{ height: 30, padding: "0 12px", fontSize: 12 }}
                        onClick={() => toggleRule(r.id)}
                      >
                        {enabled ? "On" : "Off"}
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <div className="rt-sub rt-mt-sm">
          *Illustrative save rates pending longitudinal outcome tracking.
        </div>
      </div>

      <div className="rt-card">
        <h2 className="rt-h2">Escalation rules</h2>
        <ul className="rt-list">
          {escalations.map((e) => (
            <li key={e.id}>
              <strong>{e.id}:</strong> {e.label}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
