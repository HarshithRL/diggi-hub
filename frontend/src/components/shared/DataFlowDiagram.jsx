import { Archive, Filter, FolderOpen, Gauge, Gem, Inbox, LayoutDashboard } from "lucide-react";

const ICONS = {
  files: FolderOpen,
  bronze: Inbox,
  silver: Filter,
  gold: Gem,
  semantic: Gauge,
  dashboards: LayoutDashboard,
};

/**
 * Flow diagram: source files down to dashboards, one card per stage.
 * `stages` items: { id, title, stat, description, items[], final? }.
 */
export default function DataFlowDiagram({ stages }) {
  return (
    <ol className="df-flow" aria-label="Data flow from source files to dashboards">
      {stages.map((stage) => {
        const Icon = ICONS[stage.id] || Archive;
        return (
          <li key={stage.id} className={"df-stage" + (stage.final ? " is-final" : "")}>
            <div className="df-badge" aria-hidden="true">
              <Icon size={18} />
            </div>
            <div className="df-card">
              <div className="df-title">{stage.title}</div>
              <div className="df-stat">{stage.stat}</div>
              <p className="df-desc">{stage.description}</p>
              <ul className="df-items">
                {stage.items.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
