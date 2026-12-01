import { Menu, PanelRight } from "lucide-react";
import ModuleIcon from "../ModuleIcon.jsx";

/** Thread header used inside the shared chat UI. */
export default function Header({
  module,
  subtitle,
  hideRailToggle = false,
  onToggleRail,
  showContext,
  onToggleContext,
}) {
  return (
    <header className="thread-head">
      {hideRailToggle ? null : (
        <button className="icon-btn only-mobile" onClick={onToggleRail} aria-label="Show history">
          <Menu size={18} strokeWidth={2} aria-hidden="true" />
        </button>
      )}
      {module ? <ModuleIcon moduleId={module.id} size={36} /> : null}
      <div className="thread-title">
        <h1>{module?.name ?? " "}</h1>
        <p>{subtitle || " "}</p>
      </div>
      <button
        className={"icon-btn" + (showContext ? " is-on" : "")}
        onClick={onToggleContext}
        aria-pressed={showContext}
        aria-label="Toggle conversation history"
        title="Conversation history"
      >
        <PanelRight size={18} strokeWidth={2} aria-hidden="true" />
      </button>
    </header>
  );
}
