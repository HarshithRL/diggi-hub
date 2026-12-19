import { useEffect, useState } from "react";
import {
  Building2,
  ChevronDown,
  ChevronRight,
  Cloud,
  ExternalLink,
  Fingerprint,
  Layers,
  Link2,
  MoreHorizontal,
  ShieldCheck,
  UserCheck,
  Users,
} from "lucide-react";
import DatabricksAssetIcon from "../../assets/databricks/DatabricksAssetIcon.jsx";
import { databricksUrl } from "../../assets/databricks/index.js";
import AssetTable, { AssetIcon } from "./AssetTable.jsx";
import { getAssetNav, getCatalogs, getWorkspaceDetails } from "./api.js";

function AssetNavBranch({ item, activeAsset, onSelect, openGroups, onToggleGroup, depth = 0 }) {
  if (item.isGroup) {
    const isOpen = Boolean(openGroups[item.id]);
    return (
      <li className="dbx-nav-group">
        <button
          type="button"
          className="dbx-nav-group-btn"
          style={{ paddingLeft: `${12 + depth * 14}px` }}
          aria-expanded={isOpen}
          onClick={() => onToggleGroup(item.id)}
        >
          {isOpen ? (
            <ChevronDown size={14} className="dbx-nav-chevron" aria-hidden="true" />
          ) : (
            <ChevronRight size={14} className="dbx-nav-chevron" aria-hidden="true" />
          )}
          <span>{item.label}</span>
        </button>
        {isOpen ? (
          <ul className="dbx-nav-list">
            {item.children.map((child) => (
              <AssetNavBranch
                key={child.id}
                item={child}
                activeAsset={activeAsset}
                onSelect={onSelect}
                openGroups={openGroups}
                onToggleGroup={onToggleGroup}
                depth={depth + 1}
              />
            ))}
          </ul>
        ) : null}
      </li>
    );
  }

  const active = activeAsset === item.id;
  return (
    <li>
      <button
        type="button"
        className={"dbx-nav-item" + (active ? " is-active" : "")}
        style={{ paddingLeft: `${12 + depth * 14}px` }}
        onClick={() => onSelect(item.id)}
      >
        <AssetIcon name={item.icon} size={16} />
        <span>{item.label}</span>
      </button>
    </li>
  );
}

