import { useAladdinV2PageSnapshot } from "./assistant/pageContext.jsx";
import PageHead from "./PageHead.jsx";
import { ARCHITECTURE } from "./data.js";
import "./dashboard.css";

export default function DataPage() {
  useAladdinV2PageSnapshot({ page_id: "data" }, []);
  return (
    <div className="cd-page">
      <PageHead
        title="Data & architecture"
        period="How the module is fed · built on MDP (Databricks) + Unity Catalog"
      />

      <div className="cd-stages">
        {ARCHITECTURE.stages.map((s) => (
          <article key={s.step} className={"cd-stage" + (s.dark ? " is-dark" : "")}>
            <div className="cd-stage-step">{s.step}</div>
            <h3>{s.title}</h3>
            <ul>
              {s.items.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </article>
        ))}
      </div>

      <section className="cd-card">
        <div className="cd-card-title">
          <h2>
            Gold star schema · <code>cd_gold</code>
          </h2>
        </div>
        <p className="cd-card-hint">
          Dummy dataset for the PoC: 26 weeks, Athy. Every table carries plant_id, so other plants and
          divisions drop in.
        </p>
        <div className="cd-grid cd-grid-3">
          {ARCHITECTURE.tables.map((t) => (
            <article
              key={t.name}
              className={"cd-card cd-table-card" + (t.series ? " is-" + t.series : "")}
              style={{ padding: 12 }}
            >
              <h3 style={{ fontFamily: "var(--mono)", fontSize: 13 }}>{t.name}</h3>
              <p className="cd-card-hint" style={{ marginBottom: 4 }}>
                {t.rows} rows · {t.src}
              </p>
              <div className="cols">{t.cols}</div>
            </article>
          ))}
        </div>
      </section>

      <div className="cd-grid cd-grid-3">
        {ARCHITECTURE.rules.map((r) => (
          <section key={r.title} className="cd-card">
            <h2>{r.title}</h2>
            <p
              style={{
                margin: "8px 0",
                fontFamily: "var(--mono)",
                fontSize: 12,
                color: "var(--accent)",
              }}
            >
              {r.formula}
            </p>
            <p className="cd-note">{r.body}</p>
          </section>
        ))}
      </div>
    </div>
  );
}
