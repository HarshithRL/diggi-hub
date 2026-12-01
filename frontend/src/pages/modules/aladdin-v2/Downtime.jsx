import { useMemo, useState } from "react";
import { useAladdinV2Assistant, useAladdinV2PageSnapshot } from "./assistant/pageContext.jsx";
import PageHead from "./PageHead.jsx";
import { CONTEXT, DOWNTIME, weekLabel } from "./data.js";
import "./dashboard.css";

function VacuumChart({ hours, stops, threshold }) {
  const W = 640;
  const H = 200;
  const pad = { t: 20, r: 12, b: 32, l: 36 };
  const maxH = 32;
  const n = hours.length;
  const innerW = W - pad.l - pad.r;
  const innerH = H - pad.t - pad.b;
  const gap = 3;
  const bw = (innerW - gap * (n - 1)) / n;
  const baseY = pad.t + innerH - (5 / maxH) * innerH;

  return (
    <div className="cd-chart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="HM2 vacuum hours per week">
        <line
          x1={pad.l}
          x2={W - pad.r}
          y1={baseY}
          y2={baseY}
          stroke="var(--muted)"
          strokeDasharray="4 3"
          strokeWidth="1"
        />
        <text x={W - pad.r} y={baseY - 4} textAnchor="end" fontSize="10" fill="var(--muted)">
          normal: 5.0 h / wk
        </text>
        {hours.map((h, i) => {
          const x = pad.l + i * (bw + gap);
          const barH = Math.max(1, (h / maxH) * innerH);
          const y = pad.t + innerH - barH;
          const hot = h > threshold;
          return (
            <g key={i}>
              <rect
                x={x}
                y={y}
                width={bw}
                height={barH}
                rx="2"
                fill={hot ? "var(--cd-scrap)" : "var(--cd-downtime)"}
                opacity={hot ? 1 : 0.55}
              />
              {stops[i] ? (
                <text
                  x={x + bw / 2}
                  y={y - 4}
                  textAnchor="middle"
                  fontSize="9"
                  fill="var(--ink)"
                  fontWeight="600"
                >
                  {stops[i]}
                </text>
              ) : null}
              {i % 3 === 0 ? (
                <text
                  x={x + bw / 2}
                  y={H - 10}
                  textAnchor="middle"
                  fontSize="10"
                  fill="var(--muted)"
                >
                  {weekLabel(i)}
                </text>
              ) : null}
            </g>
          );
        })}
      </svg>
    </div>
  );
}

