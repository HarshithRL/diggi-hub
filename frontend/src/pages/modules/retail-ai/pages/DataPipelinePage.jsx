import { useEffect, useMemo, useState } from "react";
import { retailAi } from "../../../../api/index.js";
import { ErrorPanel, LoadingGrid, StatusPill } from "../components/Badges.jsx";
import PageHead from "../components/PageHead.jsx";
import { fmtCompactInt, fmtInt, fmtPct, fmtTimestamp } from "../format.js";
import { useRetailAI, useRetailQuery } from "../store.jsx";

function computeRelated(edges, selectedId) {
  if (!selectedId) return { upstream: new Set(), downstream: new Set() };
  const upAdj = {};
  const dnAdj = {};
  edges.forEach(([s, d]) => {
    (dnAdj[s] = dnAdj[s] || []).push(d);
    (upAdj[d] = upAdj[d] || []).push(s);
  });

  const walk = (start, adj) => {
    const seen = new Set();
    const stack = [...(adj[start] || [])];
    while (stack.length) {
      const cur = stack.pop();
      if (seen.has(cur)) continue;
      seen.add(cur);
      (adj[cur] || []).forEach((nxt) => stack.push(nxt));
    }
    return seen;
  };

  return { upstream: walk(selectedId, upAdj), downstream: walk(selectedId, dnAdj) };
}

