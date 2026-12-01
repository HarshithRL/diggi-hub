import { useEffect, useMemo, useState } from "react";
import { scrapAiPage, scrapPage } from "../../../api/aladdin-v2.js";
import { useAladdinV2Assistant, useAladdinV2PageSnapshot } from "./assistant/pageContext.jsx";
import PageHead from "./PageHead.jsx";
import { CONTEXT, SCRAP, weekLabel } from "./data.js";
import { PlantSwitch, SourceBadge, eur, usePlant } from "./plant.jsx";
import "./dashboard.css";

function DualSpark({ delam, cellulose, upper }) {
  const W = 640;
  const H = 210;
  const pad = { t: 24, r: 12, b: 28, l: 36 };
  const n = delam.length;
  const innerW = W - pad.l - pad.r;
  const gap = 3;
  const bw = (innerW - gap * (n - 1)) / n;
  const maxD = 3.6;
  const maxC = 5600;
  const delamH = 140;
  const celH = 50;

  return (
    <div className="cd-chart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Tectiva delamination and cellulose variance">
        <text x={pad.l} y={14} fontSize="11" fill="var(--muted)">
          Equitone Tectiva · delamination, % of gross m²
        </text>
        <line
          x1={pad.l}
          x2={W - pad.r}
          y1={pad.t + delamH - (upper / maxD) * delamH}
          y2={pad.t + delamH - (upper / maxD) * delamH}
          stroke="var(--danger)"
          strokeDasharray="4 3"
          strokeWidth="1"
        />
        <text
          x={W - pad.r}
          y={pad.t + delamH - (upper / maxD) * delamH - 4}
          textAnchor="end"
          fontSize="10"
          fill="var(--danger)"
        >
          upper limit {upper}%
        </text>
        {delam.map((v, i) => {
          const x = pad.l + i * (bw + gap);
          const h = Math.max(1, (v / maxD) * delamH);
          const y = pad.t + delamH - h;
          const hot = v > upper;
          return (
            <rect
              key={"d" + i}
              x={x}
              y={y}
              width={bw}
              height={h}
              rx="1"
              fill={hot ? "var(--cd-scrap)" : "var(--cd-downtime)"}
              opacity={hot ? 1 : 0.55}
            />
          );
        })}
        <text x={pad.l} y={pad.t + delamH + 18} fontSize="11" fill="var(--muted)">
          Cellulose usage variance, € per week
        </text>
        {cellulose.map((v, i) => {
          const x = pad.l + i * (bw + gap);
          const h = Math.max(1, (v / maxC) * celH);
          const y = H - pad.b - h;
          const hot = v > 2500;
          return (
            <rect
              key={"c" + i}
              x={x}
              y={y}
              width={bw}
              height={h}
              rx="1"
              fill={hot ? "var(--cd-material)" : "color-mix(in srgb, var(--cd-material) 40%, var(--surface-2))"}
            />
          );
        })}
        {delam.map((_, i) =>
          i % 3 === 1 ? (
            <text
              key={"l" + i}
              x={pad.l + i * (bw + gap) + bw / 2}
              y={H - 6}
              textAnchor="middle"
              fontSize="10"
              fill="var(--muted)"
            >
              {weekLabel(i)}
            </text>
          ) : null,
        )}
      </svg>
    </div>
  );
}

