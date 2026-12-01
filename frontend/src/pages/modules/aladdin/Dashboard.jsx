import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowUp, CircleAlert, Upload } from "lucide-react";
import CreateProjectDialog from "./components/CreateProjectDialog.jsx";
import { useUser } from "../../../context/index.js";
import { api } from "../../../api/index.js";
import { useFlowConfig } from "../../../modules/aladdin/flows.js";
import { useAladdin } from "./store.jsx";
import "./dashboard.css";

function greeting(name) {
  const hour = new Date().getHours();
  const first = (name || "there").trim().split(/\s+/)[0] || "there";
  const part = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
  return `${part}, ${first}`;
}

function longDate(now = new Date()) {
  return now.toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric" });
}

function convAge(iso) {
  const seconds = (Date.now() - new Date(iso).getTime()) / 1000;
  if (Number.isNaN(seconds) || seconds < 60) return "now";
  if (seconds < 3600) return `${Math.round(seconds / 60)} m`;
  if (seconds < 86400) return `${Math.round(seconds / 3600)} h`;
  return `${Math.round(seconds / 86400)} d`;
}

export default function Dashboard() {
  const navigate = useNavigate();
  const { user } = useUser();
  const { home, loading, error } = useAladdin();
  const cfg = useFlowConfig();
  const [ask, setAsk] = useState("");
  const [convs, setConvs] = useState([]);

  useEffect(() => {
    api.aladdin.conversations().then((d) => setConvs(d.conversations || [])).catch(() => {});
  }, []);

  function openAsk(text) {
    const draft = (text || "").trim();
    if (!draft) return;
    navigate("/aladdin/chat", { state: { draft, draftId: Date.now() } });
  }

  const stageLabel = (home.stageBars || []).map((bar) => `${bar.label} ${bar.count}`).join(", ");

  if (loading) {
    return (
      <div className="ala-home">
        <p className="ala-home-empty">Loading dashboard…</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="ala-home">
        <p className="ala-home-empty">{error}</p>
      </div>
    );
  }

  return (
    <div className="ala-home">
      <header className="ala-home-head">
        <div>
          <p className="ala-home-date">{longDate()}</p>
          <h1>{greeting(user?.name)}</h1>
          <p className="ala-home-tagline">{cfg.tagline}</p>
        </div>
        <CreateProjectDialog variant="home" />
      </header>

      <dl className="ala-home-kpis">
        {home.kpis.map((kpi) => (
          <div key={kpi.label}>
            <dt>{kpi.label}</dt>
            <dd>{kpi.value}</dd>
          </div>
        ))}
      </dl>

      <div className="ala-home-row">
        <section className="ala-home-card" aria-labelledby="attn-h">
          <div className="ala-home-card-title">
            <h2 id="attn-h">{cfg.cards.attention}</h2>
            <span className="ala-home-count">{home.attention.length}</span>
          </div>
          {home.attention.length ? (
            <ul className="ala-home-attn">
              {home.attention.map((item) => (
                <li key={item.id}>
                  <span className={"ala-home-attn-icon" + (item.kind === "gaps" ? " is-warn" : "")}>
                    {item.kind === "gaps" ? (
                      <CircleAlert size={17} strokeWidth={1.9} aria-hidden="true" />
                    ) : (
                      <Upload size={17} strokeWidth={1.75} aria-hidden="true" />
                    )}
                  </span>
                  <span className="ala-home-attn-copy">
                    <span>{item.title}</span>
                    <span>{item.subtitle}</span>
                  </span>
                  <Link to={item.to} className="ala-home-ghost">{item.action}</Link>
                </li>
              ))}
            </ul>
          ) : (
            <p className="ala-home-empty">{cfg.cards.empty}</p>
          )}
        </section>

        <section className="ala-home-card ala-home-ask" aria-labelledby="ask-h">
          <div className="ala-home-ask-head">
            <h2 id="ask-h">{cfg.askTitle}</h2>
            <span className="ala-home-pill">All {cfg.projects.title.toLowerCase()}</span>
          </div>
          <form
            className="ala-home-ask-field"
            onSubmit={(event) => {
              event.preventDefault();
              openAsk(ask);
            }}
          >
            <label className="sr-only" htmlFor="ala-home-ask">{cfg.askLabel}</label>
            <input
              id="ala-home-ask"
              type="text"
              value={ask}
              onChange={(event) => setAsk(event.target.value)}
              placeholder={cfg.askPlaceholder}
            />
            <button type="submit" aria-label="Send" disabled={!ask.trim()}>
              <ArrowUp size={16} strokeWidth={2} aria-hidden="true" />
            </button>
          </form>
          <div className="ala-home-prompts">
            {cfg.askPrompts.map((prompt) => (
              <button key={prompt} type="button" onClick={() => openAsk(prompt)}>
                {prompt}
              </button>
            ))}
          </div>
          <div className="ala-home-recent">
            <p>Recent conversations</p>
            {convs.slice(0, 3).map((conv) => (
              <Link key={conv.id} to={`/aladdin/chat/c/${conv.id}`}>
                <span>{conv.title}</span>
                <span>{convAge(conv.updated_at)}</span>
              </Link>
            ))}
          </div>
        </section>
      </div>

      <div className="ala-home-row">
        <section className="ala-home-card" aria-labelledby="proj-h">
          <div className="ala-home-card-head">
            <div>
              <h2 id="proj-h">{cfg.cards.projects}</h2>
              <p>
                {home.counts.active} active · {home.counts.onHold} on hold · {home.counts.completed} completed
              </p>
            </div>
            <Link to="/aladdin/chat" className="ala-home-more">
              All {cfg.projects.title.toLowerCase()} →
            </Link>
          </div>

          <div className="ala-home-stages" role="img" aria-label={`Projects by stage: ${stageLabel}`}>
            {home.stageBars.map((bar) => (
              <div key={bar.key}>
                <div className={"ala-home-stage-bar" + (bar.count ? " is-on" : "")} />
                <p>
                  {bar.label} <strong>{bar.count}</strong>
                </p>
              </div>
            ))}
          </div>

          <div className="ala-home-table-wrap">
            <table className="ala-home-table">
              <thead>
                <tr>
                  <th scope="col">Project</th>
                  <th scope="col">Stage</th>
                  <th scope="col">Owner</th>
                  <th scope="col">Updated</th>
                </tr>
              </thead>
              <tbody>
                {home.rows.map((row) => (
                  <tr key={row.id}>
                    <td>
                      <Link to="/aladdin/chat">{row.name}</Link>
                      <span>{row.projectId}</span>
                    </td>
                    <td>
                      <span className="ala-home-pips" aria-hidden="true">
                        {row.stage.pips.map((pip, index) => (
                          <span key={index} className={`is-${pip}`} />
                        ))}
                      </span>
                      <span>
                        {row.stage.label}
                        {row.stage.hint ? (
                          <span className={"ala-home-hint is-" + row.stage.hintTone}> · {row.stage.hint}</span>
                        ) : null}
                      </span>
                    </td>
                    <td>{row.owner}</td>
                    <td>{row.updatedLabel}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="ala-home-card" aria-labelledby="spend-h">
          <div className="ala-home-card-head">
            <h2 id="spend-h">{cfg.cards.right}</h2>
            <Link to="/aladdin/chat" className="ala-home-more">
              Details →
            </Link>
          </div>
          <p className="ala-home-spend">{home.spendTotal}</p>
          {home.spendLine ? <p className="ala-home-spend-line">{home.spendLine}</p> : null}
          {home.spendByCategory.length ? (
            <>
              <p className="ala-home-vendors-label">{cfg.cards.rightCategories}</p>
              <ul className="ala-home-cats">
                {home.spendByCategory.map((row) => (
                  <li key={row.category}>
                    <span>
                      <span>{row.category}</span>
                      <span>{row.amount}</span>
                    </span>
                    <span className="ala-home-vendor-bar">
                      <span style={{ width: `${row.barWidth}%` }} />
                    </span>
                  </li>
                ))}
              </ul>
            </>
          ) : null}
          <p className="ala-home-vendors-label">{cfg.cards.rightList}</p>
          <ol className="ala-home-vendors">
            {home.topVendors.map((vendor) => (
              <li key={vendor.name}>
                <span>
                  <span>{vendor.name}</span>
                  <span>{vendor.amount}</span>
                </span>
                <span className="ala-home-vendor-bar">
                  <span style={{ width: `${vendor.barWidth}%` }} />
                </span>
              </li>
            ))}
          </ol>
        </section>
      </div>
    </div>
  );
}
