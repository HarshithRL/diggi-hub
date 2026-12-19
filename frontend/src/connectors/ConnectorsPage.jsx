import { useLocation, useParams } from "react-router-dom";
import { Network } from "lucide-react";
import TopBar from "../components/TopBar.jsx";
import { DatabricksIcon, MicrosoftIcon } from "../assets/connectors/index.js";
import { useUser } from "../context/index.js";
import { isAdmin, landingPath } from "../lib/access.js";
import ConnectorsSidebar from "./ConnectorsSidebar.jsx";
import { DatabricksConnector } from "./databricks/index.js";
import "./connectors.css";

function ExternalModelsIcon({ size = 28 }) {
  return <Network size={size} strokeWidth={1.8} aria-hidden="true" />;
}

export const CONNECTOR_LIST = [
  {
    id: "databricks",
    name: "Databricks",
    badge: "Default",
    description: "Workspace, data, compute and AI assets.",
    Icon: DatabricksIcon,
  },
  {
    id: "ms-office",
    name: "MS Office",
    description: "Outlook, SharePoint and Microsoft 365.",
    Icon: MicrosoftIcon,
  },
  {
    id: "external-models",
    name: "External Models",
    description: "External LLM providers and model endpoints.",
    Icon: ExternalModelsIcon,
  },
];

function ConnectorPlaceholder({ connector }) {
  const { Icon } = connector;
  return (
    <div className="dbx-connector">
      <header className="dbx-header">
        <div className="dbx-header-id">
          <span className="dbx-brand-badge" aria-hidden="true">
            <Icon size={28} />
          </span>
          <div>
            <div className="dbx-title-row">
              <h1>{connector.name}</h1>
            </div>
            <p>{connector.description}</p>
          </div>
        </div>
        <div className="dbx-header-actions">
          <span className="dbx-status-pill is-muted">
            <span className="dbx-status-dot" aria-hidden="true" />
            Mock Preview
          </span>
        </div>
      </header>

      <section className="profile-card dbx-placeholder-card">
        <h2>{connector.name} Configuration</h2>
        <p className="profile-note">
          This dedicated connector view is a UI placeholder. Select <strong>Databricks</strong> in the
          Connectors list to explore the full workspace details and asset explorer.
        </p>
      </section>
    </div>
  );
}

export default function ConnectorsPage() {
  const { connectorId } = useParams();
  const location = useLocation();
  const { user } = useUser();

  const homeTo = landingPath(user);
  const activeId = CONNECTOR_LIST.some((c) => c.id === connectorId) ? connectorId : "databricks";
  const activeConnector = CONNECTOR_LIST.find((c) => c.id === activeId) || CONNECTOR_LIST[0];
  const fromProfile = location.state?.from === "/profile";

  const crumbs = fromProfile
    ? [
        { label: "Diggi Hub", to: homeTo },
        { label: "Profile", to: "/profile" },
        { label: "Connectors", to: "/connectors/databricks" },
        { label: activeConnector.name },
      ]
    : [
        { label: "Diggi Hub", to: homeTo },
        { label: "Connectors", to: "/connectors/databricks" },
        { label: activeConnector.name },
      ];

  return (
    <div className="page hub connectors-page">
      <TopBar
        user={user}
        homeTo={homeTo}
        settingsTo={isAdmin(user) ? "/admin" : undefined}
        crumbs={crumbs}
      />

      <div className="connectors-shell">
        <ConnectorsSidebar connectors={CONNECTOR_LIST} activeId={activeId} />

        <main className="connectors-main">
          <div className="connectors-main-inner">
            {activeId === "databricks" ? (
              <DatabricksConnector user={user} />
            ) : (
              <ConnectorPlaceholder connector={activeConnector} />
            )}
          </div>
        </main>
      </div>
    </div>
  );
}
