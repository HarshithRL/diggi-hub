import { useMemo, useState } from "react";
import { ArtifactBody } from "./artifactRenderers.jsx";

function allowedFor(actionName, reviewConfigs) {
  const cfg = (reviewConfigs || []).find((c) => c.action_name === actionName || c.actionName === actionName);
  return cfg?.allowed_decisions || cfg?.allowedDecisions || ["approve", "reject"];
}

function isDashboardEmit(row) {
  return row.name === "emit_artifact" && (row.args?.kind === "dashboard" || row.args?.kind === "Dashboard");
}

function DashboardEmitPreview({ args }) {
  const artifact = {
    id: "preview",
    kind: "dashboard",
    title: args?.title || "Dashboard",
    data: args?.data || {},
  };
  return (
    <div className="ax-interrupt-preview" aria-label="Dashboard preview">
      <ArtifactBody artifact={artifact} view="chart" />
    </div>
  );
}

/**
 * HITL review card for gated tool calls.
 * `interrupt`: { conversation_id, id, action_requests, review_configs }
 * `onDecide(decisions)` — one decision per action_request, in order.
 * `busy` — disable buttons while resume SSE is in flight.
 */
export default function InterruptCard({ interrupt, onDecide, busy = false, className = "" }) {
  const actions = interrupt?.action_requests || interrupt?.actionRequests || [];
  const reviews = interrupt?.review_configs || interrupt?.reviewConfigs || [];
  const [edits, setEdits] = useState({});
  const [argsOpen, setArgsOpen] = useState({});

  const rows = useMemo(
    () =>
      actions.map((action, index) => ({
        index,
        name: action.name || action.action_name || "tool",
        args: action.args || {},
        description: action.description || "",
        allowed: allowedFor(action.name || action.action_name, reviews),
      })),
    [actions, reviews],
  );

  if (!rows.length) return null;

  function decideAll(type, message) {
    if (busy) return;
    const decisions = rows.map((row) => {
      if (type === "edit") {
        let args = row.args;
        const raw = edits[row.index];
        if (typeof raw === "string" && raw.trim()) {
          try {
            args = JSON.parse(raw);
          } catch {
            args = row.args;
          }
        }
        return {
          type: "edit",
          edited_action: { name: row.name, args },
        };
      }
      if (type === "reject") {
        return { type: "reject", message: message || "Rejected by reviewer." };
      }
      return { type: "approve" };
    });
    onDecide?.(decisions);
  }

  return (
    <div className={`ax-interrupt ${className}`.trim()} role="region" aria-label="Tool approval required">
      <p className="ax-interrupt-title">Approval required</p>
      <div className="ax-interrupt-actions">
        {rows.map((row) => {
          const showDash = isDashboardEmit(row);
          const showArgs = Boolean(argsOpen[row.index]) || !showDash;
          return (
            <div key={`${row.name}-${row.index}`} className="ax-interrupt-action">
              <strong>{row.name}</strong>
              {row.description ? <p style={{ margin: "4px 0 0", fontSize: 12 }}>{row.description}</p> : null}
              {showDash ? <DashboardEmitPreview args={row.args} /> : null}
              {showDash ? (
                <button
                  type="button"
                  className="ax-interrupt-args-toggle"
                  onClick={() => setArgsOpen((prev) => ({ ...prev, [row.index]: !prev[row.index] }))}
                >
                  {showArgs ? "Hide args" : "Edit / view args"}
                </button>
              ) : null}
              {showArgs ? <pre>{JSON.stringify(row.args, null, 2)}</pre> : null}
              {row.allowed.includes("edit") && showArgs ? (
                <textarea
                  className="ax-interrupt-edit"
                  aria-label={`Edit arguments for ${row.name}`}
                  placeholder="Edit args as JSON"
                  defaultValue={JSON.stringify(row.args, null, 2)}
                  onChange={(e) => setEdits((prev) => ({ ...prev, [row.index]: e.target.value }))}
                  disabled={busy}
                />
              ) : null}
            </div>
          );
        })}
      </div>
      <div className="ax-interrupt-btns">
        <button type="button" className="is-approve" disabled={busy} onClick={() => decideAll("approve")}>
          Approve
        </button>
        {rows.some((r) => r.allowed.includes("edit")) ? (
          <button type="button" disabled={busy} onClick={() => decideAll("edit")}>
            Edit &amp; run
          </button>
        ) : null}
        <button type="button" disabled={busy} onClick={() => decideAll("reject")}>
          Reject
        </button>
      </div>
    </div>
  );
}