function DemoScrap({ note, plantInfo }) {
  const [product, setProduct] = useState("All");
  const [defect, setDefect] = useState("All");
  const assistant = useAladdinV2Assistant();
  useAladdinV2PageSnapshot({ page_id: "scrap", ui: { product, defect, demo: true } }, [product, defect]);

  const defects = useMemo(() => {
    if (defect === "All") return SCRAP.defects;
    return SCRAP.defects.filter((d) => d.name === defect);
  }, [defect]);

  const products = useMemo(() => {
    if (product === "All") return SCRAP.products;
    return SCRAP.products.filter((p) => p.name === product);
  }, [product]);

  return (
    <div className="cd-page">
      <PageHead
        title="Scrap & raw material"
        division={CONTEXT.division}
        plant={CONTEXT.plantAthy}
        period={CONTEXT.period4wk}
        source={CONTEXT.sourceScrap}
      >
        {plantInfo ? (
          <PlantSwitch plants={plantInfo.plants} plant={plantInfo.plant} onChange={plantInfo.setPlant} />
        ) : null}
        <button type="button" className="cd-chip" disabled>
          {CONTEXT.division}
        </button>
        <button type="button" className="cd-chip" disabled>
          {CONTEXT.plantAthy}
        </button>
        <label className="cd-chip" style={{ cursor: "pointer" }}>
          Product
          <select
            value={product}
            onChange={(e) => setProduct(e.target.value)}
            style={{ border: 0, background: "transparent", font: "inherit" }}
          >
            <option value="All">All products</option>
            {SCRAP.products.map((p) => (
              <option key={p.name} value={p.name}>
                {p.name}
              </option>
            ))}
          </select>
        </label>
        <label className="cd-chip" style={{ cursor: "pointer" }}>
          Defect
          <select
            value={defect}
            onChange={(e) => setDefect(e.target.value)}
            style={{ border: 0, background: "transparent", font: "inherit" }}
          >
            <option value="All">All defects</option>
            {SCRAP.defects.map((d) => (
              <option key={d.name} value={d.name}>
                {d.name}
              </option>
            ))}
          </select>
        </label>
      </PageHead>

      <p className="cd-note">
        {note ||
          "Wireframe demo data (Athy, weekly), not plant figures: this plant has no SFC work centres mapped yet."}
      </p>

      <dl className="cd-kpis">
        {SCRAP.kpis.map((k) => (
          <div key={k.label}>
            <dt>{k.label}</dt>
            <dd>
              {k.value}
              <span className="cd-kpi-sub">{k.sub}</span>
            </dd>
          </div>
        ))}
      </dl>

      <div className="cd-grid cd-grid-2">
        <section className="cd-card">
          <div className="cd-card-title">
            <h2>Scrap € by defect · last 4 weeks</h2>
          </div>
          <p className="cd-card-hint">
            Defect origin shown, so cost lands on the cost centre that caused it, not the one that found
            it
          </p>
          <div className="cd-hbar">
            {defects.map((d) => (
              <div key={d.name} className="cd-hrow">
                <div className="lbl">
                  {d.name}
                  <div className="origin">origin {d.origin}</div>
                </div>
                <div className="cd-bar-track">
                  <div
                    className="cd-bar-fill is-scrap"
                    style={{
                      width: `${d.pct}%`,
                      background: d.hot ? "var(--danger)" : undefined,
                    }}
                  />
                </div>
                <div className="cap">{d.eur}</div>
              </div>
            ))}
          </div>
          <h3 style={{ marginTop: 18, fontSize: 14 }}>By product</h3>
          <div className="cd-hbar" style={{ marginTop: 10 }}>
            {products.map((p) => (
              <div key={p.name} className="cd-hrow">
                <div className="lbl">{p.name}</div>
                <div className="cd-bar-track">
                  <div
                    className="cd-bar-fill is-scrap"
                    style={{
                      width: `${(parseFloat(p.rate) / 8.7) * 100}%`,
                      opacity: p.hot ? 1 : 0.7,
                    }}
                  />
                </div>
                <div className="cap">
                  {p.rate} · {p.eur}
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="cd-card">
          <div className="cd-card-title">
            <span className="cd-alert-sev" style={{ color: "var(--orange-ink)" }}>
              Abnormality · open
            </span>
            <button
              type="button"
              className="cd-link"
              onClick={() => assistant.ask("Explain the Equitone Tectiva delamination abnormality")}
            >
              Explain with assistant →
            </button>
          </div>
          <h2 style={{ marginTop: 6 }}>Equitone Tectiva · delamination</h2>
          <p className="cd-card-hint">mean {SCRAP.delamMeta.mean}% · upper limit {SCRAP.delamMeta.upper}%</p>
          <DualSpark delam={SCRAP.delam} cellulose={SCRAP.cellulose} upper={SCRAP.delamMeta.upper} />
          <p className="cd-insight" style={{ marginTop: 12 }}>
            {SCRAP.delamMeta.note}
          </p>
          <p className="cd-note" style={{ marginTop: 8 }}>
            Impact: {SCRAP.delamMeta.impact}
          </p>
        </section>
      </div>

      <section className="cd-card">
        <div className="cd-card-title">
          <h2>Raw-material usage vs standard · last 4 weeks</h2>
        </div>
        <p className="cd-card-hint">Stretch scope · valued at standard price</p>
        <div className="cd-table-wrap">
          <table className="cd-table">
            <thead>
              <tr>
                <th>Component</th>
                <th className="num">Standard, t</th>
                <th className="num">Actual, t</th>
                <th className="num">Over standard</th>
                <th className="num">Normal (W22–W40)</th>
                <th className="num">Variance €</th>
              </tr>
            </thead>
            <tbody>
              {SCRAP.raw.map((r) => (
                <tr key={r.name}>
                  <td style={{ fontWeight: r.hot ? 600 : 400 }}>{r.name}</td>
                  <td className="num">{r.std}</td>
                  <td className="num">{r.act}</td>
                  <td className="num" style={{ color: r.hot ? "var(--danger)" : undefined }}>
                    {r.pct}
                  </td>
                  <td className="num">{r.base}</td>
                  <td className="num">{r.eur}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

/* ---------------------------------------------------------------------------------------------
 * Live Scrap KPI page: SFC waste Pareto (m² and € at average PCO), monthly trend, cross-checks
 * against the workbook and SAP, and an on-demand AI layer (comment themes + project ideas).
 * ------------------------------------------------------------------------------------------- */

const FAMILY_TONE = {
  "TBS Waste": "var(--cd-scrap)",
  "Dry Waste": "var(--cd-downtime)",
  "Wet Waste": "var(--cd-ppv)",
  "Paper Waste": "var(--cd-misc)",
};
const toneOf = (family) => FAMILY_TONE[family] || "var(--cd-material)";

function m2(v, digits) {
  if (v === null || v === undefined || Number.isNaN(v)) return "–";
  const a = Math.abs(v);
  const sign = v < 0 ? "−" : "";
  if (a >= 1e6) return `${sign}${(a / 1e6).toFixed(digits ?? 2)}M m²`;
  if (a >= 1e3) return `${sign}${(a / 1e3).toFixed(digits ?? 0)}k m²`;
  return `${sign}${a.toFixed(0)} m²`;
}

const int = (v) => Math.round(v).toLocaleString("en-GB");

function signed(fmt, v) {
  if (v === null || v === undefined) return "";
  return (v > 0 ? "+" : "") + fmt(v);
}

function kpiValue(k) {
  if (k.value === null || k.value === undefined) return "no source yet";
  if (k.unit === "€") return eur(k.value);
  if (k.unit === "%") return `${k.value.toFixed(2)}%`;
  return m2(k.value, 2);
}

function kpiDiff(k) {
  if (k.workbook === null || k.workbook === undefined) return k.workbook_label;
  const fmt = k.unit === "%" ? (v) => `${v.toFixed(2)} pt` : (v) => m2(v, 0);
  const ref = k.unit === "%" ? `${k.workbook.toFixed(2)}%` : m2(k.workbook, 0);
  return `${signed(fmt, k.diff)} vs ${k.workbook_label} (${ref})`;
}

function Swatch({ color, size = 10 }) {
  return (
    <span
      style={{ display: "inline-block", width: size, height: size, background: color, borderRadius: 2, marginRight: 6 }}
    />
  );
}

function ParetoChart({ nodes, metric, onPick, title }) {
  const W = 640;
  const H = 250;
  const pad = { t: 16, r: 40, b: 64, l: 56 };
  const innerW = W - pad.l - pad.r;
  const innerH = H - pad.t - pad.b;
  const n = Math.max(nodes.length, 1);
  const gap = 6;
  const bw = Math.min(70, (innerW - gap * (n - 1)) / n);
  const max = Math.max(...nodes.map((x) => x[metric]), 1);
  const y = (v) => pad.t + innerH - (v / max) * innerH;
  const yPct = (p) => pad.t + innerH - (p / 100) * innerH;
  const fmt = metric === "eur" ? (v) => eur(v, 0) : (v) => m2(v, 0);
  const cx = (i) => pad.l + i * (bw + gap) + bw / 2;
  const line = nodes.map((x, i) => `${i ? "L" : "M"}${cx(i)},${yPct(x.cum_pct)}`).join(" ");

  return (
    <div className="cd-chart is-fit">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={title}>
        {[0, 0.5, 1].map((f) => (
          <g key={f}>
            <line x1={pad.l} x2={W - pad.r} y1={y(max * f)} y2={y(max * f)} stroke="var(--line)" />
            <text x={pad.l - 6} y={y(max * f) + 3} textAnchor="end" fontSize="10" fill="var(--muted)">
              {fmt(max * f)}
            </text>
            <text x={W - pad.r + 6} y={yPct(f * 100) + 3} fontSize="10" fill="var(--muted)">
              {f * 100}%
            </text>
          </g>
        ))}
        {nodes.map((x, i) => {
          const h = Math.max(1, (Math.max(0, x[metric]) / max) * innerH);
          const label = x.name.length > 14 ? x.name.slice(0, 13) + "…" : x.name;
          return (
            <g
              key={x.code}
              style={{ cursor: onPick ? "pointer" : "default" }}
              onClick={onPick ? () => onPick(x) : undefined}
            >
              <title>
                {`${x.name}${x.local && x.local !== x.name ? ` (${x.local})` : ""} · ${m2(x.m2, 0)} · ${eur(x.eur, 0)} · ${x.pct}% · cumulative ${x.cum_pct}%`}
              </title>
              <rect x={cx(i) - bw / 2} y={pad.t + innerH - h} width={bw} height={h} rx="2" fill={x.tone} />
              <text
                x={cx(i)}
                y={pad.t + innerH + 12}
                fontSize="10"
                fill="var(--muted)"
                textAnchor="end"
                transform={`rotate(-35 ${cx(i)} ${pad.t + innerH + 12})`}
              >
                {label}
              </text>
            </g>
          );
        })}
        <line
          x1={pad.l}
          x2={W - pad.r}
          y1={yPct(80)}
          y2={yPct(80)}
          stroke="var(--danger)"
          strokeDasharray="4 3"
          opacity="0.6"
        />
        <text x={W - pad.r - 2} y={yPct(80) - 4} textAnchor="end" fontSize="10" fill="var(--danger)">
          80%
        </text>
        <path d={line} fill="none" stroke="var(--ink)" strokeWidth="1.5" />
        {nodes.map((x, i) => (
          <circle key={"c" + x.code} cx={cx(i)} cy={yPct(x.cum_pct)} r="2.5" fill="var(--ink)" />
        ))}
      </svg>
    </div>
  );
}

function MonthlyWaste({ periods, monthly }) {
  const W = 1100;
  const H = 190;
  const pad = { t: 10, r: 8, b: 22, l: 56 };
  const totals = periods.map((p) => monthly.reduce((s, x) => s + Math.max(0, x.values[p.id] || 0), 0));
  const max = Math.max(...totals, 1);
  const innerH = H - pad.t - pad.b;
  const gap = 6;
  const bw = (W - pad.l - pad.r - gap * (periods.length - 1)) / periods.length;
  return (
    <div className="cd-chart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="SFC waste m² per month by level 1 reason">
        {[0, 0.5, 1].map((f) => (
          <g key={f}>
            <line
              x1={pad.l}
              x2={W - pad.r}
              y1={pad.t + innerH * (1 - f)}
              y2={pad.t + innerH * (1 - f)}
              stroke="var(--line)"
            />
            <text x={pad.l - 6} y={pad.t + innerH * (1 - f) + 3} textAnchor="end" fontSize="10" fill="var(--muted)">
              {m2(max * f, 0)}
            </text>
          </g>
        ))}
        {periods.map((p, i) => {
          let acc = 0;
          const x = pad.l + i * (bw + gap);
          return (
            <g key={p.id}>
              <title>{`${p.label}: ${m2(totals[i], 0)}`}</title>
              {monthly.map((s) => {
                const h = (Math.max(0, s.values[p.id] || 0) / max) * innerH;
                acc += h;
                return (
                  <rect key={s.code} x={x} y={pad.t + innerH - acc} width={bw} height={h} fill={toneOf(s.family)} />
                );
              })}
              <text x={x + bw / 2} y={H - 6} textAnchor="middle" fontSize="10" fill="var(--muted)">
                {p.label}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

function AiPanel({ plant }) {
  const [ai, setAi] = useState({ status: "idle", data: null, error: null });
  useEffect(() => setAi({ status: "idle", data: null, error: null }), [plant]);

  function run() {
    setAi({ status: "loading", data: null, error: null });
    scrapAiPage(plant)
      .then((data) => setAi({ status: "ready", data, error: null }))
      .catch((error) => setAi({ status: "error", data: null, error }));
  }

  const d = ai.data;
  return (
    <section className="cd-card">
      <div className="cd-card-title">
        <h2>AI · shop-floor comments and project ideas</h2>
        <span className="cd-src-badge is-derived">AI suggestion</span>
      </div>
      <p className="cd-card-hint">
        Claude groups the operators&apos; waste comments into themes and proposes projects for the biggest causes. It
        writes only text and picks causes and a target %; every m² and € below is computed from the SFC Pareto at the
        average PCO rate.
      </p>
      {ai.status === "idle" || ai.status === "error" ? (
        <p style={{ marginTop: 10 }}>
          <button type="button" className="cd-chip" onClick={run}>
            Generate themes and projects
          </button>
          {ai.status === "error" ? (
            <span className="cd-note" style={{ marginLeft: 10 }}>
              Failed: {String(ai.error?.message || ai.error)}
            </span>
          ) : null}
        </p>
      ) : null}
      {ai.status === "loading" ? (
        <p className="cd-card-hint">Reading comments and drafting suggestions (about 30–60 s)…</p>
      ) : null}
      {d && !d.available ? (
        <p className="cd-note">
          AI unavailable ({d.model}): {d.error}{" "}
          <button type="button" className="cd-chip" onClick={run}>
            Retry
          </button>
        </p>
      ) : null}
      {d && d.available ? (
        <>
          <p className="cd-card-hint">
            {d.model} · {d.comments_sent} distinct comments sent ({int(d.comment_events_sent)} waste events, the
            largest by m²) · {d.seconds}s
          </p>
          <div className="cd-grid cd-grid-2" style={{ marginTop: 10 }}>
            <div>
              <h3 style={{ fontSize: 14 }}>Comment themes</h3>
              <ul className="cd-gaps" style={{ marginTop: 8 }}>
                {d.themes.map((t) => (
                  <li key={t.title}>
                    <strong>{t.title}</strong>{" "}
                    <span className="cd-src-badge is-derived">
                      {m2(t.m2, 0)} · {t.events} events
                    </span>
                    <span>
                      {t.summary}
                      {t.quotes.length ? <em> “{t.quotes[0].replace(/\s+/g, " ").slice(0, 160)}”</em> : null}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
            <div>
              <h3 style={{ fontSize: 14 }}>Suggested projects</h3>
              <ul className="cd-gaps" style={{ marginTop: 8 }}>
                {d.projects.map((p) => (
                  <li key={p.title}>
                    <strong>{p.title}</strong>{" "}
                    <span className="cd-src-badge is-derived">
                      −{p.target_reduction_pct}% → {eur(p.saving_eur, 0)} · {m2(p.saving_m2, 0)}
                    </span>
                    <span>
                      {p.rationale} <strong>First action:</strong> {p.first_action}
                      <br />
                      Causes: {p.causes.map((c) => `${c.name} (${m2(c.m2, 0)})`).join(", ")}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
          <p className="cd-note" style={{ marginTop: 8 }}>
            {d.note} Savings overlap where projects share a cause, so they do not add up.
          </p>
        </>
      ) : null}
    </section>
  );
}

function LiveScrap({ d, plant }) {
  const [sel, setSel] = useState(null);
  useAladdinV2PageSnapshot({ page_id: "scrap", ui: { sel } }, [sel]);
  useEffect(() => setSel(null), [plant]);
  const parent = sel ? d.level1.find((x) => x.code === sel) : null;
  const nodes = useMemo(() => {
    const list = parent ? parent.children.map((c) => ({ ...c, family: parent.family })) : d.level1;
    return list.map((x) => ({ ...x, tone: toneOf(x.family) }));
  }, [d, parent]);
  const pick = parent ? null : (x) => setSel(x.code);
  const rate = d.rate;
  const crumb = (
    <p className="cd-card-hint">
      {parent ? (
        <>
          <button
            type="button"
            className="cd-link"
            onClick={() => setSel(null)}
            style={{ border: 0, background: "none", padding: 0, font: "inherit", cursor: "pointer" }}
          >
            ← All level 1 causes
          </button>{" "}
          · {parent.name} ({parent.local}) · {m2(parent.m2, 0)} · {parent.pct}% of waste
        </>
      ) : (
        "Level 1 · click a bar for its level 2 causes"
      )}
    </p>
  );

  return (
    <>
      <dl className="cd-kpis">
        {d.kpis.map((k) => (
          <div key={k.id}>
            <dt>
              {k.label} <SourceBadge source={k.source} />
            </dt>
            <dd>
              {kpiValue(k)}
              <span className="cd-kpi-sub">{kpiDiff(k)}</span>
            </dd>
          </div>
        ))}
      </dl>

      <div className="cd-grid cd-grid-even">
        <section className="cd-card">
          <div className="cd-card-title">
            <h2>Waste Pareto · m²</h2>
            <SourceBadge source="databricks" />
          </div>
          {crumb}
          <ParetoChart nodes={nodes} metric="m2" onPick={pick} title="Waste Pareto in m²" />
        </section>
        <section className="cd-card">
          <div className="cd-card-title">
            <h2>Waste cost Pareto · € at avg PCO</h2>
            <SourceBadge source="derived" />
          </div>
          <p className="cd-card-hint">
            m² × €{rate.eur_per_m2.toFixed(3)}/m² · total {eur(nodes.reduce((s, x) => s + x.eur, 0))}
          </p>
          <ParetoChart nodes={nodes} metric="eur" onPick={pick} title="Waste cost Pareto in euro" />
        </section>
      </div>

      <section className="cd-card">
        <div className="cd-card-title">
          <h2>{parent ? `${parent.name} · level 2 causes` : "Level 1 causes"}</h2>
          <div style={{ fontSize: 12 }}>
            {Object.entries(FAMILY_TONE).map(([f, c]) => (
              <span key={f} style={{ marginRight: 12 }}>
                <Swatch color={c} />
                {f}
              </span>
            ))}
          </div>
        </div>
        <div className="cd-table-wrap">
          <table className="cd-table cd-table-compact">
            <thead>
              <tr>
                <th>Cause</th>
                <th>SFC code · text</th>
                <th className="num">m²</th>
                <th className="num">€ at avg PCO</th>
                <th className="num">Share</th>
                <th className="num">Cumulative</th>
                <th className="num">Events</th>
                <th className="num">With comment</th>
              </tr>
            </thead>
            <tbody>
              {nodes.map((x) => (
                <tr
                  key={x.code}
                  onClick={pick ? () => pick(x) : undefined}
                  style={{ cursor: pick ? "pointer" : "default" }}
                >
                  <td>
                    <Swatch color={x.tone} size={8} />
                    {x.name}
                  </td>
                  <td style={{ color: "var(--muted)" }}>
                    {x.code} · {x.local}
                  </td>
                  <td className="num">{int(x.m2)}</td>
                  <td className="num">{eur(x.eur, 1)}</td>
                  <td className="num">{x.pct}%</td>
                  <td className="num">{x.cum_pct}%</td>
                  <td className="num">{int(x.n)}</td>
                  <td className="num">{int(x.n_comment)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="cd-card">
        <div className="cd-card-title">
          <h2>Waste per month · m²</h2>
          <SourceBadge source="databricks" />
        </div>
        <p className="cd-card-hint">SFC waste events by month, stacked by level 1 family</p>
        <MonthlyWaste periods={d.periods} monthly={d.monthly} />
      </section>

      <section className="cd-card">
        <div className="cd-card-title">
          <h2>Cross-check · m²</h2>
        </div>
        <p className="cd-card-hint">
          Diff against SFC waste; the SAP total production row is against workbook gross production
        </p>
        <div className="cd-table-wrap">
          <table className="cd-table cd-table-compact">
            <thead>
              <tr>
                <th>Figure</th>
                <th className="num">m²</th>
                <th className="num">Diff vs SFC</th>
              </tr>
            </thead>
            <tbody>
              {d.recon.map((r) => (
                <tr key={r.name}>
                  <td>
                    {r.name} <SourceBadge source={r.source} />
                    <div style={{ color: "var(--muted)", fontSize: 11 }}>{r.origin}</div>
                  </td>
                  <td className="num">{r.m2 === null ? "no source yet" : int(r.m2)}</td>
                  <td className="num">{signed(int, r.diff)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="cd-card">
        <div className="cd-card-title">
          <h2>How the € is derived · avg PCO €{rate.eur_per_m2.toFixed(3)} per gross m²</h2>
          <SourceBadge source="derived" />
        </div>
        <p className="cd-card-hint">
          {rate.origin}: {eur(rate.inputs_eur)} ({eur(rate.energy_eur)} energy + {eur(rate.materials_eur)} raw
          materials) ÷ {int(rate.gross_m2)} m². Materials only would be €{rate.materials_eur_per_m2.toFixed(3)}/m²; the
          workbook&apos;s full manufacturing cost is €{rate.manufacturing_eur_per_m2}/m².
          {d.pc_scrap_variance ? (
            <>
              {" "}
              Cross-check: product-costing scrap variance (Cockpit) {eur(d.pc_scrap_variance.eur)}; waste cost minus it{" "}
              {signed(eur, d.pc_scrap_variance.diff_vs_waste_cost)}.
            </>
          ) : null}
        </p>
        <details style={{ marginTop: 8 }}>
          <summary className="cd-link" style={{ cursor: "pointer" }}>
            PCO inputs ({rate.inputs.length}) from the workbook PCO data sheet
          </summary>
          <div className="cd-table-wrap">
            <table className="cd-table cd-table-compact">
              <thead>
                <tr>
                  <th>Input</th>
                  <th>Kind</th>
                  <th className="num">AC amount</th>
                  <th className="num">Av. PCO</th>
                  <th>Cell</th>
                </tr>
              </thead>
              <tbody>
                {rate.inputs.map((i) => (
                  <tr key={i.name}>
                    <td>{i.name}</td>
                    <td>{i.kind}</td>
                    <td className="num">{eur(i.eur, 1)}</td>
                    <td className="num">
                      €{i.pco.toLocaleString("en-GB", { maximumFractionDigits: 2 })} {i.unit}
                    </td>
                    <td style={{ color: "var(--muted)" }}>{i.cell}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      </section>

      <AiPanel plant={plant} />

      <section className="cd-card">
        <div className="cd-card-title">
          <h2>Gaps</h2>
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
    </>
  );
}

export default function Scrap() {
  const [plant, setPlant] = usePlant();
  const [state, setState] = useState({ status: "loading", data: null, error: null });

  useEffect(() => {
    let alive = true;
    setState((s) => ({ ...s, status: "loading", error: null }));
    scrapPage(plant)
      .then((data) => alive && setState({ status: "ready", data, error: null }))
      .catch((error) => alive && setState({ status: "error", data: null, error }));
    return () => {
      alive = false;
    };
  }, [plant]);

  if (state.status === "error") {
    return (
      <DemoScrap
        note={`Live scrap data unavailable (${String(state.error?.message || state.error)}). Showing the wireframe demo data, not plant figures.`}
      />
    );
  }
  const d = state.status === "ready" ? state.data : null;
  if (d && !d.live) {
    return (
      <DemoScrap
        note={`${d.plant.name}: ${d.gaps[0]?.detail || "no live SFC scope."} Below is the wireframe demo data (Athy, weekly), not ${d.plant.name} figures.`}
        plantInfo={{ plants: d.plants, plant, setPlant }}
      />
    );
  }
  return (
    <div className="cd-page">
      <PageHead
        title={d ? d.title : "Scrap"}
        division={d?.plant.division}
        plant={d?.plant.name}
        period={d ? `${d.period} · ${d.source.label}` : ""}
      >
        <PlantSwitch plants={d?.plants} plant={plant} onChange={setPlant} />
      </PageHead>
      {!d ? (
        <section className="cd-card">
          <p className="cd-card-hint">Loading SFC waste…</p>
        </section>
      ) : (
        <LiveScrap d={d} plant={plant} />
      )}
    </div>
  );
}
