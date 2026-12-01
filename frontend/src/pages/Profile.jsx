import { useEffect, useMemo, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  BarChart3,
  CircleUser,
  Layers,
  Lock,
  MemoryStick,
  Plug,
  Settings2,
  ShieldCheck,
  Sparkles,
  X,
} from "lucide-react";
import { api } from "../api/index.js";
import TopBar from "../components/TopBar.jsx";
import ModuleIcon from "../components/ModuleIcon.jsx";
import UserAvatar from "../components/UserAvatar.jsx";
import ThemeToggle from "../components/theme/ThemeToggle.jsx";
import { writeStoredModelAlias } from "../lib/chatSession.js";
import { DatabricksIcon, MicrosoftIcon, OutlookIcon, SharePointIcon } from "../assets/connectors/index.js";
import {
  MS_CONNECTOR_IDS,
  MS_LOGIN_PATH,
  activateMsConnectors,
  connectorUsable,
  msBadgeText,
  msStatusText,
  readMsReturn,
  spBadgeText,
  spStatusText,
} from "../lib/msConnection.js";
import { useUser } from "../context/index.js";
import { log } from "../lib/log.js";
import { formatCount, formatPeriod, usageBars as toUsageBars } from "../lib/usage.js";
import { isAdmin, landingPath, seesHub } from "../lib/access.js";

const MODULE_HOME = {
  aladdin: "/aladdin",
  "aladdin-v2": "/aladdin-v2",
};

const NAV = [
  { id: "profile", label: "Profile", Icon: CircleUser },
  { id: "modules", label: "Modules", Icon: Layers },
  { id: "connectors", label: "Connectors", Icon: Plug },
  { id: "memory", label: "Memory", Icon: MemoryStick },
  { id: "usage", label: "Usage", Icon: BarChart3 },
  { id: "preferences", label: "Preferences", Icon: Settings2 },
  { id: "account", label: "Account", Icon: CircleUser },
];

const CONNECTORS = [
  {
    id: "databricks_lakehouse",
    name: "Databricks lakehouse",
    description: "Catalogs, tables, and SQL warehouses in your workspace.",
    Icon: DatabricksIcon,
  },
  {
    id: "outlook",
    name: "Outlook",
    description: "Mail and calendar context for the assistant when you allow it.",
    Icon: OutlookIcon,
  },
  {
    id: "sharepoint",
    name: "SharePoint",
    description: "Sites, libraries, and documents your team already uses.",
    Icon: SharePointIcon,
  },
];

function connectorStorageKey(email) {
  return `nexus.profile.connectors:${(email || "anon").toLowerCase()}`;
}

function loadConnectorSelection(email) {
  try {
    const raw = localStorage.getItem(connectorStorageKey(email));
    if (!raw) return { outlook: true };
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === "object" ? parsed : { outlook: true };
  } catch {
    return { outlook: true };
  }
}

function normalizeMemory(data) {
  if (!data || typeof data !== "object") return { enabled: false, items: [] };
  return {
    enabled: Boolean(data.enabled),
    items: Array.isArray(data.items) ? data.items : [],
  };
}