export default function DataPipelinePage() {
  const { setLastHeaderMeta } = useRetailAI();
  const { data, meta, loading, refreshing, error, refresh } = useRetailQuery(
    (opts) => retailAi.dataLineagePage(opts),
    [],
  );

  const [selectedNodeId, setSelectedNodeId] = useState("mv_churn_risk");
  const [dqTab, setDqTab] = useState("sources");
  const [hideExpectedSparse, setHideExpectedSparse] = useState(true);
  const [colFilter, setColFilter] = useState("");

  useEffect(() => {
    if (meta) setLastHeaderMeta(meta);
  }, [meta, setLastHeaderMeta]);

  const lineage = data?.lineage || {};
  const layers = lineage.layers || [];
  const nodes = lineage.nodes || [];
  const edges = lineage.edges || [];

  const nodesById = useMemo(() => {
    const map = {};
    nodes.forEach((n) => {
      map[n.id] = n;
    });
    return map;
  }, [nodes]);

  const related = useMemo(
    () => computeRelated(edges, selectedNodeId),
    [edges, selectedNodeId],
  );

  const selectedNode = nodesById[selectedNodeId] || nodes[0] || null;

  if (loading) {
    return (
      <div className="rt-page">
        <PageHead title="Data quality & lineage" />
        <LoadingGrid cards={4} />
      </div>
    );
  }
  if (error && !data) {
    return (
      <div className="rt-page">
        <PageHead title="Data quality & lineage" onRefresh={refresh} />
        <ErrorPanel message={error} onRetry={refresh} />
      </div>
    );
  }

  const kpi = data?.kpi || {};
  const sources = data?.sources || [];
  const fileQuality = data?.file_quality || [];
  const duplicates = data?.duplicates || [];
  const colProfile = data?.column_profile || [];
  const quarantine = data?.quarantine || [];
  const metricViews = data?.metric_views || [];
  const ont = data?.ontology_summary || {};

  const filteredCols = colProfile.filter((c) => {
    if (hideExpectedSparse && c.expected_sparse) return false;
    if (colFilter) {
      const q = colFilter.toLowerCase();
      return (
        c.source_system.toLowerCase().includes(q) ||
        c.entity.toLowerCase().includes(q) ||
        c.column_name.toLowerCase().includes(q)
      );
    }
    return true;
  });

  const nodesByLayer = {};
  layers.forEach((l) => {
    nodesByLayer[l.id] = [];
  });
  nodes.forEach((n) => {
    if (!nodesByLayer[n.layer]) nodesByLayer[n.layer] = [];
    nodesByLayer[n.layer].push(n);
  });

  const directUp = edges.filter(([, d]) => d === selectedNode?.id).map(([s]) => nodesById[s]).filter(Boolean);
  const directDown = edges.filter(([s]) => s === selectedNode?.id).map(([, d]) => nodesById[d]).filter(Boolean);

  return (
    <div className="rt-page">
      <PageHead
        title="Data quality & lineage"
        subtitle={`Pipeline ${lineage.pipeline?.name || "northvale_bronze_silver_dq"} · curated schema: harshith_r.${lineage.live_silver_schema || "sliver"}`}
        meta={meta}
        onRefresh={refresh}
        refreshing={refreshing}
      />

      {/* Top Health Strip */}
      <section className="rt-grid rt-g4" aria-label="Data quality summary">
        <div className="rt-card">
          <h2 className="rt-h2">Sources passing</h2>
          <div className="rt-kpi-val is-success">
            {fmtInt(kpi.sources_pass)} / {sources.length || 17}
          </div>
          <div className="rt-sub">
            {kpi.sources_under || 0} under · {kpi.sources_over || 0} over
          </div>
        </div>
        <div className="rt-card">
          <h2 className="rt-h2">Files ingested</h2>
          <div className="rt-kpi-val">{fmtInt(kpi.total_files)}</div>
          <div className="rt-sub">
            {fmtCompactInt(kpi.total_rows)} rows · {fmtTimestamp(kpi.latest_ingested_at)}
          </div>
        </div>
        <div className="rt-card">
          <h2 className="rt-h2">Pre-dedupe duplicates</h2>
          <div className={`rt-kpi-val ${kpi.duplicate_tables ? "is-accent" : "is-success"}`}>
            {fmtInt(kpi.duplicate_tables)}
          </div>
          <div className="rt-sub">tables flagged (deduped in sliver)</div>
        </div>
        <div className="rt-card">
          <h2 className="rt-h2">Quarantined rows</h2>
          <div className={`rt-kpi-val ${kpi.quarantine_rows ? "is-danger" : "is-success"}`}>
            {fmtInt(kpi.quarantine_rows)}
          </div>
          <div className="rt-sub">sliver.quarantine · {kpi.unexpected_high_nulls || 0} unexpected high-null cols</div>
        </div>
      </section>

      <div className="rt-note">
        <strong>Lineage governance:</strong> <code>system.access.table_lineage</code> is restricted in this workspace,
        so end-to-end lineage is driven declaratively by <code>ontology/lineage.yml</code> ({nodes.length} nodes ·{" "}
        {edges.length} acyclic edges) and enriched live from Unity Catalog DQ views. Ontology validation:{" "}
        <strong>{ont.valid ? "PASS" : `${ont.validation_errors?.length} errors`}</strong> ({ont.entity_types} types ·{" "}
        {ont.relations} relations).
      </div>

      {/* Interactive End-to-End Lineage Explorer */}
      <div className="rt-card">
        <div className="rt-row" style={{ marginBottom: 10 }}>
          <h2 className="rt-h2 rt-grow" style={{ marginBottom: 0 }}>
            End-to-end lineage explorer (click any node to trace upstream &amp; downstream)
          </h2>
          <span className="rt-tag is-info">Upstream: {related.upstream.size}</span>
          <span className="rt-tag is-ok">Downstream: {related.downstream.size}</span>
        </div>

        <div className="rt-lineage-layout">
          <div className="rt-lineage-scroll">
            <div className="rt-lineage-grid">
              {layers.map((layer) => (
                <div key={layer.id} className="rt-lineage-col">
                  <div className="rt-lineage-col-head">{layer.label}</div>
                  <div className="rt-lineage-col-body">
                    {(nodesByLayer[layer.id] || []).map((node) => {
                      const isSel = selectedNode?.id === node.id;
                      const isUp = related.upstream.has(node.id);
                      const isDn = related.downstream.has(node.id);
                      const dimmed = selectedNode && !isSel && !isUp && !isDn;
                      const liveStatus = node.live?.status;
                      return (
                        <button
                          key={node.id}
                          type="button"
                          className={`rt-lnode ${isSel ? "is-sel" : ""} ${isUp ? "is-up" : ""} ${isDn ? "is-dn" : ""} ${dimmed ? "is-dim" : ""}`}
                          onClick={() => setSelectedNodeId(node.id)}
                        >
                          <span className="rt-lnode-title">{node.label}</span>
                          {liveStatus ? (
                            <span
                              className={`rt-lnode-dot ${
                                liveStatus === "PASS" ? "is-ok" : liveStatus === "QUARANTINED" ? "is-warn" : "is-bad"
                              }`}
                              title={`${liveStatus}${node.live?.rows_landed != null ? ` · ${fmtInt(node.live.rows_landed)} rows` : ""}`}
                            />
                          ) : null}
                        </button>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {selectedNode ? (
            <aside className="rt-lineage-inspector" aria-label="Selected lineage node details">
              <div className="rt-eyebrow">{selectedNode.layer} · {selectedNode.kind}</div>
              <h3 style={{ margin: "4px 0 6px", fontSize: 16, wordBreak: "break-word" }}>{selectedNode.label}</h3>
              {selectedNode.uc_name ? (
                <div style={{ fontFamily: "var(--mono)", fontSize: 11.5, color: "var(--muted)", marginBottom: 8 }}>
                  {selectedNode.uc_name}
                </div>
              ) : null}
              {selectedNode.description ? (
                <p style={{ margin: "0 0 10px", fontSize: 12.8, lineHeight: 1.45 }}>{selectedNode.description}</p>
              ) : null}

              {selectedNode.live ? (
                <div className="rt-ev" style={{ marginBottom: 10 }}>
                  <div className="rt-row" style={{ gap: 6, marginBottom: 4 }}>
                    <StatusPill status={selectedNode.live.status} />
                    {selectedNode.live.has_duplicates ? (
                      <span className="rt-tag is-warn">{fmtInt(selectedNode.live.duplicate_rows)} dups</span>
                    ) : null}
                  </div>
                  <div className="rt-sub">
                    Rows: <strong>{fmtInt(selectedNode.live.rows_landed)}</strong>
                    {selectedNode.live.expected_rows != null
                      ? ` / ${fmtInt(selectedNode.live.expected_rows)} expected`
                      : ""}
                  </div>
                  {selectedNode.live.file_count != null ? (
                    <div className="rt-sub">Files: {fmtInt(selectedNode.live.file_count)}</div>
                  ) : null}
                  {selectedNode.live.last_ingested_at ? (
                    <div className="rt-sub">Ingested: {fmtTimestamp(selectedNode.live.last_ingested_at)}</div>
                  ) : null}
                </div>
              ) : null}

              <div className="rt-h2" style={{ marginTop: 8 }}>Direct upstream ({directUp.length})</div>
              <div className="rt-row" style={{ gap: 4 }}>
                {directUp.length === 0 ? (
                  <span className="rt-sub">Source root</span>
                ) : (
                  directUp.map((n) => (
                    <button key={n.id} type="button" className="rt-ev-chip" onClick={() => setSelectedNodeId(n.id)}>
                      {n.label}
                    </button>
                  ))
                )}
              </div>

              <div className="rt-h2 rt-mt-sm">Direct downstream ({directDown.length})</div>
              <div className="rt-row" style={{ gap: 4 }}>
                {directDown.length === 0 ? (
                  <span className="rt-sub">Terminal persona view</span>
                ) : (
                  directDown.map((n) => (
                    <button key={n.id} type="button" className="rt-ev-chip" onClick={() => setSelectedNodeId(n.id)}>
                      {n.label}
                    </button>
                  ))
                )}
              </div>
            </aside>
          ) : null}
        </div>
      </div>

      {/* Tabbed DQ Deep-Dive */}
      <div className="rt-card">
        <div className="rt-row" style={{ marginBottom: 12, justifyContent: "space-between" }}>
          <div className="rt-seg-group" role="tablist" aria-label="Data quality tabs">
            {[
              ["sources", `Sources (${sources.length})`],
              ["dups", `Duplicates & files (${duplicates.length})`],
              ["columns", `Column nulls (${filteredCols.length})`],
              ["quarantine", `Quarantine (${quarantine.length})`],
              ["metric_views", `Metric views (${metricViews.length})`],
            ].map(([id, label]) => (
              <button
                key={id}
                type="button"
                role="tab"
                aria-selected={dqTab === id}
                className={`rt-seg-btn ${dqTab === id ? "is-on" : ""}`}
                onClick={() => setDqTab(id)}
              >
                {label}
              </button>
            ))}
          </div>

          {dqTab === "columns" ? (
            <div className="rt-row" style={{ gap: 8 }}>
              <input
                type="search"
                className="rt-input"
                placeholder="Filter table or column…"
                value={colFilter}
                onChange={(e) => setColFilter(e.target.value)}
                style={{ width: 185 }}
              />
              <label className="rt-row rt-sub" style={{ gap: 6, cursor: "pointer" }}>
                <input
                  type="checkbox"
                  checked={hideExpectedSparse}
                  onChange={(e) => setHideExpectedSparse(e.target.checked)}
                />
                Hide expected-sparse
              </label>
            </div>
          ) : null}
        </div>

        {dqTab === "sources" ? (
          <div className="rt-table-wrap">
            <table className="rt-table">
              <thead>
                <tr>
                  <th>System</th>
                  <th>Entity</th>
                  <th>Bronze table</th>
                  <th className="is-num">Files</th>
                  <th className="is-num">Landed</th>
                  <th className="is-num">Expected</th>
                  <th className="is-num">Delta</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {sources.map((s) => (
                  <tr key={`${s.source_system}.${s.entity}`}>
                    <td><strong>{s.source_system}</strong></td>
                    <td>{s.entity}</td>
                    <td style={{ fontFamily: "var(--mono)", fontSize: 12 }}>{s.bronze_table}</td>
                    <td className="is-num">{fmtInt(s.file_count)}</td>
                    <td className="is-num">{fmtInt(s.rows_landed)}</td>
                    <td className="is-num">{fmtInt(s.expected_rows)}</td>
                    <td className="is-num">{fmtInt(s.row_delta)}</td>
                    <td><StatusPill status={s.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}

        {dqTab === "dups" ? (
          <div className="rt-stack">
            <div className="rt-row">
              {fileQuality.map((fq) => (
                <StatusPill
                  key={fq.quality_status}
                  status={fq.quality_status}
                  label={`${fq.quality_status}: ${fmtInt(fq.file_count)} files (${fmtCompactInt(fq.total_rows)} rows · ${fmtInt(fq.rescued_rows)} rescued)`}
                />
              ))}
            </div>
            <div className="rt-table-wrap">
              <table className="rt-table">
                <thead>
                  <tr>
                    <th>Bronze table</th>
                    <th>Business keys</th>
                    <th className="is-num">Total rows</th>
                    <th className="is-num">Distinct keys</th>
                    <th className="is-num">Duplicate est.</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {duplicates.map((d) => (
                    <tr key={d.bronze_table}>
                      <td style={{ fontFamily: "var(--mono)", fontSize: 12 }}><strong>{d.bronze_table}</strong></td>
                      <td className="rt-sub">{d.business_keys}</td>
                      <td className="is-num">{fmtInt(d.total_rows)}</td>
                      <td className="is-num">{fmtInt(d.distinct_key_combos)}</td>
                      <td className="is-num"><strong>{fmtInt(d.duplicate_row_estimate)}</strong></td>
                      <td>
                        <StatusPill
                          status={d.has_duplicates ? "WARN" : "PASS"}
                          label={d.has_duplicates ? "PRE-DEDUPE DUPS" : "UNIQUE"}
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        ) : null}

        {dqTab === "columns" ? (
          <div className="rt-table-wrap">
            <table className="rt-table">
              <thead>
                <tr>
                  <th>Source</th>
                  <th>Column</th>
                  <th className="is-num">Nulls</th>
                  <th className="is-num">Null rate</th>
                  <th>Classification</th>
                </tr>
              </thead>
              <tbody>
                {filteredCols.slice(0, 80).map((c) => (
                  <tr key={`${c.source_system}.${c.entity}.${c.column_name}`}>
                    <td className="rt-sub">{c.source_system}.{c.entity}</td>
                    <td style={{ fontFamily: "var(--mono)", fontSize: 12 }}><strong>{c.column_name}</strong></td>
                    <td className="is-num">{fmtInt(c.null_count)}</td>
                    <td className="is-num">{fmtPct(c.null_rate, 1)}</td>
                    <td>
                      {c.expected_sparse ? (
                        <span className="rt-tag" title={c.expected_reason}>expected sparse</span>
                      ) : (
                        <StatusPill status={c.severity} />
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}

        {dqTab === "quarantine" ? (
          <div className="rt-table-wrap">
            <table className="rt-table">
              <thead>
                <tr>
                  <th>Source table</th>
                  <th>Rule</th>
                  <th className="is-num">Rows</th>
                  <th>Latest</th>
                </tr>
              </thead>
              <tbody>
                {quarantine.map((q) => (
                  <tr key={`${q.source_table}-${q.rule}`}>
                    <td style={{ fontFamily: "var(--mono)", fontSize: 12 }}><strong>{q.source_table}</strong></td>
                    <td>{q.rule}</td>
                    <td className="is-num"><strong>{fmtInt(q.quarantined_rows)}</strong></td>
                    <td className="rt-sub">{fmtTimestamp(q.latest_quarantined_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}

        {dqTab === "metric_views" ? (
          <div className="rt-grid rt-g2">
            {metricViews.map((mv) => (
              <div key={mv.id} className="rt-ev">
                <div className="rt-row" style={{ gap: 6 }}>
                  <strong style={{ fontFamily: "var(--mono)", fontSize: 12.5 }}>{mv.uc_name}</strong>
                  <span className="rt-tag is-info">metric view</span>
                </div>
                <div className="rt-sub rt-mt-sm">Grain: {mv.grain}</div>
                <div className="rt-mt-sm">
                  <div className="rt-sub"><strong>Dimensions:</strong> {mv.dimensions.map(([, src]) => src).join(" · ")}</div>
                  <div className="rt-sub"><strong>Measures:</strong> {mv.measures.map(([, src]) => src).join(" · ")}</div>
                </div>
              </div>
            ))}
          </div>
        ) : null}
      </div>
    </div>
  );
}