export default function Downtime() {
  const [line, setLine] = useState("All");
  const [shift, setShift] = useState("All");
  const assistant = useAladdinV2Assistant();
  useAladdinV2PageSnapshot({ page_id: "downtime", ui: { line, shift, demo: true } }, [line, shift]);

  const events = useMemo(() => {
    return DOWNTIME.events.filter((e) => {
      if (line !== "All" && e.line !== line) return false;
      if (shift !== "All" && e.shift !== shift) return false;
      return true;
    });
  }, [line, shift]);

  return (
    <div className="cd-page">
      <PageHead
        title="Downtime deep-dive"
        division={CONTEXT.division}
        plant={CONTEXT.plantAthy}
        period={CONTEXT.period4wk}
        source={CONTEXT.sourceDowntime}
      >
        <button type="button" className="cd-chip" disabled>
          {CONTEXT.division}
        </button>
        <button type="button" className="cd-chip" disabled>
          {CONTEXT.plantAthy}
        </button>
        <label className="cd-chip" style={{ cursor: "pointer" }}>
          Line
          <select
            value={line}
            onChange={(e) => setLine(e.target.value)}
            style={{ border: 0, background: "transparent", font: "inherit" }}
          >
            <option value="All">All lines</option>
            {DOWNTIME.lines.map((l) => (
              <option key={l.id} value={l.id}>
                {l.id}
              </option>
            ))}
          </select>
        </label>
        <label className="cd-chip" style={{ cursor: "pointer" }}>
          Shift
          <select
            value={shift}
            onChange={(e) => setShift(e.target.value)}
            style={{ border: 0, background: "transparent", font: "inherit" }}
          >
            <option value="All">All</option>
            <option value="A">A</option>
            <option value="B">B</option>
            <option value="C">C</option>
          </select>
        </label>
      </PageHead>

      <div className="cd-line-cards">
        {DOWNTIME.lines.map((l) => {
          const tone = l.avail < 80 ? "is-bad" : l.avail < 85 ? "is-warn" : "";
          return (
            <article key={l.id} className={"cd-line-card " + tone}>
              <div className="cd-line-id">{l.id}</div>
              <div className="cd-line-desc">{l.desc}</div>
              <div className="cd-line-avail">{l.avail}%</div>
              <div className="cd-line-meta">
                <span>Availability</span>
                <span>
                  {l.h} h lost · {l.eur}
                </span>
                <span>
                  {l.n} stops · {l.rate}/h
                </span>
              </div>
            </article>
          );
        })}
      </div>

      <div className="cd-grid cd-grid-2">
        <section className="cd-card">
          <div className="cd-card-title">
            <h2>Pareto by reason, € · last 4 weeks</h2>
          </div>
          <p className="cd-card-hint">All lines · top 8 reasons = €390k of €419k (93%)</p>
          <div className="cd-hbar">
            {DOWNTIME.pareto.map((p) => (
              <div key={p.name} className="cd-hrow">
                <div className="lbl">{p.name}</div>
                <div className="cd-bar-track">
                  <div
                    className={"cd-bar-fill " + (p.muted ? "" : "is-downtime")}
                    style={{
                      width: `${p.pct}%`,
                      background: p.muted ? "color-mix(in srgb, var(--cd-downtime) 45%, var(--surface-2))" : undefined,
                    }}
                  />
                </div>
                <div className="cap">
                  {p.eur} · {p.cum}
                </div>
              </div>
            ))}
          </div>
          <p className="cd-note" style={{ marginTop: 12 }}>
            Right column: cumulative share. Planned stops shown separately in the cost matrix.
          </p>
        </section>

        <section className="cd-card">
          <div className="cd-card-title">
            <h2>HM2 · vacuum box / pump failures</h2>
            <button
              type="button"
              className="cd-link"
              onClick={() => assistant.ask("Explain the HM2 vacuum box / pump failures")}
            >
              Explain with assistant →
            </button>
          </div>
          <p className="cd-card-hint">Hours lost per week · orange = above 3σ of W22–W39 baseline</p>
          <VacuumChart
            hours={DOWNTIME.vacuumHours}
            stops={DOWNTIME.vacuumStops}
            threshold={DOWNTIME.vacuumMeta.threshold}
          />
          <dl className="cd-kpis" style={{ marginTop: 12 }}>
            <div>
              <dt>{DOWNTIME.vacuumMeta.stops}</dt>
              <dd>
                8
                <span className="cd-kpi-sub">{DOWNTIME.vacuumMeta.stopsVs}</span>
              </dd>
            </div>
            <div>
              <dt>Mean time to repair</dt>
              <dd>
                {DOWNTIME.vacuumMeta.mttr}
                <span className="cd-kpi-sub">{DOWNTIME.vacuumMeta.mttrVs}</span>
              </dd>
            </div>
            <div>
              <dt>HM2 cost · 4 wk</dt>
              <dd>
                {DOWNTIME.vacuumMeta.cost4wk}
                <span className="cd-kpi-sub">{DOWNTIME.vacuumMeta.excess}</span>
              </dd>
            </div>
          </dl>
        </section>
      </div>

      <section className="cd-card">
        <div className="cd-card-title">
          <h2>Longest stops · W46–W47</h2>
        </div>
        <p className="cd-card-hint">fact_downtime_event · 2,706 rows in period</p>
        <div className="cd-table-wrap">
          <table className="cd-table">
            <thead>
              <tr>
                <th>Event</th>
                <th>Start</th>
                <th>Line</th>
                <th>Reason</th>
                <th>Shift</th>
                <th className="num">Minutes</th>
                <th className="num">€</th>
                <th>Source</th>
              </tr>
            </thead>
            <tbody>
              {events.map((e) => (
                <tr key={e.id}>
                  <td>{e.id}</td>
                  <td>{e.ts}</td>
                  <td>{e.line}</td>
                  <td>{e.reason}</td>
                  <td>{e.shift}</td>
                  <td className="num">{e.min}</td>
                  <td className="num">{e.eur}</td>
                  <td>{e.src}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
