// Artifact kinds map to renderers through this registry. To add a kind, add one entry here.
// Each artifact's `data` shape is documented next to its renderer. Every kind also carries `data.text` for copy and download.
import { renderRich } from "./richText.jsx";

export const KIND_ICON = { chart: "chart", table: "table", query: "query", doc: "doc" };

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

export const ARTIFACT_RENDERERS = {
  chart: ChartArtifact,
  table: TableArtifact,
  query: QueryArtifact,
  doc: DocArtifact,
};

export function ArtifactBody({ artifact, view, onView }) {
  const Renderer = ARTIFACT_RENDERERS[artifact.kind] ?? UnknownArtifact;
  return <Renderer artifact={artifact} view={view} onView={onView} />;
}
