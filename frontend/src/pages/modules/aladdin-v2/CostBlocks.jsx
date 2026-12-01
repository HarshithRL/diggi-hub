import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { blocksPage } from "../../../api/aladdin-v2.js";
import { useAladdinV2Assistant, useAladdinV2PageSnapshot } from "./assistant/pageContext.jsx";
import PageHead from "./PageHead.jsx";
import { PlantSwitch, usePlant, usePlantQuery } from "./plant.jsx";
import "./dashboard.css";

const SOURCE_LABEL = { databricks: "Live · Databricks", mixed: "Partly live", workbook: "Workbook" };

function eur(v) {
  const a = Math.abs(v);
  const sign = v < 0 ? "−" : "";
  if (a >= 1e6) return `${sign}€${(a / 1e6).toFixed(2)}M`;
  if (a >= 1e3) return `${sign}€${(a / 1e3).toFixed(1)}k`;
  return `${sign}€${a.toFixed(0)}`;
}

function pct(x) {
  const a = Math.abs(x);
  return `${a < 1 ? x.toFixed(2) : x.toFixed(1)}%`;
}

export default function CostBlocks() {
  const [plant, setPlant] = usePlant();
  useAladdinV2PageSnapshot({ page_id: "blocks" }, []);
  const [state, setState] = useState({ status: "loading", data: null, error: null });

  useEffect(() => {
    let alive = true;
    setState((s) => ({ ...s, status: "loading", error: null }));
    blocksPage(plant)
      .then((data) => alive && setState({ status: "ready", data, error: null }))
      .catch((error) => alive && setState({ status: "error", data: null, error }));
    return () => {
      alive = false;
    };
  }, [plant]);

  const d = state.data;

  return (
    <div className="cd-page">
      <PageHead
        title={d ? d.title : "Plant cost blocks"}
        division={d?.plant.division}
        plant={d?.plant.name}
        period={d ? `${d.period} · ${d.source.label}` : ""}
      >
        {d ? (
          <button type="button" className="cd-chip" disabled>
            {d.plant.division}
          </button>
        ) : null}
        <PlantSwitch plants={d?.plants} plant={plant} onChange={setPlant} />
      </PageHead>

      {state.status === "error" ? (
        <section className="cd-card">
          <p className="cd-card-hint">Could not load cost blocks: {String(state.error?.message || state.error)}</p>
        </section>
      ) : null}
      {!d ? (
        state.status === "loading" ? (
          <section className="cd-card">
            <p className="cd-card-hint">Loading cost blocks…</p>
          </section>
        ) : null
      ) : (
        <BlocksBody d={d} />
      )}
    </div>
  );
}

