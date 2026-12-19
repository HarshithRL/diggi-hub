// Artifact kinds map to renderers through this registry. To add a kind, add one entry here.
// Each artifact's `data` shape is documented next to its renderer. Every kind also carries `data.text` for copy and download.
import { renderRich } from "./richText.jsx";

export const KIND_ICON = {
  chart: "chart",
  table: "table",
  query: "query",
  doc: "doc",
  dashboard: "chart",
  slides: "doc",
  worksheet: "table",
};

const AXIS_PX_PER_K = 0.8; // 200 px plot for a €250k axis, as in the design
const SERIES_COLORS = [
  { key: "downtime", label: "Downtime", cls: "c1" },
  { key: "scrap", label: "Scrap", cls: "c2" },
  { key: "raw", label: "Raw-material variance", cls: "c3" },
];

// data: { axisMax, series: [{week, downtime, scrap, raw, label?}], note }
function ChartArtifact({ artifact, view, onView }) {
  const { series, note, axisMax = 250 } = artifact.data;
  return (
    <div className="ax-art-stack">
      <div role="group" aria-label="View" className="ax-segmented">
        <button type="button" aria-pressed={String(view === "chart")} onClick={() => onView("chart")}>
          Chart
        </button>
        <button type="button" aria-pressed={String(view === "table")} onClick={() => onView("table")}>
          Table
        </button>
      </div>

      {view === "chart" ? (
        <>
          <div className="ax-legend">
            {SERIES_COLORS.map((c) => (
              <span key={c.key} className="ax-legend-item">
                <span className={"ax-swatch " + c.cls} />
                {c.label}
              </span>
            ))}
          </div>
          <div className="ax-chart">
            <div className="ax-axis" aria-hidden="true">
              <span>€{axisMax}k</span>
              <span>€{axisMax / 2}k</span>
              <span>€0</span>
            </div>
            <div className="ax-plot-wrap">
              <div className="ax-plot">
                {series.map((b) => (
                  <div
                    key={b.week}
                    className="ax-bar"
                    title={`${b.week}: downtime €${b.downtime}k, scrap €${b.scrap}k, raw material €${b.raw}k`}
                  >
                    <span className="ax-bar-label">{b.label || ""}</span>
                    <div className="ax-seg c3" style={{ height: px(b.raw) }} />
                    <div className="ax-seg c2" style={{ height: px(b.scrap) }} />
                    <div className="ax-seg c1" style={{ height: px(b.downtime) }} />
                  </div>
                ))}
              </div>
              <div className="ax-weeks">
                {series.map((b) => (
                  <span key={b.week}>{b.week}</span>
                ))}
              </div>
            </div>
          </div>
          {note && <div className="ax-muted ax-small">{note}</div>}
        </>
      ) : (
        <div role="table" aria-label="Weekly losses in thousands of euros" className="ax-data-table">
          <div className="ax-muted ax-small">€ thousands</div>
          <div role="row" className="ax-row ax-row-head">
            <span role="columnheader" className="ax-left">Week</span>
            <span role="columnheader">Downtime</span>
            <span role="columnheader">Scrap</span>
            <span role="columnheader">Raw mat.</span>
          </div>
          {series.map((b) => (
            <div role="row" key={b.week} className="ax-row">
              <span role="cell" className="ax-left">{b.week}</span>
              <span role="cell">{b.downtime}</span>
              <span role="cell">{b.scrap}</span>
              <span role="cell">{b.raw}</span>
            </div>
          ))}
        </div>
      )}
      <div className="ax-small ax-muted ax-footnote">
        Sample weekly series, rounded. It may not add up exactly to the cockpit's headline averages.
      </div>
    </div>
  );
}

function px(thousands) {
  return `${Math.round(thousands * AXIS_PX_PER_K)}px`;
}

