import { ChevronRight } from "lucide-react";
import { useLocation, useNavigate } from "react-router-dom";

export default function ConnectorsSidebar({ connectors, activeId }) {
  const navigate = useNavigate();
  const location = useLocation();

  return (
    <aside className="connectors-rail" aria-label="Connectors">
      <div className="connectors-rail-head">
        <h2>Connectors</h2>
      </div>

      <nav className="connectors-rail-list">
        {connectors.map((item) => {
          const { Icon } = item;
          const active = item.id === activeId;
          return (
            <button
              key={item.id}
              type="button"
              className={"connector-nav-card" + (active ? " is-active" : "")}
              onClick={() => navigate(`/connectors/${item.id}`, { state: location.state })}
              aria-current={active ? "page" : undefined}
            >
              <span className="connector-nav-icon" aria-hidden="true">
                <Icon size={22} />
              </span>
              <span className="connector-nav-copy">
                <span className="connector-nav-title">
                  <strong>{item.name}</strong>
                  {item.badge ? <span className="dbx-default-pill">{item.badge}</span> : null}
                </span>
                <small>{item.description}</small>
              </span>
              <ChevronRight size={16} className="connector-nav-arrow" aria-hidden="true" />
            </button>
          );
        })}
      </nav>
    </aside>
  );
}