function BlocksBody({ d }) {
  const q = usePlantQuery();
  const assistant = useAladdinV2Assistant();
  const total = d.total_cogs;
  const maxBlock = Math.max(...d.blocks.map((b) => b.eur));
  const share = [
    ...d.blocks.map((b, i) => ({ name: b.name, short: `B${i + 1} ${pct(b.pct)}`, pct: b.pct, tone: b.tone })),
    ...d.outside
      .filter((o) => o.eur > 0)
      .map((o, i) => ({ name: o.name, short: pct(o.pct), pct: o.pct, tone: `out${i}` })),
  ];
  const credits = d.outside.filter((o) => o.eur < 0);
  const prod = d.production;

  return (
    <>
      {d.source.note ? <p className="cd-source-note">{d.source.note}</p> : null}
      {d.source.live_error ? (
        <p className="cd-source-note">Live data unavailable, showing workbook values: {d.source.live_error}</p>
      ) : null}
      {d.source.kind === "workbook" ? null : (
        <p className="cd-source-note">
          Same sources, same plant: <Link className="cd-link" to={`/aladdin-v2/matrix${q}`}>Matrix</Link> splits blocks
          2–{d.blocks.length} by cost type; the <Link className="cd-link" to={`/aladdin-v2${q}`}>Cockpit</Link> shows the
          variances month by month.
        </p>
      )}

      <dl className={"cd-kpis cd-kpis-inline" + (prod ? " is-4" : "")}>
        <div>
          <dt>Total COGS</dt>
          <dd>{eur(total)}</dd>
        </div>
        <div>
          <dt>In the {d.blocks.length} blocks</dt>
          <dd>
            {eur(d.blocks_total)}
            <span className="cd-kpi-sub">{pct(d.blocks_pct)}</span>
          </dd>
        </div>
        <div>
          <dt>Cost centres</dt>
          <dd>{d.cost_centres}</dd>
        </div>
        {prod ? (
          <div>
            <dt>Manufacturing cost / good m²</dt>
            <dd>
              €{prod.manufacturing_cost_per_good_m2.toFixed(2)}
              <span className="cd-kpi-sub">
                {(prod.good_m2 / 1e6).toFixed(2)}M good m² · sorting loss {pct(prod.sorting_loss_pct)}
              </span>
            </dd>
          </div>
        ) : null}
      </dl>

      <section className="cd-card" aria-label="Share of COGS">
        <div className="cd-card-title">
          <h2>Where every € of COGS sits</h2>
        </div>
        <div className="cd-share cd-share-gap" aria-hidden="true">
          {share.map((s) => (
            <span
              key={s.name}
              className={"is-" + s.tone}
              style={{ flex: `${s.pct} 1 0`, minWidth: 0 }}
              title={`${s.name} ${pct(s.pct)}`}
            >
              {s.pct > 5 ? s.short.split(" ")[0] : ""}
            </span>
          ))}
        </div>
        <div className="cd-legend cd-legend-blocks">
          {share.map((s) => (
            <span key={s.name}>
              <i className={"is-" + s.tone} />
              {s.name} <b>{pct(s.pct)}</b>
            </span>
          ))}
          {credits.map((c) => (
            <span key={c.name}>
              {c.name} <b>{eur(c.eur)} (credit)</b>
            </span>
          ))}
        </div>
      </section>

      <section
        className="cd-block-columns"
        aria-label="Cost blocks"
        style={{ "--cd-block-count": d.blocks.length }}
      >
        {d.blocks.map((b) => (
          <div key={b.id} className="cd-block-col">
            <div className={"cd-block-hero is-" + b.tone} title={b.cell}>
              <div className="cd-block-step">
                {b.step}
                <span className={"cd-src-badge is-" + (b.source || "workbook")}>
                  {SOURCE_LABEL[b.source] || SOURCE_LABEL.workbook}
                </span>
              </div>
              <div className="cd-block-name">{b.name}</div>
              <div className="cd-block-hero-meta">
                <span className="cd-block-keur">{eur(b.eur)}</span>
                <span className="cd-block-pct">{pct(b.pct)} COGS</span>
              </div>
              <div className="cd-block-hero-track">
                <div style={{ width: `${Math.round((b.eur / maxBlock) * 100)}%` }} />
              </div>
            </div>

            {b.items.map((c) => (
              <div
                key={(c.cell || c.name) + c.code}
                className={"cd-cc-card" + (c.eur === 0 ? " is-zero" : "") + (c.flag ? " is-flag" : "")}
                title={[
                  c.cell,
                  c.cost_centres?.length ? `cost centres: ${c.cost_centres.join(", ")}` : null,
                  c.workbook_eur !== undefined ? `workbook: ${eur(c.workbook_eur)}` : null,
                ]
                  .filter(Boolean)
                  .join(" · ")}
              >
                <div className="cd-cc-card-top">
                  <span>{c.name}</span>
                  <strong>{eur(c.eur)}</strong>
                </div>
                <div className="cd-cc-card-meta">
                  <span className="cd-cc-code">{c.code}</span>
                  <span>{pct(c.pct)} COGS</span>
                </div>
                <div className="cd-bar-track">
                  <div
                    className={"cd-bar-fill is-" + b.tone}
                    style={{ width: `${Math.max(1, Math.round((Math.max(c.eur, 0) / b.eur) * 100))}%` }}
                  />
                </div>
                {c.volume ? (
                  <div className="cd-cc-vol">{c.volume.startsWith("Volume") ? c.volume : `Volume: ${c.volume}`}</div>
                ) : null}
                {c.target_eur !== undefined ? (
                  <div className="cd-cc-vol">
                    Target {eur(c.target_eur)} · {c.variance_eur > 0 ? "+" : ""}
                    {eur(c.variance_eur)} vs target
                  </div>
                ) : null}
                {c.flag ? <div className="cd-cc-flag">{c.flag}</div> : null}
                {c.diff_eur !== undefined && Math.abs(c.diff_eur) >= 1 ? (
                  <div className="cd-cc-flag">
                    Workbook {eur(c.workbook_eur)} · {c.diff_eur > 0 ? "+" : ""}
                    {eur(c.diff_eur)}
                  </div>
                ) : null}
              </div>
            ))}

            <p className="cd-block-cd">{b.note}</p>
          </div>
        ))}
      </section>

      {d.supporting?.length ? (
        <section className="cd-card" aria-label="Supporting cost centres">
          <div className="cd-card-title">
            <h2>Supporting cost centres · memo</h2>
          </div>
          <p className="cd-card-hint">
            Already redistributed into the work-centre blocks above. Shown for origin only; do not add to COGS.
          </p>
          <div className="cd-memo-grid">
            {d.supporting.map((s) => (
              <div key={s.name}>
                <h3>
                  {s.name} <span>{eur(s.eur)}</span>
                </h3>
                <ul>
                  {s.items.map((i) => (
                    <li key={i.code + i.name}>
                      {i.name} · {i.code} <span>{eur(i.eur)}</span>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </section>
      ) : null}

      <div className="cd-blocks-footer">
        <section className="cd-card" aria-label="Outside the blocks">
          <div className="cd-card-title">
            <h2>
              Outside the blocks · {eur(d.outside_total)} ({pct(d.outside_pct)})
            </h2>
          </div>
          <p className="cd-card-hint">Part of COGS, but not tied to a cost block</p>
          <div className="cd-outside-grid">
            {d.outside.map((o) => (
              <div key={o.name} title={o.flag || o.cell}>
                <div className="cd-line-desc" style={{ margin: 0 }}>
                  {o.name}
                </div>
                <div className="cd-line-avail" style={{ fontSize: 20 }}>
                  {eur(o.eur)}{" "}
                  <span className="cd-kpi-sub" style={{ display: "inline", fontSize: 13 }}>
                    {pct(o.pct)}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="cd-card cd-insights" aria-label="What the blocks tell us">
          <h2>What the blocks tell us</h2>
          <ul>
            {(d.insights || []).map((item) => (
              <li key={(item.lead || "") + item.rest}>
                {item.lead ? <strong>{item.lead}</strong> : null}
                {item.rest}
              </li>
            ))}
          </ul>
          {d.ask_cta ? (
            <button type="button" className="cd-ask-pill" onClick={() => assistant.ask(d.ask_cta)}>
              {d.ask_cta}
            </button>
          ) : null}
        </section>
      </div>
    </>
  );
}