// data: { columns: string[], rows: string[][], totalRow?: boolean }
function TableArtifact({ artifact }) {
  const { columns, rows, totalRow } = artifact.data;
  return (
    <div className="ax-table-scroll">
      <table className="ax-table">
        <thead>
          <tr>
            {columns.map((c, i) => (
              <th key={c} className={i === 0 ? "ax-left" : ""}>
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, ri) => {
            const isTotal = Boolean(totalRow) && ri === rows.length - 1;
            return (
              <tr key={r[0]} className={isTotal ? "is-total" : ""}>
                {r.map((cell, i) => (
                  <td key={i} className={i === 0 ? "ax-left" : ""}>
                    {cell}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

// data: { sql: string, note?: string }
function QueryArtifact({ artifact }) {
  const { sql, note } = artifact.data;
  return (
    <div className="ax-art-stack">
      <pre className="ax-code">{sql}</pre>
      {note && <div className="ax-muted ax-small">{note}</div>}
    </div>
  );
}

// data: { heading, meta?, warning?, blocks: [{p: string} | {ul: string[]}] }
function DocArtifact({ artifact }) {
  const { heading, meta, warning, blocks } = artifact.data;
  return (
    <div className="ax-doc">
      <div className="ax-doc-title">{heading}</div>
      {meta && <div className="ax-muted ax-small">{meta}</div>}
      {warning && <p className="ax-warn ax-small">{warning}</p>}
      {blocks.map((b, i) =>
        b.ul ? (
          <ul key={i}>
            {b.ul.map((item) => (
              <li key={item}>{renderRich(item)}</li>
            ))}
          </ul>
        ) : (
          <p key={i}>{renderRich(b.p)}</p>
        ),
      )}
    </div>
  );
}

function UnknownArtifact({ artifact }) {
  return <div className="ax-muted">No preview for this kind ({artifact.kind}).</div>;
}

function markNumeric(m) {
  const raw = m?.value ?? m?.revenue_at_risk_eur ?? m?.y ?? m?.n;
  if (typeof raw === "number" && Number.isFinite(raw)) return raw;
  if (typeof raw === "string") {
    const cleaned = raw.replace(/[€$£,\s]/g, "").replace(/([MmKk])$/, (_, s) => (s.toLowerCase() === "m" ? "e6" : "e3"));
    const n = Number(cleaned);
    return Number.isFinite(n) ? n : null;
  }
  return null;
}

function markDisplay(m) {
  if (m?.display != null) return String(m.display);
  if (m?.right != null) return String(m.right);
  const v = m?.value ?? m?.revenue_at_risk_eur ?? m?.y ?? "";
  return v === "" || v == null ? "" : String(v);
}

/** Compact ranked bar — mirrors Retail AI HBar layout without a retail page import. */
function DashHBar({ label, value, max, right, problem }) {
  const widthPct = Math.min(100, ((Number(value) || 0) / (max || 1)) * 100);
  return (
    <div className={`ax-dash-hbar${problem ? " is-problem" : ""}`} title={label}>
      <span className="ax-dash-hbar-label">{label}</span>
      <div className="ax-dash-hbar-track">
        <i className="ax-dash-hbar-fill" style={{ width: `${widthPct}%` }} />
      </div>
      <span className="ax-dash-hbar-right">{right}</span>
    </div>
  );
}

// data: { question, range?, kpis: [{label,value,baseline,problem?}], main?: {type, marks|rows|series} }
function DashboardArtifact({ artifact }) {
  const { question, range, kpis = [], main, note } = artifact.data || {};
  const marks = (main?.marks || main?.rows || main?.series || []).slice(0, 12);
  const numericMarks = marks
    .map((m, i) => {
      const n = markNumeric(m);
      return {
        key: m.label || m.name || m.id || `Row ${i + 1}`,
        label: m.label || m.name || m.id || `Row ${i + 1}`,
        n,
        right: markDisplay(m),
        problem: Boolean(m.problem),
      };
    })
    .filter((m) => m.n != null);
  const maxBar = Math.max(...numericMarks.map((m) => m.n), 1);
  const useBars = numericMarks.length > 0;

  return (
    <div className="ax-art-stack ax-dash">
      <div className="ax-dash-head">
        <div className="ax-doc-title">{question || artifact.title}</div>
        {range ? <div className="ax-muted ax-small ax-dash-range">{range}</div> : null}
      </div>

      {kpis.length > 0 ? (
        <div className="ax-dash-kpis" role="list" aria-label="Dashboard KPIs">
          {kpis.slice(0, 6).map((k) => (
            <div
              key={k.label}
              className={`ax-dash-kpi${k.problem ? " is-problem" : ""}`}
              role="listitem"
              title={k.baseline || ""}
            >
              <div className={`ax-dash-kpi-val${k.problem ? " is-danger" : ""}`}>{k.value}</div>
              <div className="ax-dash-kpi-label">
                {k.label}
                {k.problem ? " · attention" : ""}
              </div>
              {k.baseline ? <div className="ax-muted ax-small">{k.baseline}</div> : null}
            </div>
          ))}
        </div>
      ) : null}

      {marks.length > 0 ? (
        <div className="ax-dash-main" aria-label="Dashboard main view">
          {useBars
            ? numericMarks.map((m) => (
                <DashHBar key={m.key} label={m.label} value={m.n} max={maxBar} right={m.right} problem={m.problem} />
              ))
            : (
              <div role="table" className="ax-data-table">
                {marks.map((m, i) => {
                  const label = m.label || m.name || m.id || `Row ${i + 1}`;
                  return (
                    <div role="row" key={label} className="ax-row">
                      <span role="cell" className="ax-left">
                        {label}
                      </span>
                      <span role="cell">{markDisplay(m)}</span>
                    </div>
                  );
                })}
              </div>
            )}
        </div>
      ) : null}

      {note ? <div className="ax-muted ax-small">{note}</div> : null}
    </div>
  );
}

// data: { slides: [{ title, bullets?: string[], chart?: object }] }
function SlidesArtifact({ artifact }) {
  const slides = artifact.data?.slides || [];
  return (
    <div className="ax-art-stack">
      {slides.slice(0, 8).map((s, i) => (
        <div key={s.title || i} className="ax-doc" style={{ marginBottom: "0.75rem" }}>
          <div className="ax-doc-title">
            {i + 1}. {s.title || "Slide"}
          </div>
          {Array.isArray(s.bullets) && (
            <ul>
              {s.bullets.slice(0, 5).map((b) => (
                <li key={b}>{renderRich(b)}</li>
              ))}
            </ul>
          )}
        </div>
      ))}
    </div>
  );
}

// data: { sheet?, columns: string[], rows: (string|number)[][] }
function WorksheetArtifact({ artifact }) {
  const columns = artifact.data?.columns || [];
  const rows = artifact.data?.rows || [];
  return (
    <div className="ax-art-stack">
      {artifact.data?.sheet && <div className="ax-muted ax-small">{artifact.data.sheet}</div>}
      <TableArtifact artifact={{ data: { columns, rows, totalRow: false } }} />
    </div>
  );
}

export const ARTIFACT_RENDERERS = {
  chart: ChartArtifact,
  table: TableArtifact,
  query: QueryArtifact,
  doc: DocArtifact,
  dashboard: DashboardArtifact,
  slides: SlidesArtifact,
  worksheet: WorksheetArtifact,
};

export function ArtifactBody({ artifact, view, onView }) {
  const Renderer = ARTIFACT_RENDERERS[artifact.kind] ?? UnknownArtifact;
  return <Renderer artifact={artifact} view={view} onView={onView} />;
}
