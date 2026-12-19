import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { BarChart3, Check, Cpu, ExternalLink, MemoryStick, Plug } from "lucide-react";
import * as profileApi from "../../../api/profile.js";
import { DatabricksIcon, MicrosoftIcon } from "../../../assets/connectors/index.js";
import { formatCount, formatPeriod, usageBars as toUsageBars } from "../../../lib/usage.js";
import PageHead from "./PageHead.jsx";
import { useAssistantStore } from "./assistant-page/useAssistantStore.jsx";
import "./dashboard.css";
import "./personalization.css";

export default function Personalization() {
  const { state, dispatch } = useAssistantStore();
  const [usage, setUsage] = useState({ status: "loading", data: null });
  const [memory, setMemory] = useState({ status: "loading", enabled: false, items: [] });
  const [connectors, setConnectors] = useState({ msConnected: false, spConnected: false, loaded: false });

  useEffect(() => {
    let active = true;

    profileApi
      .usage()
      .then((data) => active && setUsage({ status: "ready", data }))
      .catch(() => active && setUsage({ status: "error", data: null }));

    profileApi
      .memory()
      .then((data) => {
        if (!active) return;
        setMemory({
          status: "ready",
          enabled: Boolean(data?.enabled),
          items: Array.isArray(data?.items) ? data.items : [],
        });
      })
      .catch(() => active && setMemory({ status: "error", enabled: false, items: [] }));

    Promise.allSettled([profileApi.msStatus(), profileApi.spStatus()]).then(([msRes, spRes]) => {
      if (!active) return;
      setConnectors({
        msConnected: msRes.status === "fulfilled" && Boolean(msRes.value?.connected),
        spConnected: spRes.status === "fulfilled" && Boolean(spRes.value?.connected),
        loaded: true,
      });
    });

    return () => {
      active = false;
    };
  }, []);

  const bars = useMemo(() => toUsageBars(usage.data), [usage.data]);
  const stat = (key) => (usage.status === "ready" ? formatCount(usage.data?.[key]) : "—");

  return (
    <div className="cd-page">
      <PageHead
        title="Personalization"
        division="Aladdin V2"
        plant="Usage, memory, models & connectors"
        period={usage.status === "ready" ? formatPeriod(usage.data?.period) : "Workspace settings"}
      />

      <div className="av2-pers-grid">
        {/* 1. Usage */}
        <section className="av2-pers-card" aria-labelledby="pers-usage-h">
          <div className="av2-pers-head">
            <div className="av2-pers-title">
              <span className="av2-pers-icon" aria-hidden="true">
                <BarChart3 size={17} strokeWidth={1.9} />
              </span>
              <div>
                <h2 id="pers-usage-h">Usage</h2>
                <p className="av2-pers-sub">
                  {usage.status === "ready"
                    ? `Activity for ${formatPeriod(usage.data?.period)} (UTC)`
                    : usage.status === "loading"
                      ? "Loading usage..."
                      : "Usage metrics unavailable"}
                </p>
              </div>
            </div>
          </div>

          <dl className="av2-pers-stats">
            <div>
              <dt>Tokens</dt>
              <dd>{stat("tokens")}</dd>
            </div>
            <div>
              <dt>Messages</dt>
              <dd>{stat("messages")}</dd>
            </div>
            <div>
              <dt>Runs</dt>
              <dd>{stat("runs")}</dd>
            </div>
          </dl>

          {bars.length > 0 ? (
            <div className="av2-pers-bars">
              {bars.map((b) => (
                <div key={b.id} className="av2-pers-bar-row">
                  <div className="av2-pers-bar-meta">
                    <span>{b.name}</span>
                    <span>
                      {b.tokens} ({b.pct}%)
                    </span>
                  </div>
                  <div className="av2-pers-bar-track">
                    <div className="av2-pers-bar-fill" style={{ width: `${Math.min(100, b.pct)}%` }} />
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="av2-pers-note">
              {usage.status === "ready" ? "No module token usage recorded yet this period." : "Connect to view breakdown."}
            </p>
          )}
        </section>

        {/* 2. Memory */}
        <section className="av2-pers-card" aria-labelledby="pers-memory-h">
          <div className="av2-pers-head">
            <div className="av2-pers-title">
              <span className="av2-pers-icon" aria-hidden="true">
                <MemoryStick size={17} strokeWidth={1.9} />
              </span>
              <div>
                <h2 id="pers-memory-h">Memory</h2>
                <p className="av2-pers-sub">Persistent assistant context across sessions</p>
              </div>
            </div>
            <span className={"av2-pers-pill" + (memory.enabled ? " is-ok" : "")}>
              {memory.status === "loading" ? "Checking..." : memory.enabled ? "Enabled" : "Off"}
            </span>
          </div>

          {memory.items.length > 0 ? (
            <ul className="av2-pers-list">
              {memory.items.map((item) => (
                <li key={item.id} className="av2-pers-item">
                  <div>
                    <p className="av2-pers-item-title">{item.text}</p>
                    {item.source ? <p className="av2-pers-item-desc">{item.source}</p> : null}
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <p className="av2-pers-note">
              {memory.status === "loading"
                ? "Loading stored memory..."
                : memory.status === "error"
                  ? "Memory service is unavailable right now."
                  : "No saved memory items yet."}
            </p>
          )}
        </section>

        {/* 3. Models Available */}
        <section className="av2-pers-card" aria-labelledby="pers-models-h">
          <div className="av2-pers-head">
            <div className="av2-pers-title">
              <span className="av2-pers-icon" aria-hidden="true">
                <Cpu size={17} strokeWidth={1.9} />
              </span>
              <div>
                <h2 id="pers-models-h">Models available</h2>
                <p className="av2-pers-sub">Choose the default model for Aladdin V2 chats</p>
              </div>
            </div>
            <span className="av2-pers-pill is-accent">{state.models.length} available</span>
          </div>

          {state.models.length > 0 ? (
            <ul className="av2-pers-list">
              {state.models.map((m) => {
                const active = m.id === state.selectedModelId;
                return (
                  <li key={m.id} className="av2-pers-item">
                    <div>
                      <p className="av2-pers-item-title">
                        {m.label}
                        {m.isDefault ? " (Server default)" : ""}
                      </p>
                      <p className="av2-pers-item-desc">
                        {[m.family, m.description].filter(Boolean).join(" · ") || m.id}
                      </p>
                    </div>
                    <button
                      type="button"
                      className={"av2-pers-btn" + (active ? " is-active" : "")}
                      onClick={() => dispatch({ type: "pick-model", modelId: m.id })}
                    >
                      {active ? (
                        <>
                          <Check size={13} strokeWidth={2.2} aria-hidden="true" />
                          Selected
                        </>
                      ) : (
                        "Use model"
                      )}
                    </button>
                  </li>
                );
              })}
            </ul>
          ) : (
            <p className="av2-pers-note">
              {state.modelsError || "No models returned by agent_server."}
            </p>
          )}
        </section>

        {/* 4. Connectors */}
        <section className="av2-pers-card" aria-labelledby="pers-conn-h">
          <div className="av2-pers-head">
            <div className="av2-pers-title">
              <span className="av2-pers-icon" aria-hidden="true">
                <Plug size={17} strokeWidth={1.9} />
              </span>
              <div>
                <h2 id="pers-conn-h">Connectors</h2>
                <p className="av2-pers-sub">Data sources and enterprise integrations</p>
              </div>
            </div>
          </div>

          <ul className="av2-pers-list">
            <li className="av2-pers-item">
              <div className="av2-pers-item-main">
                <DatabricksIcon size={24} />
                <div>
                  <p className="av2-pers-item-title">Databricks Lakehouse</p>
                  <p className="av2-pers-item-desc">Workspace, Unity Catalog, SQL warehouses & AI assets</p>
                </div>
              </div>
              <Link className="av2-pers-btn" to="/connectors/databricks">
                Configure
                <ExternalLink size={12} strokeWidth={2} aria-hidden="true" />
              </Link>
            </li>
            <li className="av2-pers-item">
              <div className="av2-pers-item-main">
                <MicrosoftIcon size={24} />
                <div>
                  <p className="av2-pers-item-title">Microsoft 365 & SharePoint</p>
                  <p className="av2-pers-item-desc">
                    {connectors.loaded
                      ? connectors.msConnected || connectors.spConnected
                        ? "Connected"
                        : "Not connected"
                      : "Checking status..."}
                  </p>
                </div>
              </div>
              <Link className="av2-pers-btn" to="/connectors/ms-office">
                Configure
                <ExternalLink size={12} strokeWidth={2} aria-hidden="true" />
              </Link>
            </li>
          </ul>
        </section>
      </div>
    </div>
  );
}
