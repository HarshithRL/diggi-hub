import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { retailAi } from "../../../../api/index.js";
import { EmptyPanel, ErrorPanel, EvidenceChip, LoadingGrid, RiskPill, StatusPill } from "../components/Badges.jsx";
import PageHead from "../components/PageHead.jsx";
import { BASE_PATH } from "../data.js";
import { fmtEur, fmtPctInt, fmtTimestamp, humanizeAction } from "../format.js";
import { useRetailAI, useRetailQuery } from "../store.jsx";

const REJECT_REASONS = [
  "Action does not fit this account",
  "Evidence is weak or outdated",
  "Customer already contacted",
  "Contract or dispute issue",
];

export default function ReviewQueuePage() {
  const navigate = useNavigate();
  const {
    openProposalId,
    setOpenProposalId,
    setSelectedId,
    setPendingCount,
    setLastHeaderMeta,
    showToast,
  } = useRetailAI();

  const { data, meta, loading, refreshing, error, refresh } = useRetailQuery(
    (opts) => retailAi.reviewPage(opts),
    [],
  );

  const [filterStatus, setFilterStatus] = useState("All");
  const [editing, setEditing] = useState(false);
  const [editText, setEditText] = useState("");
  const [rejecting, setRejecting] = useState(false);
  const [rejectReason, setRejectReason] = useState(REJECT_REASONS[0]);
  const [submitting, setSubmitting] = useState(false);

  const recs = data?.recommendations || [];
  useEffect(() => {
    if (meta) setLastHeaderMeta(meta);
    if (data) setPendingCount(recs.filter((r) => r.review_status === "pending").length);
  }, [data, meta, recs, setPendingCount, setLastHeaderMeta]);

  const filtered = recs.filter((r) => {
    if (filterStatus === "All") return true;
    if (filterStatus === "Pending") return r.review_status === "pending";
    if (filterStatus === "Approved") return r.review_status.startsWith("approved");
    if (filterStatus === "Rejected") return r.review_status === "rejected";
    if (filterStatus === "Escalated") return Boolean(r.escalate);
    return true;
  });

  const active =
    (openProposalId && filtered.find((r) => r.customer_id === openProposalId)) ||
    filtered.find((r) => r.review_status === "pending") ||
    filtered[0];

  useEffect(() => {
    if (active) {
      setEditText(active.recommendation_text || "");
      setEditing(false);
      setRejecting(false);
      if (openProposalId !== active.customer_id) setOpenProposalId(active.customer_id);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active?.customer_id]);

  async function handleDecision(decision, note = "") {
    if (!active || submitting) return;
    setSubmitting(true);
    try {
      await retailAi.submitReview(active.customer_id, {
        as_of_date: active.as_of_date,
        decision,
        reviewer_note: note,
        recommendation_snapshot: active.recommendation_text,
      });
      showToast(`Decision '${decision}' persisted to ai_module.case_review`);
      setEditing(false);
      setRejecting(false);
      refresh();
    } catch (err) {
      showToast(err?.message || "Failed to save review decision.");
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) {
    return (
      <div className="rt-page">
        <PageHead title="Review queue" />
        <LoadingGrid cards={3} />
      </div>
    );
  }
  if (error && !data) {
    return (
      <div className="rt-page">
        <PageHead title="Review queue" onRefresh={refresh} />
        <ErrorPanel message={error} onRetry={refresh} />
      </div>
    );
  }

  return (
    <div className="rt-page">
      <PageHead
        title="Review queue"
        subtitle={`${recs.length} AI recommendations · writes to ${data?.review_table || "ai_module.case_review"}`}
        meta={meta}
        onRefresh={refresh}
        refreshing={refreshing}
      >
        <div className="rt-seg-group" role="tablist" aria-label="Filter proposals">
          {["All", "Pending", "Escalated", "Approved", "Rejected"].map((tab) => (
            <button
              key={tab}
              type="button"
              role="tab"
              aria-selected={filterStatus === tab}
              className={`rt-seg-btn ${filterStatus === tab ? "is-on" : ""}`}
              onClick={() => setFilterStatus(tab)}
            >
              {tab}
            </button>
          ))}
        </div>
      </PageHead>

      {!active ? (
        <EmptyPanel title="No proposals match this filter" detail="Switch tabs to inspect other proposals." />
      ) : (
        <div className="rt-grid rt-g-review">
          <aside className="rt-card is-tight" aria-label="Proposals from ai_module.case_recommendation">
            <h2 className="rt-h2" style={{ padding: "4px 6px 2px" }}>
              AI recommendations ({filtered.length})
            </h2>
            <div style={{ display: "flex", flexDirection: "column", gap: 4, maxHeight: 620, overflowY: "auto" }}>
              {filtered.map((r) => {
                const selected = r.customer_id === active.customer_id;
                return (
                  <div
                    key={r.customer_id}
                    role="button"
                    tabIndex={0}
                    className={`rt-prop-row ${selected ? "is-sel" : ""}`}
                    onClick={() => setOpenProposalId(r.customer_id)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        setOpenProposalId(r.customer_id);
                      }
                    }}
                  >
                    <div className="rt-row" style={{ gap: 6 }}>
                      <strong className="rt-grow" style={{ fontSize: 12.8 }}>
                        {r.customer_name}
                      </strong>
                      <StatusPill status={r.review_status} />
                    </div>
                    <div className="rt-sub" style={{ marginTop: 2 }}>
                      {fmtEur(r.revenue_at_risk_eur)} · {r.primary_rule}
                      {r.escalate ? (
                        <span style={{ color: "var(--danger)", fontWeight: 600 }}> · senior co-sign</span>
                      ) : null}
                    </div>
                  </div>
                );
              })}
            </div>
          </aside>

          <div className="rt-stack">
            <div className="rt-card">
              <div className="rt-row">
                <div className="rt-grow">
                  <h2 className="rt-h2" style={{ marginBottom: 4 }}>
                    {active.customer_name} · {active.customer_id}
                  </h2>
                  <div className="rt-sub">
                    {active.region || "—"} · {active.tier || "—"} · {active.am_name || "—"} ·{" "}
                    {fmtEur(active.annual_revenue_eur)}/yr · {fmtEur(active.revenue_at_risk_eur)} at risk
                  </div>
                </div>
                <RiskPill band={active.risk_band} label={fmtPctInt(active.churn_probability)} />
                <StatusPill status={active.review_status} />
                <button
                  type="button"
                  className="rt-btn-ghost"
                  onClick={() => {
                    setSelectedId(active.customer_id);
                    navigate(`${BASE_PATH}/c360/${active.customer_id}`);
                  }}
                >
                  Open C360
                </button>
              </div>

              {active.escalate ? (
                <div className="rt-note rt-mt-sm">
                  <strong>Escalation:</strong> {active.escalation_reason}. Senior co-sign required.
                </div>
              ) : null}

              <h2 className="rt-h2 rt-mt">Proposed action</h2>
              <div className="rt-ev">
                <div className="rt-row" style={{ gap: 6, marginBottom: 4 }}>
                  <span className="rt-tag is-info">{active.action_label || humanizeAction(active.suggested_action)}</span>
                  <span className="rt-tag">{active.primary_rule}</span>
                  <span className="rt-sub">Owner: {active.action_owner}</span>
                  <span className="rt-sub">Model: {active.model_name}</span>
                </div>
                <p style={{ margin: "6px 0 0", lineHeight: 1.55 }}>{active.recommendation_text}</p>
                {active.cited_ids?.length ? (
                  <div className="rt-row rt-mt-sm">
                    <span className="rt-sub">Verified citations:</span>
                    {active.cited_ids.map((eid) => (
                      <EvidenceChip
                        key={eid}
                        id={eid}
                        onClick={() => {
                          setSelectedId(active.customer_id);
                          navigate(`${BASE_PATH}/c360/${active.customer_id}`);
                        }}
                      />
                    ))}
                  </div>
                ) : null}
              </div>

              {editing ? (
                <div className="rt-mt-sm">
                  <textarea
                    className="rt-textarea"
                    value={editText}
                    onChange={(e) => setEditText(e.target.value)}
                    aria-label="Edit recommendation note"
                  />
                  <div className="rt-row rt-mt-sm">
                    <button
                      type="button"
                      className="rt-btn"
                      disabled={submitting || !editText.trim()}
                      onClick={() => handleDecision("edit", editText)}
                    >
                      {submitting ? "Saving…" : "Save edit & approve"}
                    </button>
                    <button type="button" className="rt-btn-ghost" onClick={() => setEditing(false)}>
                      Cancel
                    </button>
                  </div>
                </div>
              ) : rejecting ? (
                <div className="rt-mt-sm">
                  <div className="rt-row">
                    <select
                      className="rt-select"
                      value={rejectReason}
                      onChange={(e) => setRejectReason(e.target.value)}
                    >
                      {REJECT_REASONS.map((reason) => (
                        <option key={reason} value={reason}>
                          {reason}
                        </option>
                      ))}
                    </select>
                    <button
                      type="button"
                      className="rt-btn-danger"
                      disabled={submitting}
                      onClick={() => handleDecision("reject", rejectReason)}
                    >
                      {submitting ? "Saving…" : "Confirm reject"}
                    </button>
                    <button type="button" className="rt-btn-ghost" onClick={() => setRejecting(false)}>
                      Cancel
                    </button>
                  </div>
                </div>
              ) : (
                <div className="rt-row rt-mt">
                  <button
                    type="button"
                    className="rt-btn"
                    disabled={submitting}
                    onClick={() => handleDecision("approve", "")}
                  >
                    {submitting ? "Saving…" : "Approve"}
                  </button>
                  <button
                    type="button"
                    className="rt-btn-ghost"
                    disabled={submitting}
                    onClick={() => {
                      setEditText(active.recommendation_text || "");
                      setEditing(true);
                    }}
                  >
                    Edit &amp; approve
                  </button>
                  <button
                    type="button"
                    className="rt-btn-danger"
                    disabled={submitting}
                    onClick={() => setRejecting(true)}
                  >
                    Reject…
                  </button>
                </div>
              )}

              {active.latest_review ? (
                <div className="rt-sub rt-mt-sm">
                  Latest decision: <strong>{active.latest_review.decision}</strong> by{" "}
                  {active.latest_review.reviewer} at {fmtTimestamp(active.latest_review.reviewed_at)}
                  {active.latest_review.reviewer_note ? ` — "${active.latest_review.reviewer_note}"` : ""}
                </div>
              ) : null}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
