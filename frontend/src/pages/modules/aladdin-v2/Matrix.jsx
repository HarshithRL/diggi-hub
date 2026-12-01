import { Fragment, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { matrixPage } from "../../../api/aladdin-v2.js";
import { useAladdinV2PageSnapshot } from "./assistant/pageContext.jsx";
import PageHead from "./PageHead.jsx";
import { CONTEXT, MATRIX } from "./data.js";
import { PlantSwitch, SourceBadge, eur, usePlant, usePlantQuery } from "./plant.jsx";
import "./dashboard.css";

const MODES = [
  { id: "eur", label: "€ YTD" },
  { id: "pct", label: "% of matrix" },
  { id: "m2", label: "€ / good m²" },
];

function heat(v, max) {
  if (!v || v <= 0 || !max) return "heat-0";
  const r = v / max;
  if (r >= 0.5) return "heat-4";
  if (r >= 0.2) return "heat-3";
  if (r >= 0.06) return "heat-2";
  return "heat-1";
}

function fmt(v, mode, d) {
  if (v === undefined || v === null || Math.abs(v) < 0.5) return "–";
  if (mode === "pct") return `${((v / d.plant_total) * 100).toFixed(1)}%`;
  if (mode === "m2") return d.volume ? `€${(v / d.volume.good_m2).toFixed(3)}` : "–";
  return eur(v);
}

export default function Matrix() {
  const [plant, setPlant] = usePlant();
  const [state, setState] = useState({ status: "loading", data: null, error: null });

  useEffect(() => {
    let alive = true;
    setState((s) => ({ ...s, status: "loading", error: null }));
    matrixPage(plant)
      .then((data) => alive && setState({ status: "ready", data, error: null }))
      .catch((error) => alive && setState({ status: "error", data: null, error }));
    return () => {
      alive = false;
    };
  }, [plant]);

  if (state.status === "error") return <DemoMatrix error={state.error} />;
  const d = state.status === "ready" ? state.data : null;
  return (
    <div className="cd-page">
      <PageHead
        title={d ? d.title : "Cost-centre matrix"}
        division={d?.plant.division}
        plant={d?.plant.name}
        period={d ? `${d.period} · ${d.source.label}` : ""}
      >
        <PlantSwitch plants={d?.plants} plant={plant} onChange={setPlant} />
      </PageHead>
      {!d ? (
        <section className="cd-card">
          <p className="cd-card-hint">Loading the matrix…</p>
        </section>
      ) : (
        <MatrixBody d={d} />
      )}
    </div>
  );
}

function MatrixBody({ d }) {
  const q = usePlantQuery();
  const [mode, setMode] = useState("eur");
  useAladdinV2PageSnapshot({ page_id: "matrix", ui: { mode } }, [mode]);
  const cols = d.columns;
  const live = d.source.kind === "databricks";
  const max = useMemo(
    () => Math.max(0, ...d.blocks.flatMap((b) => b.rows.flatMap((r) => cols.map((c) => r.cells[c.id] || 0)))),
    [d, cols],
  );
  const tied = Math.abs(d.tie.diff_eur) < 1;

  return (
    <>
      {d.source.live_error ? (
        <p className="cd-source-note">Live data unavailable, showing workbook values: {d.source.live_error}</p>
      ) : null}
      <p className="cd-source-note">
        {tied ? "Ties to " : "Differs from "}
        <Link className="cd-link" to={`/aladdin-v2/blocks${q}`}>
          Cost Blocks
        </Link>{" "}
        ({d.tie.blocks_scope}): matrix {eur(d.tie.matrix_eur, 2)} vs blocks {eur(d.tie.blocks_eur, 2)}
        {tied ? ", to the cent." : `, ${eur(d.tie.diff_eur)} apart.`} Every row is the same item as on Cost Blocks.
      </p>

      <dl className="cd-kpis cd-kpis-inline is-4">
        {d.kpis.map((k) => (
          <div key={k.label}>
            <dt>
              {k.label} <SourceBadge source={k.source} />
            </dt>
            <dd>
              {k.text ? (
                <span className="cd-kpi-text">{k.text}</span>
              ) : k.value_pct !== undefined ? (
                `${k.value_pct.toFixed(1)}%`
              ) : (
                eur(k.value)
              )}
              <span className="cd-kpi-sub">
                {k.text ? `${eur(k.value)} · ` : ""}
                {k.sub}
              </span>
            </dd>
          </div>
        ))}
      </dl>

      <section className="cd-card">
        <div className="cd-card-title">
          <h2>{live ? "Where cost sits × what kind of cost" : "Cost-centre totals (workbook)"}</h2>
          {live ? (
            <div className="cd-seg" role="group" aria-label="Matrix view">
              {MODES.map((o) => (
                <button
                  key={o.id}
                  type="button"
                  className={"cd-seg-btn" + (mode === o.id ? " on" : "")}
                  onClick={() => setMode(o.id)}
                  disabled={o.id === "m2" && !d.volume}
                  title={o.id === "m2" && d.volume ? d.volume.note : undefined}
                >
                  {o.label}
                </button>
              ))}
            </div>
          ) : null}
        </div>
        <p className="cd-card-hint">
          {live
            ? "Columns are L3 nodes of the Etex cost-element hierarchy (the workbook's 1000E… nodes). Energy, maintenance and labour include what the supporting centres redistribute. Credits & absorption is the gap between a work centre's costs and its activity credits."
            : "No live scope for this plant yet: rows are the workbook's Cost Blocks items, without a cost-type split."}
          {mode === "m2" && d.volume
            ? ` € per good m² uses ${(d.volume.good_m2 / 1e6).toFixed(2)}M good m² from the workbook.`
            : ""}
        </p>
        <div className="cd-table-wrap">
          <table className="cd-matrix">
            <thead>
              <tr>
                <th>Cost centre</th>
                {cols.map((c) => (
                  <th key={c.id} title={c.nodes.join(", ")}>
                    {c.name}
                  </th>
                ))}
                <th>Total</th>
                <th>% of matrix</th>
                <th>Cost Blocks</th>
              </tr>
            </thead>
            <tbody>
              {d.blocks.map((b) => (
                <Fragment key={b.id}>
                  <tr className="cd-matrix-block">
                    <td className="cc" colSpan={cols.length + 1}>
                      {b.step ? `${b.step} · ` : ""}
                      {b.name}
                    </td>
                    <td style={{ fontWeight: 700 }}>{fmt(b.total, mode, d)}</td>
                    <td>{b.pct_plant.toFixed(1)}%</td>
                    <td>{eur(b.blocks_eur)}</td>
                  </tr>
                  {b.rows.map((r) => (
                    <tr key={b.id + r.cell + r.name}>
                      <td
                        className="cc"
                        title={[
                          r.cell,
                          r.cost_centres.length ? `cost centres: ${r.cost_centres.join(", ")}` : null,
                          r.hierarchy.length ? `hierarchy: ${r.hierarchy.join(", ")}` : null,
                        ]
                          .filter(Boolean)
                          .join(" · ")}
                      >
                        {r.name}
                        <span>
                          {r.cost_centres.length ? r.cost_centres.join(", ") : r.code || "no cost centre"}
                          {r.source !== "databricks" ? (
                            <>
                              {" "}
                              <SourceBadge source={r.source} />
                            </>
                          ) : null}
                        </span>
                      </td>
                      {cols.map((c) => {
                        const v = r.cells[c.id];
                        return (
                          <td key={c.id} className={heat(v, max)}>
                            {fmt(v, mode, d)}
                          </td>
                        );
                      })}
                      <td style={{ fontWeight: 600 }}>{fmt(r.total, mode, d)}</td>
                      <td>{r.pct_plant.toFixed(1)}%</td>
                      <td>
                        {Math.abs(r.diff_eur) < 1 ? "✓" : eur(r.diff_eur)}
                        {Math.abs(r.workbook_diff_eur) >= 1 ? (
                          <span className="cd-matrix-wb" title={`workbook ${eur(r.workbook_eur, 2)}`}>
                            wb {r.workbook_diff_eur > 0 ? "+" : ""}
                            {eur(r.workbook_diff_eur)}
                          </span>
                        ) : null}
                      </td>
                    </tr>
                  ))}
                </Fragment>
              ))}
              <tr className="cd-matrix-total">
                <td className="cc">Plant</td>
                {cols.map((c) => (
                  <td key={c.id}>{fmt(d.totals[c.id], mode, d)}</td>
                ))}
                <td style={{ fontWeight: 700 }}>{fmt(d.plant_total, mode, d)}</td>
                <td>100%</td>
                <td>{tied ? "✓" : eur(d.tie.diff_eur)}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p className="cd-note" style={{ marginTop: 12 }}>
          ✓ = the row equals its Cost Blocks figure to the cent. "wb" = difference from the workbook (postings the
          workbook's cost-centre report missed; see Cost Blocks).
        </p>
      </section>

      <div className="cd-grid cd-grid-2">
        {d.unmapped?.length ? (
          <section className="cd-card">
            <div className="cd-card-title">
              <h2>Cost-centre hierarchy check</h2>
              <SourceBadge source="databricks" />
            </div>
            <p className="cd-card-hint">
              Centres in dbx_dim_costcenter_hierarchy under the same nodes as the blocks that no Cost Blocks item
              maps.
            </p>
            <ul className="cd-gaps">
              {d.unmapped.map((u) => (
                <li key={u.cc}>
                  <strong>
                    {u.cc} · {u.name}
                  </strong>{" "}
                  {eur(u.cost_eur)}
                  <span>
                    {Object.keys(u.nodes).join(", ")} · {u.note}
                  </span>
                </li>
              ))}
            </ul>
          </section>
        ) : null}
        <section className="cd-card">
          <div className="cd-card-title">
            <h2>Not in the matrix yet</h2>
          </div>
          <ul className="cd-gaps">
            {d.gaps.map((g) => (
              <li key={g.name}>
                <strong>{g.name}</strong> <span className="cd-src-badge is-gap">{g.status}</span>
                <span>{g.detail}</span>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </>
  );
}

/* Wireframe fallback (data.js): shown only when the matrix API is unavailable. */

function demoHeat(v) {
  if (!v || v <= 0) return "heat-0";
  if (v >= 400) return "heat-4";
  if (v >= 200) return "heat-3";
  if (v >= 80) return "heat-2";
  return "heat-1";
}

function DemoMatrix({ error }) {
  useAladdinV2PageSnapshot({ page_id: "matrix", ui: { demo: true } }, []);
  return (
    <div className="cd-page">
      <PageHead
        title="Cost-centre loss matrix"
        division={CONTEXT.division}
        plant={CONTEXT.plantAthy}
        period={CONTEXT.period26wk}
        source={CONTEXT.sourceMatrix}
      />
      <p className="cd-source-note">
        Live matrix unavailable ({String(error?.message || error)}). Showing the wireframe demo data, not plant
        figures.
      </p>
      <dl className="cd-kpis">
        {MATRIX.kpis.map((k) => (
          <div key={k.label}>
            <dt>{k.label}</dt>
            <dd>
              {k.value}
              <span className="cd-kpi-sub">{k.sub}</span>
            </dd>
          </div>
        ))}
      </dl>
      <section className="cd-card">
        <div className="cd-table-wrap">
          <table className="cd-matrix">
            <thead>
              <tr>
                <th>Cost centre</th>
                {MATRIX.columns.map((c) => (
                  <th key={c}>{c}</th>
                ))}
                <th>Total</th>
              </tr>
            </thead>
            <tbody>
              {MATRIX.rows.map((r) => (
                <tr key={r.cc}>
                  <td className="cc">
                    {r.cc}
                    <span>{r.name}</span>
                  </td>
                  {r.vals.map((v, i) => (
                    <td key={MATRIX.columns[i]} className={demoHeat(v)}>
                      {v > 0 ? v.toFixed(1) : "–"}
                    </td>
                  ))}
                  <td style={{ fontWeight: 600 }}>{r.total.toFixed(1)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="cd-note" style={{ marginTop: 12 }}>
          {MATRIX.note}
        </p>
      </section>
    </div>
  );
}