function label(value) {
  if (!value) return "—";
  return String(value).replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function Switch({ checked, onChange, label: ariaLabel, disabled = false }) {
  return (
    <button
      type="button"
      className={"profile-switch" + (checked ? " is-on" : "")}
      role="switch"
      aria-checked={checked}
      aria-label={ariaLabel}
      disabled={disabled}
      onClick={() => onChange(!checked)}
    >
      <span className="profile-switch-knob" />
    </button>
  );
}

// Demo-only sections stay on the page, shown locked: dimmed, not focusable or clickable.
function LockedTag({ children }) {
  return (
    <p className="profile-locked-tag">
      <Lock size={12} strokeWidth={2.2} aria-hidden="true" /> {children}
    </p>
  );
}

function Locked({ children, className = "" }) {
  // `inert` (string form for React 18) removes the subtree from focus, clicks and the a11y tree.
  return (
    <div className={"profile-locked-body" + (className ? ` ${className}` : "")} inert="" aria-disabled="true">
      {children}
    </div>
  );
}

function scrollToSection(id) {
  const el = document.getElementById(`profile-section-${id}`);
  if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
}

export default function Profile() {
  const { user, status, authError, updatePreferences, uploadProfileImage, removeProfileImage } = useUser();
  const location = useLocation();
  const navigate = useNavigate();
  const backTo = location.state?.from || landingPath(user);
  const modules = user?.modules || [];

  const [activeNav, setActiveNav] = useState("profile");
  const [connectors, setConnectors] = useState(() => loadConnectorSelection(user?.email));
  const [msStatus, setMsStatus] = useState({ state: "loading", account: null });
  const [spStatus, setSpStatus] = useState({ state: "loading", sites: [] });
  const [usage, setUsage] = useState({ state: "loading", data: null });
  const [msNotice, setMsNotice] = useState(null);
  const [msBusy, setMsBusy] = useState(false);
  const [memory, setMemory] = useState({ enabled: false, items: [] });
  const [models, setModels] = useState([]);
  const [defaultModel, setDefaultModel] = useState(user?.preferredModel || "haiku");
  const [prefBusy, setPrefBusy] = useState(false);
  const [avatarBusy, setAvatarBusy] = useState(false);
  const [avatarError, setAvatarError] = useState("");
  const [draftMemory, setDraftMemory] = useState("");
  const [addingMemory, setAddingMemory] = useState(false);

  useEffect(() => {
    setConnectors({
      ...loadConnectorSelection(user?.email),
      databricks_lakehouse: Boolean(user?.databricksConnector),
    });
  }, [user?.email, user?.databricksConnector]);

  useEffect(() => {
    if (!user?.email) return;
    try {
      localStorage.setItem(connectorStorageKey(user.email), JSON.stringify(connectors));
    } catch {
      /* ignore */
    }
  }, [connectors, user?.email]);

  useEffect(() => {
    if (!user?.email) return undefined;
    let cancelled = false;
    api.msStatus()
      .then((data) => { if (!cancelled) setMsStatus(data); })
      .catch((err) => {
        if (cancelled) return;
        log.warn("ms_status_failed", err, { op: "ms_status" });
        setMsStatus({ state: "error", account: null });
      });
    return () => { cancelled = true; };
  }, [user?.email]);

  useEffect(() => {
    if (!user?.email) return undefined;
    let cancelled = false;
    api.spStatus()
      .then((data) => { if (!cancelled) setSpStatus(data); })
      .catch((err) => {
        if (cancelled) return;
        log.warn("sp_status_failed", err, { op: "sp_status" });
        setSpStatus({ state: "error", sites: [] });
      });
    return () => { cancelled = true; };
  }, [user?.email]);

  useEffect(() => {
    if (!user?.email) return undefined;
    let cancelled = false;
    api.usage()
      .then((data) => { if (!cancelled) setUsage({ state: "ready", data }); })
      .catch((err) => {
        if (cancelled) return;
        log.warn("usage_failed", err, { op: "me_usage" });
        setUsage({ state: "error", data: null });
      });
    return () => { cancelled = true; };
  }, [user?.email]);

  useEffect(() => {
    if (!user?.email) return undefined;
    let cancelled = false;
    api.memory()
      .then((data) => {
        if (cancelled) return;
        setMemory(normalizeMemory(data));
      })
      .catch((err) => {
        if (cancelled) return;
        log.warn("memory_failed", err, { op: "me_memory" });
        setMemory({ enabled: false, items: [] });
      });
    return () => { cancelled = true; };
  }, [user?.email]);

  // Back from /api/connectors/microsoft/callback: show the outcome, switch the connectors on, clean the URL.
  useEffect(() => {
    if (!user?.email) return;
    const outcome = readMsReturn(location.search);
    if (!outcome) return;
    setMsNotice(outcome);
    if (outcome.ok) setConnectors((current) => activateMsConnectors(current));
    navigate(location.pathname, { replace: true, state: location.state });
  }, [user?.email, location.search]);

  useEffect(() => {
    if (user?.preferredModel) setDefaultModel(user.preferredModel);
  }, [user?.preferredModel]);

  useEffect(() => {
    api.models()
      .then((data) => {
        const list = data?.models || [];
        setModels(list);
        setDefaultModel((current) => current || user?.preferredModel || data?.default || list[0]?.id || "haiku");
      })
      .catch(() => {
        setModels([
          { id: "haiku", alias: "haiku", label: "Haiku" },
          { id: "claude-haiku-4-5", label: "Claude Haiku 4.5" },
          { id: "claude-sonnet-4-6", label: "Claude Sonnet 4.6" },
        ]);
        setDefaultModel((current) => current || user?.preferredModel || "haiku");
      });
  }, [user?.preferredModel]);

  async function savePreferredModel(next) {
    setDefaultModel(next);
    writeStoredModelAlias(next);
    setPrefBusy(true);
    try {
      await updatePreferences({ preferred_model: next });
    } catch (err) {
      log.error("preferences_save_failed", err, { op: "preferences" });
    } finally {
      setPrefBusy(false);
    }
  }

  async function onAvatarPick(file) {
    setAvatarBusy(true);
    setAvatarError("");
    try {
      await uploadProfileImage(file);
    } catch (err) {
      setAvatarError(err.message || "Could not upload photo.");
    } finally {
      setAvatarBusy(false);
    }
  }

  async function onAvatarClear() {
    setAvatarBusy(true);
    setAvatarError("");
    try {
      await removeProfileImage();
    } catch (err) {
      setAvatarError(err.message || "Could not remove photo.");
    } finally {
      setAvatarBusy(false);
    }
  }

  useEffect(() => {
    const ids = NAV.map((item) => item.id);
    const nodes = ids
      .map((id) => document.getElementById(`profile-section-${id}`))
      .filter(Boolean);
    if (!nodes.length) return undefined;

    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((entry) => entry.isIntersecting)
          .sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
        if (visible?.target?.id) {
          setActiveNav(visible.target.id.replace("profile-section-", ""));
        }
      },
      { rootMargin: "-20% 0px -55% 0px", threshold: [0.2, 0.5, 0.8] },
    );
    nodes.forEach((node) => observer.observe(node));
    return () => observer.disconnect();
  }, []);

  const usageBars = useMemo(() => toUsageBars(usage.data), [usage.data]);
  const usageStat = (key) => (usage.state === "ready" ? formatCount(usage.data?.[key]) : "—");
  const usageNote = {
    loading: "Loading this month's usage…",
    error: "Usage is unavailable right now. Try again later.",
    ready: `Your usage in ${formatPeriod(usage.data?.period)} (UTC), across all modules.`,
  }[usage.state];

  function toggleConnector(id) {
    setConnectors((current) => ({ ...current, [id]: !current[id] }));
  }

  const msSignedIn = connectorUsable("outlook", msStatus);
  const spConnector = CONNECTORS.find(({ id }) => id === "sharepoint");
  const spUsable = connectorUsable("sharepoint", msStatus, spStatus);
  const spOn = spUsable && Boolean(connectors.sharepoint);

  function signInMicrosoft() {
    setMsBusy(true);
    window.location.assign(MS_LOGIN_PATH);
  }

  function disconnectMicrosoft() {
    setMsBusy(true);
    api.msDisconnect()
      .then((data) => { setMsStatus(data); setMsNotice(null); })
      .catch((err) => setMsNotice({ ok: false, message: err.message }))
      .finally(() => setMsBusy(false));
  }

  function removeMemory(id) {
    setMemory((current) => ({
      ...current,
      items: current.items.filter((item) => item.id !== id),
    }));
  }

  function clearMemory() {
    setMemory((current) => ({ ...current, items: [] }));
  }

  function addMemory(e) {
    e.preventDefault();
    const text = draftMemory.trim();
    if (!text) return;
    setMemory((current) => ({
      ...current,
      items: [
        {
          id: `m-${Date.now()}`,
          text,
          source: "Added manually · just now",
        },
        ...current.items,
      ],
    }));
    setDraftMemory("");
    setAddingMemory(false);
  }

  return (
    <div className="page hub profile-page">
      <TopBar
        user={user}
        homeTo={backTo}
        profileTo={null}
        settingsTo={isAdmin(user) ? "/admin" : undefined}
        crumbs={[{ label: "Diggi Hub", to: backTo }, { label: "Profile" }]}
      />

      <div className="profile-shell">
        <aside className="profile-rail" aria-label="Profile sections">
          <p className="profile-rail-label">Settings</p>
          <nav className="profile-rail-nav">
            {NAV.map(({ id, label: navLabel, Icon }) => (
              <button
                key={id}
                type="button"
                className={"profile-rail-link" + (activeNav === id ? " is-active" : "")}
                onClick={() => {
                  setActiveNav(id);
                  scrollToSection(id);
                }}
              >
                <Icon size={16} strokeWidth={1.8} aria-hidden="true" />
                {navLabel}
              </button>
            ))}
          </nav>
        </aside>

        <main className="profile-main">
          {status === "error" && (
            <div className="banner-error" role="alert">
              <strong>Could not sign you in.</strong> {authError}
            </div>
          )}
          <section className="profile-hero-card" id="profile-section-profile" aria-labelledby="profile-title">
            <div className="profile-hero">
              <UserAvatar
                user={user}
                size={72}
                className="profile-avatar"
                editable
                busy={avatarBusy}
                onPick={onAvatarPick}
                onClear={onAvatarClear}
              />
              <div className="profile-hero-copy">
                <h1 id="profile-title">{user?.name}</h1>
                {user?.email ? <p className="profile-email">{user.email}</p> : null}
                <div className="profile-badges">
                  <span className="profile-badge">{label(user?.persona)}</span>
                  <span className={"profile-badge profile-badge--" + (user?.status || "active")}>
                    {label(user?.status)}
                  </span>
                  <span className="profile-badge">
                    {modules.length} module{modules.length === 1 ? "" : "s"}
                  </span>
                </div>
                {avatarError ? <p className="profile-avatar-error">{avatarError}</p> : null}
                <p className="profile-note profile-avatar-note">
                  Click the circle to upload a photo (JPEG, PNG, WebP, or GIF · max 2 MB). Initials show when no photo is set.
                </p>
              </div>
              <button
                type="button"
                className="btn-ghost profile-edit-btn"
                onClick={() => scrollToSection("account")}
              >
                Edit profile
              </button>
            </div>
          </section>

          <section className="profile-card" id="profile-section-modules" aria-labelledby="modules-title">
            <div className="profile-card-head">
              <div>
                <h2 id="modules-title">Modules</h2>
                <p className="profile-note">Apps you can open from the hub.</p>
              </div>
            </div>
            {modules.length === 0 ? (
              <p className="settings-empty">No modules assigned yet.</p>
            ) : (
              <ul className="profile-modules">
                {modules.map((module) => {
                  const home = MODULE_HOME[module.slug] || `/m/${module.slug}`;
                  const blurb = module.subsection || module.slug;
                  return (
                    <li key={module.slug || module.module_code} className="profile-module-row">
                      <ModuleIcon moduleId={module.slug} size={40} />
                      <span className="profile-module-copy">
                        <strong>{module.name}</strong>
                        <small>{blurb}</small>
                      </span>
                      <span className={"profile-module-status profile-module-status--" + (module.status || "active")}>
                        {label(module.status === "active" ? "Active" : module.status)}
                      </span>
                      <Link to={home} className="profile-module-open">Open</Link>
                    </li>
                  );
                })}
              </ul>
            )}
          </section>

          <section className="profile-card" id="profile-section-connectors" aria-labelledby="connectors-title">
            <div className="profile-card-head">
              <div>
                <h2 id="connectors-title">Connectors</h2>
                <p className="profile-note">
                  Choose which systems the assistant may use. Switches are stored on this device.
                </p>
              </div>
            </div>
            {msNotice ? (
              <p className={"profile-ms-notice" + (msNotice.ok ? "" : " is-error")} role="status">{msNotice.message}</p>
            ) : null}
            <ul className="profile-connectors">
              {CONNECTORS.filter(({ id }) => !MS_CONNECTOR_IDS.includes(id) && id !== "sharepoint").map(({ id, name, description, Icon }) => {
                const on = Boolean(connectors[id]);
                return (
                  <li key={id} className="profile-connector-row">
                    <span className="profile-connector-icon profile-connector-icon--brand" aria-hidden="true">
                      <Icon size={28} />
                    </span>
                    <span className="profile-connector-copy">
                      <strong>{name}</strong>
                      <small>{description}</small>
                    </span>
                    <Switch
                      checked={on}
                      onChange={() => toggleConnector(id)}
                      label={`Toggle ${name}`}
                    />
                  </li>
                );
              })}
              <li className="profile-ms-group is-locked">
                <LockedTag>URL to be registered in Azure AD</LockedTag>
                <Locked className="profile-ms-locked">
                <div className="profile-connector-row profile-ms-head">
                  <span className="profile-connector-icon profile-connector-icon--brand" aria-hidden="true">
                    <MicrosoftIcon size={28} />
                  </span>
                  <span className="profile-connector-copy">
                    <span className="profile-ms-title">
                      <strong>Microsoft 365</strong>
                      <span className={"profile-ms-badge" + (msSignedIn ? " is-on" : "")}>{msBadgeText(msStatus)}</span>
                    </span>
                    <small>{msStatusText(msStatus)}</small>
                  </span>
                  {msSignedIn ? (
                    <button type="button" className="profile-ms-button" disabled={msBusy} onClick={disconnectMicrosoft}>
                      Disconnect
                    </button>
                  ) : (
                    <button
                      type="button"
                      className="profile-ms-button is-primary"
                      disabled={msBusy || msStatus.state === "loading"}
                      onClick={signInMicrosoft}
                    >
                      Sign in with Microsoft <span aria-hidden="true">→</span>
                    </button>
                  )}
                </div>
                <ul className="profile-connectors profile-ms-children">
                  {CONNECTORS.filter(({ id }) => MS_CONNECTOR_IDS.includes(id)).map(({ id, name, description, Icon }) => {
                    const usable = connectorUsable(id, msStatus);
                    const on = usable && Boolean(connectors[id]);
                    return (
                      <li key={id} className="profile-connector-row">
                        <span className="profile-connector-icon profile-connector-icon--brand" aria-hidden="true">
                          <Icon size={28} />
                        </span>
                        <span className="profile-connector-copy">
                          <strong>{name}</strong>
                          <small>{description}</small>
                        </span>
                        {!usable ? <Lock size={14} className="profile-connector-lock" aria-hidden="true" /> : null}
                        <Switch
                          checked={on}
                          disabled={!usable}
                          onChange={() => toggleConnector(id)}
                          label={`Toggle ${name}`}
                        />
                      </li>
                    );
                  })}
                  <li className="profile-connector-row">
                    <span className="profile-connector-icon profile-connector-icon--brand" aria-hidden="true">
                      <SharePointIcon size={28} />
                    </span>
                    <span className="profile-connector-copy">
                      <span className="profile-ms-title">
                        <strong>{spConnector.name}</strong>
                        <span className={"profile-ms-badge" + (spUsable ? " is-on" : "")}>{spBadgeText(spStatus)}</span>
                      </span>
                      <small>{spStatusText(spStatus)}</small>
                    </span>
                    {!spUsable ? <Lock size={14} className="profile-connector-lock" aria-hidden="true" /> : null}
                    <Switch
                      checked={spOn}
                      disabled={!spUsable}
                      onChange={() => toggleConnector("sharepoint")}
                      label={`Toggle ${spConnector.name}`}
                    />
                  </li>
                </ul>
                <p className="profile-ms-footnote">
                  <ShieldCheck size={14} aria-hidden="true" /> Secure sign-in with your work account
                </p>
                </Locked>
              </li>
            </ul>
          </section>

          <section className="profile-card" id="profile-section-memory" aria-labelledby="memory-title">
            <div className="profile-card-head">
              <div>
                <h2 id="memory-title">
                  Memory <span className="profile-pill">Preview</span>
                </h2>
                <p className="profile-note">Things the assistant remembers about how you work.</p>
                <LockedTag>Not applicable</LockedTag>
              </div>
              <Locked>
                <label className="profile-inline-toggle">
                  <span>Use memory in chats</span>
                  <Switch
                    checked={memory.enabled}
                    onChange={(next) => setMemory((current) => ({ ...current, enabled: next }))}
                    label="Use memory in chats"
                  />
                </label>
              </Locked>
            </div>
            <Locked>
            {memory.items.length === 0 ? (
              <p className="settings-empty">No memories yet.</p>
            ) : (
              <ul className="profile-memory">
                {memory.items.map((item) => (
                  <li key={item.id}>
                    <div className="profile-memory-copy">
                      <span>{item.text}</span>
                      <small>{item.source}</small>
                    </div>
                    <button
                      type="button"
                      className="profile-icon-btn"
                      aria-label="Remove memory"
                      onClick={() => removeMemory(item.id)}
                    >
                      <X size={14} strokeWidth={2} />
                    </button>
                  </li>
                ))}
              </ul>
            )}
            <div className="profile-memory-actions">
              {addingMemory ? (
                <form className="profile-memory-form" onSubmit={addMemory}>
                  <input
                    value={draftMemory}
                    onChange={(e) => setDraftMemory(e.target.value)}
                    placeholder="What should the assistant remember?"
                    aria-label="New memory"
                    autoFocus
                  />
                  <button type="submit" className="btn-ghost">Save</button>
                  <button type="button" className="btn-ghost" onClick={() => { setAddingMemory(false); setDraftMemory(""); }}>
                    Cancel
                  </button>
                </form>
              ) : (
                <>
                  <button type="button" className="btn-ghost" onClick={() => setAddingMemory(true)}>
                    + Add a memory
                  </button>
                  {memory.items.length > 0 ? (
                    <button type="button" className="profile-link-btn" onClick={clearMemory}>
                      Clear all
                    </button>
                  ) : null}
                </>
              )}
            </div>
            </Locked>
          </section>

          <section className="profile-card" id="profile-section-usage" aria-labelledby="usage-title">
            <div className="profile-card-head">
              <div>
                <h2 id="usage-title">Usage</h2>
                <p className="profile-note">{usageNote}</p>
                <LockedTag>Not applicable</LockedTag>
              </div>
            </div>
            <Locked>
            <div className="profile-usage-stats">
              <div>
                <span className="profile-usage-label">Tokens used</span>
                <strong>{usageStat("tokens")}</strong>
              </div>
              <div>
                <span className="profile-usage-label">Tool calls</span>
                <strong>{usageStat("tool_calls")}</strong>
              </div>
              <div>
                <span className="profile-usage-label">PPT decks created</span>
                <strong>{usageStat("presentations")}</strong>
              </div>
            </div>
            {usage.state === "ready" ? (
            <div className="profile-usage-chart">
              <div className="profile-usage-chart-head">
                <span>Tokens by module</span>
                <Sparkles size={14} strokeWidth={1.8} aria-hidden="true" />
              </div>
              {usageBars.length === 0 ? <p className="profile-usage-empty">No usage yet this month.</p> : null}
              <div className="profile-usage-bar" role="img" aria-label="Token split by module" hidden={usageBars.length === 0}>
                {usageBars.map((row) => (
                  <span
                    key={row.id}
                    className={"profile-usage-seg profile-usage-seg--" + row.id}
                    style={{ width: `${row.pct}%` }}
                    title={`${row.name}: ${row.tokens}`}
                  />
                ))}
              </div>
              <ul className="profile-usage-legend">
                {usageBars.map((row) => (
                  <li key={row.id}>
                    <span className={"profile-usage-dot profile-usage-seg--" + row.id} />
                    {row.name} ({row.tokens})
                  </li>
                ))}
              </ul>
            </div>
            ) : null}
            </Locked>
          </section>

          <section className="profile-card" id="profile-section-preferences" aria-labelledby="preferences-title">
            <div className="profile-card-head">
              <div>
                <h2 id="preferences-title">Preferences</h2>
                <p className="profile-note">
                  New users default to Light. Theme updates the whole app (same control as the top bar and module rails).
                </p>
              </div>
            </div>
            <div className="profile-pref-rows">
              <div className="profile-pref-row">
                <div>
                  <strong>Theme</strong>
                  <small>Light, System, or Dark</small>
                </div>
                <ThemeToggle className="theme-toggle--profile" />
              </div>
              <div className="profile-pref-row">
                <div>
                  <strong>Default model</strong>
                  <small>Used when a chat does not pick another model</small>
                </div>
                <select
                  className="profile-select"
                  value={defaultModel}
                  disabled={prefBusy}
                  onChange={(e) => savePreferredModel(e.target.value)}
                  aria-label="Default model"
                >
                  {!models.some((model) => (model.alias || model.id) === "haiku") ? (
                    <option value="haiku">Haiku</option>
                  ) : null}
                  {models.map((model) => {
                    const value = model.alias || model.id || model.name;
                    const text = model.label || model.name || model.alias || model.id;
                    return (
                      <option key={value} value={value}>{text}</option>
                    );
                  })}
                </select>
              </div>
            </div>
          </section>

          <section className="profile-card" id="profile-section-account" aria-labelledby="account-title">
            <div className="profile-card-head">
              <div>
                <h2 id="account-title">Account</h2>
                <p className="profile-note">Managed by hub admins in Access Control. Read-only here.</p>
              </div>
            </div>
            <dl className="profile-dl">
              <div className="profile-row">
                <dt>Display name</dt>
                <dd>{user?.name || "—"}</dd>
              </div>
              <div className="profile-row">
                <dt>Email</dt>
                <dd>{user?.email || "—"}</dd>
              </div>
              <div className="profile-row">
                <dt>Persona</dt>
                <dd>{label(user?.persona)}</dd>
              </div>
              <div className="profile-row">
                <dt>Start page</dt>
                <dd>{user?.hub ? "Module hub" : "Module home"}</dd>
              </div>
              <div className="profile-row">
                <dt>Listed in hub</dt>
                <dd>{seesHub(user) ? "Yes" : "No"}</dd>
              </div>
            </dl>
            <div className="profile-account-foot">
              <button
                type="button"
                className="btn-ghost"
                onClick={() => {
                  window.alert("Sign-out is handled by your identity provider / Databricks session.");
                }}
              >
                Sign out
              </button>
            </div>
          </section>
        </main>
      </div>
    </div>
  );
}