export default function DatabricksConnector({ user }) {
  const [activeAsset, setActiveAsset] = useState("catalog");
  const [workspace, setWorkspace] = useState(null);
  const [navItems, setNavItems] = useState([]);
  const [catalogs, setCatalogs] = useState([]);
  const [loadError, setLoadError] = useState("");
  const [openGroups, setOpenGroups] = useState({
    catalog: true,
    schemas: true,
    ai_stack: true,
    workforce: true,
  });

  useEffect(() => {
    let cancelled = false;
    Promise.all([getWorkspaceDetails(), getAssetNav(), getCatalogs()])
      .then(([ws, nav, cats]) => {
        if (cancelled) return;
        setWorkspace(ws);
        setNavItems(nav);
        setCatalogs(cats);
        setLoadError("");
        const firstLeaf = (items) => {
          for (const item of items || []) {
            if (item.isGroup) {
              const child = firstLeaf(item.children);
              if (child) return child;
            } else {
              return item.id;
            }
          }
          return null;
        };
        const leaf = firstLeaf(nav);
        if (leaf) setActiveAsset(leaf);
      })
      .catch((err) => {
        if (cancelled) return;
        setLoadError(err?.message || "Could not load Databricks connector.");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const signedInEmail = user?.email || workspace?.signedInUser || "—";
  const connected = workspace?.status === "ok";

  function toggleGroup(id) {
    setOpenGroups((prev) => ({ ...prev, [id]: !prev[id] }));
  }

  return (
    <div className="dbx-connector">
      <header className="dbx-header">
        <div className="dbx-header-id">
          <span className="dbx-brand-badge" aria-hidden="true">
            <img src={databricksUrl} width={32} height={32} alt="" draggable={false} />
          </span>
          <div>
            <div className="dbx-title-row">
              <h1>Databricks</h1>
              <span className="dbx-default-pill">Default</span>
            </div>
            <p>Manage your Databricks workspace and discover assets.</p>
          </div>
        </div>
        <div className="dbx-header-actions">
          <span className={"dbx-connected-badge" + (connected ? "" : " is-muted")}>
            <span className="dbx-connected-dot" aria-hidden="true" />
            {connected ? "Connected" : workspace?.status === "forbidden" ? "Forbidden" : "Unavailable"}
          </span>
          <button type="button" className="dbx-more-btn" aria-label="Databricks connector options">
            <MoreHorizontal size={18} aria-hidden="true" />
          </button>
        </div>
      </header>

      {loadError ? (
        <div className="dbx-demo-notice" role="alert">
          <span>{loadError}</span>
        </div>
      ) : null}

      <section className="profile-card dbx-workspace-card" aria-labelledby="dbx-workspace-title">
        <div className="dbx-section-head">
          <span className="dbx-section-icon" aria-hidden="true">
            <DatabricksAssetIcon name="brand" size={18} />
          </span>
          <div>
            <h2 id="dbx-workspace-title">Workspace Details</h2>
            <p className="dbx-section-sub">Information about your connected Databricks workspace.</p>
          </div>
        </div>

        <dl className="dbx-details-grid">
          <div className="dbx-detail-row">
            <dt>
              <Building2 size={14} aria-hidden="true" />
              Workspace Name
            </dt>
            <dd>{workspace?.name || "—"}</dd>
          </div>
          <div className="dbx-detail-row">
            <dt>
              <Cloud size={14} aria-hidden="true" />
              Cloud Provider
            </dt>
            <dd>{workspace?.cloudProvider || "—"}</dd>
          </div>
          <div className="dbx-detail-row">
            <dt>
              <Link2 size={14} aria-hidden="true" />
              Workspace URL
            </dt>
            <dd>
              {workspace?.url ? (
                <a
                  href={workspace.url}
                  target="_blank"
                  rel="noreferrer"
                  className="dbx-url-link"
                >
                  <span>{workspace.url}</span>
                  <ExternalLink size={13} aria-hidden="true" />
                </a>
              ) : (
                "—"
              )}
            </dd>
          </div>
          <div className="dbx-detail-row">
            <dt>
              <ShieldCheck size={14} aria-hidden="true" />
              Authentication
            </dt>
            <dd>{workspace?.authentication || "—"}</dd>
          </div>
          <div className="dbx-detail-row">
            <dt>
              <Fingerprint size={14} aria-hidden="true" />
              Workspace ID
            </dt>
            <dd className="dbx-mono">{workspace?.workspaceId || "—"}</dd>
          </div>
          <div className="dbx-detail-row">
            <dt>
              <UserCheck size={14} aria-hidden="true" />
              Signed-in User
            </dt>
            <dd>{signedInEmail}</dd>
          </div>
        </dl>
      </section>

      <section className="profile-card dbx-workspace-card" aria-labelledby="dbx-groups-title">
        <div className="dbx-section-head">
          <span className="dbx-section-icon" aria-hidden="true">
            <Users size={18} strokeWidth={1.8} />
          </span>
          <div>
            <h2 id="dbx-groups-title">Groups</h2>
            <p className="dbx-section-sub">Your group memberships</p>
          </div>
        </div>
        {(workspace?.groups || []).length > 0 ? (
          <ul className="dbx-group-list" aria-label="Group memberships">
            {(workspace.groups || []).map((group) => (
              <li key={group.id || group.name} className="dbx-group-chip" title={group.id}>
                {group.name}
              </li>
            ))}
          </ul>
        ) : (
          <p className="dbx-group-empty">No group memberships returned for this user.</p>
        )}
      </section>

      <section className="dbx-assets-section" aria-labelledby="dbx-assets-title">
        <div className="dbx-section-head">
          <span className="dbx-section-icon" aria-hidden="true">
            <Layers size={18} strokeWidth={1.8} />
          </span>
          <div>
            <h2 id="dbx-assets-title">Your Assets</h2>
            <p className="dbx-section-sub">Explore Catalog, AI Stack, and Workforce assets.</p>
          </div>
        </div>

        <div className="profile-card dbx-assets-shell">
          <aside className="dbx-asset-nav" aria-label="Databricks asset categories">
            <ul className="dbx-nav-list">
              {navItems.map((item) => (
                <AssetNavBranch
                  key={item.id}
                  item={item}
                  activeAsset={activeAsset}
                  onSelect={setActiveAsset}
                  openGroups={openGroups}
                  onToggleGroup={toggleGroup}
                />
              ))}
            </ul>
          </aside>

          <AssetTable categoryKey={activeAsset} catalogs={catalogs} />
        </div>
      </section>
    </div>
  );
}
