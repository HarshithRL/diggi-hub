import { useId, useState } from "react";
import {
  ChevronDown,
  ChevronRight,
  Code,
  Database,
  Eye,
  Folder,
  Gauge,
  HardDrive,
  Layers,
  Table,
} from "lucide-react";
import DataFlowDiagram from "./DataFlowDiagram.jsx";

const ICONS = {
  volume: HardDrive,
  folder: Folder,
  database: Database,
  layer: Layers,
  table: Table,
  view: Eye,
  metric: Gauge,
  query: Code,
  group: Folder,
};

function countLeaves(node) {
  if (!node.children?.length) return node.kind === "note" ? 0 : 1;
  return node.children.reduce((sum, child) => sum + countLeaves(child), 0);
}

function TreeNode({ node, expanded, onToggle }) {
  if (node.kind === "note") {
    return <li className="dm-note">{node.label}</li>;
  }

  const Icon = ICONS[node.kind] || Table;
  const hasChildren = Boolean(node.children?.length);
  const isOpen = expanded.has(node.id);
  const count = hasChildren ? countLeaves(node) : null;

  const content = (
    <>
      <span className="dm-chevron" aria-hidden="true">
        {hasChildren ? (isOpen ? <ChevronDown size={14} /> : <ChevronRight size={14} />) : null}
      </span>
      <Icon size={14} className="dm-icon" aria-hidden="true" />
      <span className="dm-label">{node.label}</span>
      {node.detail ? <span className="dm-detail">{node.detail}</span> : null}
      {count !== null ? <span className="dm-count">{count}</span> : null}
    </>
  );

  return (
    <li className={hasChildren ? "dm-branch" : "dm-leaf"} data-kind={node.kind}>
      {hasChildren ? (
        <button
          type="button"
          className="dm-row"
          aria-expanded={isOpen}
          onClick={() => onToggle(node.id)}
        >
          {content}
        </button>
      ) : (
        <div className="dm-row">{content}</div>
      )}
      {hasChildren && isOpen ? (
        <ul className="dm-children">
          {node.children.map((child) => (
            <TreeNode key={child.id} node={child} expanded={expanded} onToggle={onToggle} />
          ))}
        </ul>
      ) : null}
    </li>
  );
}

/**
 * Collapsible tree of a data model. Panel starts closed. Top-level nodes open, the rest closed.
 * `tree` items: { id, label, kind, detail?, children? }. Kinds set the icon (see ICONS).
 */
export default function DataModelTree({ title, subtitle, tree, flow = null, footnote }) {
  const [panelOpen, setPanelOpen] = useState(false);
  const [expanded, setExpanded] = useState(() => new Set(tree.map((node) => node.id)));
  const [view, setView] = useState("tree");
  const bodyId = useId();
  const showingFlow = Boolean(flow) && view === "diagram";

  function toggle(id) {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  return (
    <section className="dm-panel" aria-label={title}>
      <button
        type="button"
        className="dm-head"
        aria-expanded={panelOpen}
        aria-controls={bodyId}
        onClick={() => setPanelOpen((v) => !v)}
      >
        <span className="dm-chevron" aria-hidden="true">
          {panelOpen ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
        </span>
        <Database size={16} className="dm-icon" aria-hidden="true" />
        <span className="dm-head-text">
          <strong>{title}</strong>
          {subtitle ? <small>{subtitle}</small> : null}
        </span>
      </button>

      {panelOpen ? (
        <div id={bodyId} className="dm-body">
          {flow ? (
            <div className="dm-tabs" role="tablist" aria-label="View">
              {[
                ["tree", "Tree"],
                ["diagram", "Diagram"],
              ].map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  role="tab"
                  aria-selected={view === key}
                  className={"dm-tab" + (view === key ? " is-active" : "")}
                  onClick={() => setView(key)}
                >
                  {label}
                </button>
              ))}
            </div>
          ) : null}

          {showingFlow ? (
            <DataFlowDiagram stages={flow} />
          ) : (
            <ul className="dm-tree" aria-label={title}>
              {tree.map((node) => (
                <TreeNode key={node.id} node={node} expanded={expanded} onToggle={toggle} />
              ))}
            </ul>
          )}
          {footnote ? <p className="dm-footnote">{footnote}</p> : null}
        </div>
      ) : null}
    </section>
  );
}
