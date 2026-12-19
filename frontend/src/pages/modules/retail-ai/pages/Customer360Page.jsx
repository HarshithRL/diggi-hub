import { useEffect } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { retailAi } from "../../../../api/index.js";
import { EmptyPanel, ErrorPanel, EvidenceChip, LoadingGrid, RiskPill, StatusPill } from "../components/Badges.jsx";
import { DivergingBar, OrderBars } from "../components/Charts.jsx";
import PageHead from "../components/PageHead.jsx";
import { BASE_PATH } from "../data.js";
import { fmtEur, fmtPctInt, fmtRatio, fmtTimestamp, humanizeAction, humanizeCustomerType } from "../format.js";
import { useRetailAI, useRetailQuery } from "../store.jsx";

export default function Customer360Page() {
  const { customerId } = useParams();
  const navigate = useNavigate();
  const {
    selectedId,
    setSelectedId,
    setOpenProposalId,
    highlightedEv,
    highlightEvidence,
    setLastHeaderMeta,
  } = useRetailAI();

  const targetId = customerId || selectedId || "";
  const { data, meta, loading, refreshing, error, refresh } = useRetailQuery(
    (opts) => retailAi.c360Page(targetId, opts),
    [targetId],
  );

  useEffect(() => {
    if (customerId) setSelectedId(customerId);
  }, [customerId, setSelectedId]);

  useEffect(() => {
    if (meta) setLastHeaderMeta(meta);
  }, [meta, setLastHeaderMeta]);

  if (loading) {
    return (
      <div className="rt-page">
        <PageHead title="Customer 360" />
        <LoadingGrid cards={3} />
      </div>
    );
  }
  if (error && !data) {
    return (
      <div className="rt-page">
        <PageHead title="Customer 360" onRefresh={refresh} />
        <ErrorPanel message={error} onRetry={refresh} />
      </div>
    );
  }

  const p = data?.profile;
  if (!p) {
    return (
      <div className="rt-page">
        <PageHead title="Customer 360" onRefresh={refresh} />
        <EmptyPanel
          title="Account not found in case profile"
          detail="Customer 360 covers High/Medium worklist accounts. Pick one from the Worklist."
        />
        <button type="button" className="rt-btn-ghost" onClick={() => navigate(`${BASE_PATH}/worklist`)}>
          Back to Worklist
        </button>
      </div>
    );
  }

  const drivers = data?.drivers || [];
  const evidence = data?.evidence || [];
  const orders = data?.orders_monthly || [];
  const rec = data?.recommendation;
  const reviews = data?.reviews || [];
  const matchedRules = data?.matched_rules || [];
  const maxAbs = Math.max(...drivers.map((d) => Math.abs(Number(d.shap_value) || 0)), 0.01);

  return (
    <div className="rt-page">
      <PageHead
        title={p.customer_name}
        subtitle={`${p.customer_id} · ${humanizeCustomerType(p.customer_type)} · ${p.region || "—"}`}
        meta={meta}
        onRefresh={refresh}
        refreshing={refreshing}
      >
        <button type="button" className="rt-btn-ghost" onClick={() => navigate(`${BASE_PATH}/worklist`)}>
          ← Worklist
        </button>
      </PageHead>

      <div className="rt-grid rt-g2">
        <div className="rt-card">
          <div className="rt-sub">
            {p.tier || "—"} · {p.am_name || "Unassigned AM"} · Plant {p.shipping_plant || "—"} {p.plant_name ? `(${p.plant_name})` : ""}
          </div>

          <div className="rt-grid rt-g3 rt-mt">
            <div>
              <div className="rt-sub">Churn probability</div>
              <div className="rt-kpi-val">{fmtPctInt(p.churn_probability)}</div>
              <div style={{ marginTop: 4 }}><RiskPill band={p.risk_band} /></div>
            </div>
            <div>
              <div className="rt-sub">Revenue at risk</div>
              <div className="rt-kpi-val is-danger">{fmtEur(p.revenue_at_risk_eur)}</div>
              <div className="rt-sub">of {fmtEur(p.annual_revenue_eur)} / yr</div>
            </div>
            <div>
              <div className="rt-sub">Overdue / Open quotes</div>
              <div className="rt-kpi-val" style={{ fontSize: 22 }}>{fmtEur(p.overdue_amount_eur)}</div>
              <div className="rt-sub">Quotes {fmtEur(p.open_quote_value_eur)}</div>
            </div>
          </div>

          <div className="rt-row rt-mt-sm">
            <span className="rt-tag">Theme: {p.top_theme}</span>
            <span className="rt-tag">Rank #{p.priority_rank ?? "—"}</span>
            <span className="rt-tag">Late 90d: {fmtPctInt(p.customer_late_rate_90d)}</span>
            {p.rebate_agreement ? <span className="rt-tag is-ok">Rebate active</span> : null}
          </div>

          <h2 className="rt-h2 rt-mt">Order value (monthly · sliver.fact_sales_order)</h2>
          <OrderBars series={orders} />
          <div className="rt-sub">Highlighted bars = most recent 3 months.</div>

          <h2 className="rt-h2 rt-mt">SHAP drivers · gold.mart_case_drivers</h2>
          {drivers.length === 0 ? (
            <div className="rt-sub">No SHAP explanation rows stored.</div>
          ) : (
            drivers.map((d) => (
              <DivergingBar
                key={`${d.rank}-${d.feature}`}
                name={d.feature}
                value={d.shap_value}
                maxAbs={maxAbs}
                right={fmtRatio(d.shap_value, 2)}
              />
            ))
          )}
          <div className="rt-sub">Red raises risk · green lowers risk (log-odds contribution).</div>
        </div>

        <div className="rt-stack">
          <div className="rt-card">
            <div className="rt-row" style={{ marginBottom: 6 }}>
              <h2 className="rt-h2 rt-grow" style={{ marginBottom: 0 }}>
                AI recommendation · ai_module.case_recommendation
              </h2>
              {rec ? <StatusPill status={rec.review_status} /> : null}
            </div>
            {rec ? (
              <>
                <p style={{ margin: "0 0 8px", lineHeight: 1.55 }}>{rec.recommendation_text}</p>
                <div className="rt-row">
                  <span className="rt-tag is-info">{rec.action_label || humanizeAction(rec.suggested_action)}</span>
                  <span className="rt-tag">{rec.primary_rule}</span>
                  <span className="rt-sub">{rec.model_name}</span>
                </div>
                {rec.cited_ids?.length ? (
                  <div className="rt-row rt-mt-sm">
                    <span className="rt-sub">Cited:</span>
                    {rec.cited_ids.map((eid) => (
                      <EvidenceChip key={eid} id={eid} onClick={highlightEvidence} />
                    ))}
                  </div>
                ) : null}
                <div className="rt-row rt-mt-sm">
                  <button
                    type="button"
                    className="rt-btn-ghost"
                    onClick={() => {
                      setOpenProposalId(rec.customer_id);
                      navigate(`${BASE_PATH}/review`);
                    }}
                  >
                    Open in Review queue
                  </button>
                </div>
              </>
            ) : (
              <div className="rt-sub">
                Not in the top-50 automated recommendation batch. Matched playbook guidance shown below.
              </div>
            )}
          </div>

          <div className="rt-card">
            <h2 className="rt-h2">Evidence pack · ai_module.case_evidence ({evidence.length})</h2>
            {evidence.length === 0 ? (
              <div className="rt-sub">No evidence pack generated for this account.</div>
            ) : (
              <div style={{ maxHeight: 280, overflowY: "auto", paddingRight: 4 }}>
                {evidence.map((e) => (
                  <div
                    key={e.evidence_id}
                    id={`rt-ev-${e.evidence_id}`}
                    className={`rt-ev ${highlightedEv === e.evidence_id ? "is-hl" : ""}`}
                  >
                    <div className="rt-row" style={{ gap: 6 }}>
                      <strong>{e.evidence_id}</strong>
                      <span className="rt-tag">{e.evidence_type}</span>
                      {e.theme ? <span className="rt-sub">{e.theme}</span> : null}
                    </div>
                    <div style={{ fontSize: 13, marginTop: 3 }}>{e.evidence_text}</div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="rt-card">
            <h2 className="rt-h2">Matched playbook &amp; review history</h2>
            {matchedRules.map((r) => (
              <div key={r.id} className="rt-ev">
                <strong>{r.id}</strong> {r.title}
                <div className="rt-sub">{r.owner} · {humanizeAction(r.action_code)}</div>
              </div>
            ))}
            {reviews.length > 0 ? (
              <div className="rt-mt-sm">
                {reviews.map((rv, idx) => (
                  <div key={idx} className="rt-row" style={{ gap: 8, margin: "4px 0" }}>
                    <StatusPill status={rv.decision} />
                    <span className="rt-sub">{rv.reviewer} · {fmtTimestamp(rv.reviewed_at)}</span>
                    {rv.reviewer_note ? <span style={{ fontSize: 12.5 }}>{rv.reviewer_note}</span> : null}
                  </div>
                ))}
              </div>
            ) : (
              <div className="rt-sub rt-mt-sm">No human review decisions logged yet.</div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
