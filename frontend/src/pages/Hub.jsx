import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Plus, Search } from "lucide-react";
import { api } from "../api/index.js";
import TopBar from "../components/TopBar.jsx";
import ModuleIcon from "../components/ModuleIcon.jsx";
import { useUser } from "../context/index.js";
import { isAdmin } from "../lib/access.js";
import { MODULE_HOME, moduleHomePath } from "../modules/index.js";

const DEV_CATEGORY = "Developer Section";

function ModuleTile({ module: m, onOpen }) {
  const showStats = !(m.id === "aladdin" || m.id === "aladdin-v2" || m.id === "retail-ai");
  return (
    <button
      className={"tile" + (m.category === DEV_CATEGORY ? " is-dev" : "")}
      onClick={() => onOpen(m)}
      aria-label={`Open ${m.name}`}
    >
      <div className="tile-top">
        <ModuleIcon moduleId={m.id} size={48} />
        {m.status === "beta" && <span className="badge-beta">Beta</span>}
      </div>
      <h3>{m.name}</h3>
      {m.tagline ? <p className="tile-tagline">{m.tagline}</p> : null}
      {m.capabilities?.length > 0 ? (
        <p className="tile-caps">{m.capabilities.slice(0, 3).join(", ")}</p>
      ) : null}
      <div className="tile-foot">
        {showStats && (
          <div className="tile-stats">
            <span><b>{m.sessions_this_week.toLocaleString("en-IN")}</b> sessions</span>
            <span><b>{m.accuracy}%</b> rated helpful</span>
          </div>
        )}
        <span className="tile-open" aria-hidden="true">Open</span>
      </div>
    </button>
  );
}

export default function Hub() {
  const navigate = useNavigate();
  const { user, status, authError } = useUser();
  const [data, setData] = useState(null);
  const [category, setCategory] = useState("All");
  const [q, setQ] = useState("");
  const [error, setError] = useState("");
  const [stuck, setStuck] = useState(false);

  useEffect(() => {
    if (status === "error") return undefined;
    const t = setTimeout(() => {
      api.modules({ category, q })
        .then((d) => {
          setData(d);
          setError("");
        })
        .catch((e) => setError(e.message));
    }, 160);
    return () => clearTimeout(t);
  }, [category, q, status]);

  const { mainModules, developerModules } = useMemo(() => {
    const allowed = new Set((user.modules || []).map((module) => module.slug));
    const modules = (data?.modules || []).filter((module) => allowed.has(module.id) && module.id !== "aladdin");
    if (category === DEV_CATEGORY) {
      return { mainModules: [], developerModules: modules };
    }
    if (category !== "All") {
      return { mainModules: modules, developerModules: [] };
    }
    return {
      mainModules: modules.filter((m) => m.category !== DEV_CATEGORY),
      developerModules: modules.filter((m) => m.category === DEV_CATEGORY),
    };
  }, [data, category, user.modules]);

  function openModule(m) {
    navigate(moduleHomePath(m.id));
  }

  // No hub access and no module grants: show the contact-admin state instead of the grid.
  const noAccess = Boolean(user.contactAdmin);
  const showEmpty = !noAccess && data && data.modules.length === 0;
  const showMain = !noAccess && mainModules.length > 0;
  const showDev = !noAccess && developerModules.length > 0;

  const firstName = user?.givenName || (user?.name || "").split(" ")[0];

  return (
    <div className="page hub hub-page">
      <TopBar user={user} settingsTo={isAdmin(user) ? "/admin" : undefined} />

      <div
        className="hub-scroll"
        tabIndex={0}
        aria-label="Accelerators"
        onScroll={(e) => {
          const next = e.currentTarget.scrollTop > 142;
          if (next !== stuck) setStuck(next);
        }}
      >
        <section className="hub-hero">
          <h1>{data?.greeting || (firstName ? `Hey ${firstName}` : "Hey")}</h1>
          <p>Choose a Diggibyte accelerator to get started.</p>
        </section>

        <div className={"hub-bar" + (stuck ? " is-stuck" : "")}>
          <label className="search">
            <Search size={20} strokeWidth={1.8} aria-hidden="true" />
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Search accelerators or capabilities"
              aria-label="Search accelerators or capabilities"
            />
            {q && <button className="clear" onClick={() => setQ("")} aria-label="Clear search">×</button>}
          </label>
          <div className="filters" role="tablist" aria-label="Filter by category">
            {(data?.categories || ["All"]).map((c) => (
              <button
                key={c}
                role="tab"
                aria-selected={category === c}
                className={"filter" + (category === c ? " is-active" : "")}
                onClick={() => setCategory(c)}
              >
                {c}
              </button>
            ))}
          </div>
        </div>

        <main className="hub-main">
          {status === "error" && (
            <div className="banner-error" role="alert">
              <strong>Could not sign you in.</strong> {authError}
            </div>
          )}

          {error && (
            <div className="banner-error" role="alert">
              <strong>Couldn't load modules.</strong> {error}
            </div>
          )}

          <section aria-label="Modules">
            {noAccess && (
              <section className="empty hub-contact-admin" role="status">
                <h3>You don’t have access to any modules yet.</h3>
                <p>Contact your admin to get access.</p>
              </section>
            )}

            {!noAccess && !data && !error && status !== "error" && (
              <div className="grid">
                {Array.from({ length: 1 }).map((_, i) => <div key={i} className="tile skeleton" />)}
              </div>
            )}

            {showEmpty && (
              <div className="empty">
                <h3>No accelerator matches “{q}”.</h3>
                <p>Try a different word or clear the search.</p>
                <button className="btn-ghost" onClick={() => { setQ(""); setCategory("All"); }}>Clear search</button>
              </div>
            )}

            {showMain && (
              <div className="grid">
                {mainModules.map((m) => (
                  <ModuleTile key={m.id} module={m} onOpen={openModule} />
                ))}
                {category === "All" && !q.trim() && (
                  <div className="tile-soon">
                    <span className="tile-soon-icon" aria-hidden="true"><Plus size={22} strokeWidth={1.8} /></span>
                    <span>More accelerators coming soon</span>
                  </div>
                )}
              </div>
            )}

            {showDev && (
              <section className="hub-dev-section" aria-label={DEV_CATEGORY}>
                <div className="hub-dev-head">
                  <h2>{DEV_CATEGORY}</h2>
                  <p>Private modules for local development.</p>
                </div>
                <div className="grid">
                  {developerModules.map((m) => (
                    <ModuleTile key={m.id} module={m} onOpen={openModule} />
                  ))}
                </div>
              </section>
            )}
          </section>
        </main>
      </div>
    </div>
  );
}
