import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowUp } from "lucide-react";
import { cockpitPage } from "../../../api/aladdin-v2.js";
import { useAladdinV2Assistant, useAladdinV2PageSnapshot } from "./assistant/pageContext.jsx";
import PageHead from "./PageHead.jsx";
import { COCKPIT, CONTEXT, weekLabel } from "./data.js";
import { PlantSwitch, SourceBadge, eur, usePlant, usePlantQuery } from "./plant.jsx";
import "./dashboard.css";

const TONE = {
  scrap: "var(--cd-scrap)",
  downtime: "var(--cd-downtime)",
  occupation: "var(--cd-occ)",
  misc: "var(--cd-misc)",
  ppv: "var(--cd-ppv)",
  material: "var(--cd-material)",
};
const RANGES = [
  { id: "latest", label: "Latest period" },
  { id: "3", label: "Last 3" },
  { id: "year", label: "Year" },
];

function niceStep(span) {
  const raw = span / 4;
  const mag = 10 ** Math.floor(Math.log10(raw || 1));
  return [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) || raw;
}

function MonthlyChart({ periods, series, total, range }) {
  const W = 720;
  const H = 240;
  const pad = { t: 14, r: 12, b: 30, l: 56 };
  const n = periods.length;
  const stacks = periods.map((p) => {
    let up = 0;
    let down = 0;
    const segs = series.map((s) => {
      const v = s.values[p.id] || 0;
      const seg = v >= 0 ? { s, y0: up, y1: up + v } : { s, y0: down, y1: down + v };
      if (v >= 0) up += v;
      else down += v;
      return seg;
    });
    return { segs, up, down };
  });
  const hi = Math.max(...stacks.map((s) => s.up), 0);
  const lo = Math.min(...stacks.map((s) => s.down), 0);
  const step = niceStep(hi - lo || 1);
  const top = Math.ceil(hi / step) * step || step;
  const bottom = Math.floor(lo / step) * step;
  const innerW = W - pad.l - pad.r;
  const innerH = H - pad.t - pad.b;
  const y = (v) => pad.t + ((top - v) / (top - bottom)) * innerH;
  const gap = 6;
  const bw = (innerW - gap * (n - 1)) / n;
  const start = range === "latest" ? n - 1 : range === "3" ? n - 3 : 0;
  const ticks = [];
  for (let v = bottom; v <= top + 1e-6; v += step) ticks.push(v);

  return (
    <div className="cd-chart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Monthly variance losses, stacked by type">
        {ticks.map((v) => (
          <g key={v}>
            <line
              x1={pad.l}
              x2={W - pad.r}
              y1={y(v)}
              y2={y(v)}
              stroke={Math.abs(v) < 1e-6 ? "var(--muted)" : "var(--line)"}
              strokeWidth="1"
            />
            <text x={pad.l - 8} y={y(v) + 3} textAnchor="end" fontSize="10" fill="var(--muted)">
              {Math.abs(v) < 1e-6 ? "€0" : eur(v, 1)}
            </text>
          </g>
        ))}
        {stacks.map((st, i) => {
          const x = pad.l + i * (bw + gap);
          const p = periods[i];
          return (
            <g key={p.id} opacity={i < start ? 0.28 : 1}>
              {st.segs.map(({ s, y0, y1 }) =>
                Math.abs(y1 - y0) > 0 ? (
                  <rect
                    key={s.id}
                    x={x}
                    y={Math.min(y(y0), y(y1))}
                    width={bw}
                    height={Math.max(1, Math.abs(y(y1) - y(y0)))}
                    fill={TONE[s.tone]}
                  >
                    <title>{`${p.label} · ${s.name}: ${eur(y1 - y0)}`}</title>
                  </rect>
                ) : null,
              )}
              <circle cx={x + bw / 2} cy={y(total[p.id] || 0)} r="3.5" fill="var(--ink)" stroke="var(--surface)">
                <title>{`${p.label} · net ${eur(total[p.id] || 0)}`}</title>
              </circle>
              <text x={x + bw / 2} y={H - 10} textAnchor="middle" fontSize="10" fill="var(--muted)">
                {p.label}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

export default function Cockpit() {
  const [plant, setPlant] = usePlant();
  const [state, setState] = useState({ status: "loading", data: null, error: null });

  useEffect(() => {
    let alive = true;
    setState((s) => ({ ...s, status: "loading", error: null }));
    cockpitPage(plant)
      .then((data) => alive && setState({ status: "ready", data, error: null }))
      .catch((error) => alive && setState({ status: "error", data: null, error }));
    return () => {
      alive = false;
    };
  }, [plant]);

  if (state.status === "error") {
    return (
      <DemoCockpit
        note={`Live cockpit unavailable (${String(state.error?.message || state.error)}). Showing the wireframe demo data, not plant figures.`}
      />
    );
  }
  const d = state.status === "ready" ? state.data : null;
  if (d && !d.live) {
    return <DemoCockpit note={null} plantInfo={{ d, plant, setPlant }} />;
  }
  return (
    <div className="cd-page">
      <PageHead
        title={d ? d.title : "Loss cockpit"}
        division={d?.plant.division}
        plant={d?.plant.name}
        period={d ? `${d.period} · ${d.source.label}` : ""}
      >
        <PlantSwitch plants={d?.plants} plant={plant} onChange={setPlant} />
      </PageHead>
      {!d ? (
        <section className="cd-card">
          <p className="cd-card-hint">Loading the cockpit…</p>
        </section>
      ) : (
        <LiveBody d={d} />
      )}
    </div>
  );
}

function NoLiveNote({ d }) {
  const q = usePlantQuery();
  return (
    <section className="cd-card">
      <div className="cd-card-title">
        <h2>No monthly loss data for {d.plant.name} yet</h2>
        <SourceBadge source="workbook" />
      </div>
      <ul className="cd-gaps">
        {d.gaps.map((g) => (
          <li key={g.name}>
            <strong>{g.name}</strong> <span className="cd-src-badge is-gap">{g.status}</span>
            <span>{g.detail}</span>
          </li>
        ))}
      </ul>
      <p className="cd-card-hint" style={{ marginTop: 8 }}>
        Its yearly figures are on{" "}
        <Link className="cd-link" to={`/aladdin-v2/blocks${q}`}>
          Cost Blocks
        </Link>{" "}
        (workbook). Everything below is the wireframe demo (Athy, weekly), not {d.plant.name} figures.
      </p>
    </section>
  );
}

function LiveBody({ d }) {
  const assistant = useAladdinV2Assistant();
  const q = usePlantQuery();
  const [range, setRange] = useState("year");
  useAladdinV2PageSnapshot(
    { page_id: "cockpit", ui: { range }, visible: { total_cogs: d.total_cogs, period: d.period, flagged: d.flagged } },
    [range, d],
  );
  const [ask, setAsk] = useState("");
  const shown = useMemo(() => {
    const n = d.periods.length;
    const start = range === "latest" ? n - 1 : range === "3" ? n - 3 : 0;
    return d.periods.slice(start);
  }, [d, range]);
  const rangeTotal = shown.reduce((s, p) => s + (d.total[p.id] || 0), 0);
  const tiedCount = d.ties.filter((t) => t.diff_eur !== null && Math.abs(t.diff_eur) < 1).length;

  function openAsk(text) {
    const draft = (text || ask).trim();
    if (!draft) return;
    assistant.ask(draft);
    if (!text) setAsk(""); // the question now sits in the dock
  }

  return (
    <>
      {d.source.live_error ? <p className="cd-source-note">Live data unavailable: {d.source.live_error}</p> : null}
      <p className="cd-source-note">
        Loss = unfavourable variance, in positive €. Year totals tie to{" "}
        <Link className="cd-link" to={`/aladdin-v2/blocks${q}`}>
          Cost Blocks
        </Link>{" "}
        ({tiedCount} of {d.ties.length} to the cent), and the annualised % uses the Cost Blocks conversion cost. The
        cost split by centre is on the{" "}
        <Link className="cd-link" to={`/aladdin-v2/matrix${q}`}>
          Matrix
        </Link>
        .
      </p>

      <dl className="cd-kpis">
        {d.kpis.map((k) => (
          <div key={k.label}>
            <dt>
              {k.series ? <i className={"cd-kpi-dot is-" + k.series} aria-hidden="true" /> : null}
              {k.label}
            </dt>
            <dd>
              {eur(k.value)}
              <span className={"cd-kpi-delta is-" + k.tone}>{k.delta}</span>
              <span className="cd-kpi-sub">
                {k.sub} <SourceBadge source={k.source} />
              </span>
            </dd>
          </div>
        ))}
      </dl>

      <div className="cd-grid cd-grid-2">
        <section className="cd-card">
          <div className="cd-card-title">
            <h2>Monthly variance losses, €</h2>
            <div className="cd-seg" role="group" aria-label="Range">
              {RANGES.map((o) => (
                <button
                  key={o.id}
                  type="button"
                  className={"cd-seg-btn" + (range === o.id ? " on" : "")}
                  onClick={() => setRange(o.id)}
                >
                  {o.label}
                </button>
              ))}
            </div>
          </div>
          <p className="cd-card-hint">
            Above zero = loss, below zero = gain; the dot is the net per period. {shown[0]?.label}
            {shown.length > 1 ? `–${shown[shown.length - 1].label}` : ""}: net {eur(rangeTotal)}.
          </p>
          <div className="cd-legend">
            {d.series.map((s) => (
              <span key={s.id} id={`series-${s.id}`} title={s.origin}>
                <i style={{ background: TONE[s.tone] }} /> {s.name} <b>{eur(s.ytd)}</b>
              </span>
            ))}
          </div>
          <MonthlyChart periods={d.periods} series={d.series} total={d.total} range={range} />
        </section>

        <section className="cd-card">
          <div className="cd-card-title">
            <h2>Abnormalities detected</h2>
            <span className="cd-card-hint" style={{ margin: 0 }}>
              {d.flagged} of {d.scanned} points above mean + 3σ
            </span>
          </div>
          <ul className="cd-alerts">
            {d.alerts.map((a) => (
              <li key={a.series + a.name + a.period} className={"is-" + a.tone}>
                <div className="cd-alert-top">
                  <span className="cd-alert-sev">{a.sev}</span>
                  <span className="cd-alert-eur">{eur(a.value)}</span>
                </div>
                <span className="cd-alert-title">{a.title}</span>
                <p className="cd-alert-body">{a.body}</p>
                <div style={{ marginTop: 8, display: "flex", gap: 12 }}>
                  <a className="cd-link" href={a.series === "raw" ? "#raw" : `#series-${a.series}`}>
                    See the series →
                  </a>
                  <button
                    type="button"
                    className="cd-link"
                    onClick={() => assistant.ask(`Why was ${a.name.toLowerCase()} high in ${a.label}?`)}
                  >
                    Ask assistant →
                  </button>
                </div>
              </li>
            ))}
            {!d.alerts.length ? (
              <li className="is-ok">
                <span className="cd-alert-title">No point above 3σ and none close to it.</span>
              </li>
            ) : null}
          </ul>
        </section>
      </div>

      <section className="cd-card" id="raw">
        <div className="cd-card-title">
          <h2>Raw materials and packaging vs target, € per month</h2>
          <SourceBadge source={d.raw.source} />
        </div>
        <p className="cd-card-hint">
          Actual minus order target cost ({d.raw.origin}). Negative = below target. The year total ties to Cost
          Blocks. It overlaps the order variances above, so it is not added to the stack.
        </p>
        <div className="cd-table-wrap">
          <table className="cd-table cd-table-compact">
            <thead>
              <tr>
                <th>Material group</th>
                {d.periods.map((p) => (
                  <th key={p.id} className="num">
                    {p.label}
                  </th>
                ))}
                <th className="num">Year</th>
              </tr>
            </thead>
            <tbody>
              {d.raw.groups.map((g) => (
                <tr key={g.name}>
                  <td>{g.name}</td>
                  {d.periods.map((p) => (
                    <td key={p.id} className={"num " + ((g.values[p.id] || 0) > 0 ? "is-loss" : "is-gain")}>
                      {eur(g.values[p.id] || 0, 0)}
                    </td>
                  ))}
                  <td className="num" style={{ fontWeight: 600 }}>
                    {eur(g.ytd)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <div className="cd-grid cd-grid-2">
        <section className="cd-card">
          <div className="cd-card-title">
            <h2>Top 5 losses · year to date</h2>
          </div>
          <div className="cd-table-wrap">
            <table className="cd-table">
              <thead>
                <tr>
                  <th>#</th>
                  <th>Loss</th>
                  <th>Type</th>
                  <th className="num">€ YTD</th>
                  <th>Share</th>
                  <th>Trend</th>
                </tr>
              </thead>
              <tbody>
                {d.top.map((t) => (
                  <tr key={t.name}>
                    <td>{t.rank}</td>
                    <td>{t.name}</td>
                    <td>{t.type}</td>
                    <td className="num">{eur(t.eur)}</td>
                    <td>
                      <div className="cd-bar-cell">
                        <div className="cd-bar-track">
                          <div className="cd-bar-fill" style={{ width: `${t.pct}%`, background: TONE[t.series] }} />
                        </div>
                      </div>
                    </td>
                    <td>
                      <span
                        className={
                          "cd-kpi-delta is-" + (t.trend_eur > 1000 ? "up" : t.trend_eur < -1000 ? "down" : "mute")
                        }
                        style={{ margin: 0 }}
                        title="Average of the last 3 periods vs the 3 before"
                      >
                        {t.trend_eur > 1000 ? "▲" : t.trend_eur < -1000 ? "▼" : "—"} {eur(t.trend_eur)}/mo
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="cd-card">
          <div className="cd-card-title">
            <h2>Sorting loss · gross vs good m²</h2>
            <SourceBadge source={d.sorting ? d.sorting.source : "workbook"} />
          </div>
          {d.sorting ? <SortingBars sorting={d.sorting} /> : null}
          <div className="cd-card-title" style={{ marginTop: 14 }}>
            <h2>Downtime</h2>
            <span className="cd-src-badge is-gap">no source yet</span>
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

      <section className="cd-card">
        <div className="cd-card-title">
          <h2>How these numbers tie</h2>
        </div>
        <div className="cd-table-wrap">
          <table className="cd-table">
            <thead>
              <tr>
                <th>Check</th>
                <th className="num">Cockpit</th>
                <th className="num">Reference</th>
                <th className="num">Difference</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {d.ties.map((t) => (
                <tr key={t.series}>
                  <td>Year total vs Cost Blocks · {t.cost_blocks}</td>
                  <td className="num">{eur(t.cockpit_eur, 2)}</td>
                  <td className="num">{eur(t.blocks_eur, 2)}</td>
                  <td className="num">{t.diff_eur === null ? "–" : `€${t.diff_eur.toFixed(2)}`}</td>
                  <td>{t.diff_eur !== null && Math.abs(t.diff_eur) < 1 ? "✓" : "open"}</td>
                </tr>
              ))}
              {d.checks.map((c) => (
                <tr key={c.name}>
                  <td>
                    {c.name}
                    {c.note ? <span className="cd-matrix-wb">{c.note}</span> : null}
                  </td>
                  <td className="num">{eur(c.a_eur, 2)}</td>
                  <td className="num">{eur(c.b_eur, 2)}</td>
                  <td className="num">€{c.diff_eur.toFixed(2)}</td>
                  <td>{c.reconciles ? "✓" : "open"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="cd-card cd-ask" aria-labelledby="cd-ask-h">
        <div className="cd-card-title">
          <h2 id="cd-ask-h">Ask the loss assistant</h2>
        </div>
        <form
          className="cd-ask-input"
          onSubmit={(e) => {
            e.preventDefault();
            openAsk();
          }}
        >
          <input
            value={ask}
            onChange={(e) => setAsk(e.target.value)}
            placeholder="Your question"
            aria-label="Ask the loss assistant"
          />
          <button type="submit" aria-label="Send">
            <ArrowUp size={16} strokeWidth={2.2} aria-hidden="true" />
          </button>
        </form>
        <div className="cd-starters">
          {[
            "Why did the occupation variance jump in December?",
            "Which material group is furthest from target?",
            "What is a 1% cut in scrap variance worth a year?",
          ].map((s) => (
            <button key={s} type="button" onClick={() => openAsk(s)}>
              {s}
            </button>
          ))}
        </div>
      </section>
    </>
  );
}

function SortingBars({ sorting }) {
  const W = 340;
  const H = 120;
  const pad = { t: 8, r: 6, b: 22, l: 30 };
  const months = sorting.months;
  const max = Math.max(...months.map((m) => m.loss_pct), 1);
  const bw = (W - pad.l - pad.r) / months.length - 4;
  const flagged = new Set(sorting.abnormal.filter((a) => a.abnormal).map((a) => a.period));
  return (
    <>
      <p className="cd-card-hint">Sorting loss % per month. {sorting.note}</p>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Sorting loss per month">
        {months.map((m, i) => {
          const h = (m.loss_pct / max) * (H - pad.t - pad.b);
          const x = pad.l + i * (bw + 4);
          return (
            <g key={m.period}>
              <rect
                x={x}
                y={H - pad.b - h}
                width={bw}
                height={h}
                fill={flagged.has(m.period) ? "var(--danger)" : "var(--cd-material)"}
              >
                <title>{`${m.label}: ${m.loss_pct.toFixed(2)}% (${(m.gross_m2 / 1e3).toFixed(0)}k gross, ${(m.good_m2 / 1e3).toFixed(0)}k good m²)`}</title>
              </rect>
              <text x={x + bw / 2} y={H - 8} textAnchor="middle" fontSize="9" fill="var(--muted)">
                {m.label}
              </text>
            </g>
          );
        })}
        <text x={pad.l - 4} y={pad.t + 8} textAnchor="end" fontSize="9" fill="var(--muted)">
          {max.toFixed(1)}%
        </text>
      </svg>
    </>
  );
}

/* Wireframe fallback (data.js): demo data, shown when there is no live source for the plant. */

function DemoStackedChart({ weeks, range }) {
  const W = 720;
  const H = 220;
  const pad = { t: 16, r: 12, b: 36, l: 48 };
  const max = 250000;
  const n = weeks.length;
  const innerW = W - pad.l - pad.r;
  const innerH = H - pad.t - pad.b;
  const gap = 4;
  const bw = (innerW - gap * (n - 1)) / n;
  const yTicks = [0, 62500, 125000, 187500, 250000];

  const start = range === "week" ? n - 1 : range === "4wk" ? n - 4 : 0;

  return (
    <div className="cd-chart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Weekly losses stacked chart">
        {yTicks.map((v) => {
          const y = pad.t + innerH - (v / max) * innerH;
          return (
            <g key={v}>
              <line x1={pad.l} x2={W - pad.r} y1={y} y2={y} stroke="var(--line)" strokeWidth="1" />
              <text x={pad.l - 8} y={y + 3} textAnchor="end" fontSize="10" fill="var(--muted)">
                {v === 0 ? "€0" : `€${Math.round(v / 1000)}k`}
              </text>
            </g>
          );
        })}
        {weeks.map((w, i) => {
          const x = pad.l + i * (bw + gap);
          const hd = (w.dt / max) * innerH;
          const hs = (w.sc / max) * innerH;
          const hr = Math.max(1, (w.rm / max) * innerH);
          const faded = i < start;
          const op = faded ? 0.28 : 1;
          let y = pad.t + innerH;
          y -= hd;
          const yDt = y;
          y -= hs;
          const ySc = y;
          y -= hr;
          const yRm = y;
          return (
            <g key={w.label} opacity={op}>
              <rect x={x} y={yDt} width={bw} height={hd} fill="var(--cd-downtime)" rx="2" />
              <rect x={x} y={ySc} width={bw} height={hs} fill="var(--cd-scrap)" rx="2" />
              <rect x={x} y={yRm} width={bw} height={hr} fill="var(--cd-material)" rx="2" />
              {w.marker ? (
                <line
                  x1={x + bw / 2}
                  x2={x + bw / 2}
                  y1={pad.t}
                  y2={pad.t + innerH}
                  stroke="var(--ink)"
                  strokeDasharray="3 3"
                  strokeWidth="1"
                  opacity="0.35"
                />
              ) : null}
              {i % 2 === 0 ? (
                <text
                  x={x + bw / 2}
                  y={H - 12}
                  textAnchor="middle"
                  fontSize="10"
                  fill="var(--muted)"
                >
                  {w.label}
                </text>
              ) : null}
            </g>
          );
        })}
      </svg>
      <p className="cd-note" style={{ marginTop: 8 }}>
        {Object.values(COCKPIT.markers).map((m) => `┆ ${m}`).join("   ")}
      </p>
    </div>
  );
}

function DemoCockpit({ note, plantInfo }) {
  const assistant = useAladdinV2Assistant();
  const [range, setRange] = useState("26wk");
  useAladdinV2PageSnapshot({ page_id: "cockpit", ui: { range, demo: true } }, [range]);
  const [ask, setAsk] = useState("");

  const weeks = useMemo(
    () =>
      COCKPIT.downtime.map((dt, i) => ({
        label: weekLabel(i),
        dt,
        sc: COCKPIT.scrap[i],
        rm: COCKPIT.material[i],
        marker: Boolean(COCKPIT.markers[22 + i]),
      })),
    [],
  );

  function openAsk(text) {
    const draft = (text || ask).trim();
    if (!draft) return;
    assistant.ask(draft);
    if (!text) setAsk(""); // the question now sits in the dock
  }

  return (
    <div className="cd-page">
      <PageHead
        title="Loss cockpit"
        division={CONTEXT.division}
        plant={CONTEXT.plantAthy}
        period={CONTEXT.week}
        source={CONTEXT.sourceCockpit}
      >
        <button type="button" className="cd-chip" disabled>
          {CONTEXT.division}
        </button>
        <button type="button" className="cd-chip" disabled>
          {CONTEXT.plantAthy}
        </button>
        {plantInfo ? (
          <PlantSwitch plants={plantInfo.d.plants} plant={plantInfo.plant} onChange={plantInfo.setPlant} />
        ) : null}
        <div className="cd-seg" role="group" aria-label="Period">
          {[
            { id: "week", label: "Week" },
            { id: "4wk", label: "Last 4 wk" },
            { id: "26wk", label: "26 wk" },
          ].map((o) => (
            <button
              key={o.id}
              type="button"
              className={"cd-seg-btn" + (range === o.id ? " on" : "")}
              onClick={() => setRange(o.id)}
            >
              {o.label}
            </button>
          ))}
        </div>
      </PageHead>
      {note ? <p className="cd-source-note">{note}</p> : null}
      {plantInfo ? <NoLiveNote d={plantInfo.d} /> : null}

      <dl className="cd-kpis">
        {COCKPIT.kpis.map((k) => (
          <div key={k.label}>
            <dt>
              {k.series ? <i className={"cd-kpi-dot is-" + k.series} aria-hidden="true" /> : null}
              {k.label}
            </dt>
            <dd>
              {k.value}
              <span className={"cd-kpi-delta is-" + k.deltaTone}>{k.delta}</span>
              <span className="cd-kpi-sub">{k.sub}</span>
            </dd>
          </div>
        ))}
      </dl>

      <div className="cd-grid cd-grid-2">
        <section className="cd-card">
          <div className="cd-card-title">
            <h2>Weekly losses, €</h2>
          </div>
          <p className="cd-card-hint">
            Downtime valued at lost contribution per line-hour · scrap at material + conversion cost,
            net of recycled trim
          </p>
          <div className="cd-legend">
            <span>
              <i style={{ background: "var(--cd-downtime)" }} /> Downtime
            </span>
            <span>
              <i style={{ background: "var(--cd-scrap)" }} /> Scrap
            </span>
            <span>
              <i style={{ background: "var(--cd-material)" }} /> Raw-material variance
            </span>
          </div>
          <DemoStackedChart weeks={weeks} range={range} />
        </section>

        <section className="cd-card">
          <div className="cd-card-title">
            <h2>Abnormalities detected</h2>
            <span className="cd-card-hint" style={{ margin: 0 }}>
              vs 3σ baseline · weekly scan
            </span>
          </div>
          <ul className="cd-alerts">
            {COCKPIT.alerts.map((a) => (
              <li key={a.title} className={"is-" + a.tone}>
                <div className="cd-alert-top">
                  <span className="cd-alert-sev">{a.sev}</span>
                  <span className="cd-alert-eur">{a.eur}</span>
                </div>
                <span className="cd-alert-title">{a.title}</span>
                <p className="cd-alert-body">{a.body}</p>
                <span className="cd-alert-owner">{a.owner}</span>
                <div style={{ marginTop: 8 }}>
                  <button type="button" className="cd-link" onClick={() => assistant.open()}>
                    Ask assistant →
                  </button>
                </div>
              </li>
            ))}
          </ul>
        </section>
      </div>

      <section className="cd-card">
        <div className="cd-card-title">
          <h2>Top 5 losses · last 4 weeks (W44–W47)</h2>
        </div>
        <div className="cd-table-wrap">
          <table className="cd-table">
            <thead>
              <tr>
                <th>#</th>
                <th>Loss</th>
                <th>Type</th>
                <th>Where</th>
                <th className="num">€ (4 wk)</th>
                <th>Share</th>
                <th>Trend</th>
              </tr>
            </thead>
            <tbody>
              {COCKPIT.top.map((t) => (
                <tr key={t.rank}>
                  <td>{t.rank}</td>
                  <td>{t.name}</td>
                  <td>{t.type}</td>
                  <td>{t.where}</td>
                  <td className="num">{t.eur}</td>
                  <td>
                    <div className="cd-bar-cell">
                      <div className="cd-bar-track">
                        <div
                          className={"cd-bar-fill is-" + t.series}
                          style={{ width: `${t.pct}%` }}
                        />
                      </div>
                    </div>
                  </td>
                  <td>
                    <span className={"cd-kpi-delta is-" + t.trendTone} style={{ margin: 0 }}>
                      {t.trend}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="cd-card cd-ask" aria-labelledby="cd-ask-h">
        <div className="cd-card-title">
          <h2 id="cd-ask-h">Ask the loss assistant</h2>
        </div>
        <p className="cd-card-hint">
          Plain-language questions over the same governed data. Every answer shows its numbers, its
          source tables and the SQL it ran.
        </p>
        <form
          className="cd-ask-input"
          onSubmit={(e) => {
            e.preventDefault();
            openAsk();
          }}
        >
          <input
            value={ask}
            onChange={(e) => setAsk(e.target.value)}
            placeholder="Your question"
            aria-label="Ask the loss assistant"
          />
          <button type="submit" aria-label="Send">
            <ArrowUp size={16} strokeWidth={2.2} aria-hidden="true" />
          </button>
        </form>
        <div className="cd-starters">
          {COCKPIT.starters.map((s) => (
            <button key={s} type="button" onClick={() => openAsk(s)}>
              {s}
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
