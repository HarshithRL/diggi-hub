import { Icon } from "./icons.jsx";

// Collapsible step timeline. While a run plays, the last step pulses.
export default function ThoughtProcess({ turn, onToggle }) {
  return (
    <div className="ax-thought">
      <button type="button" className="ax-thought-toggle" aria-expanded={turn.thoughtOpen} onClick={onToggle}>
        <span className={"ax-chev" + (turn.thoughtOpen ? " is-open" : "")} aria-hidden="true">
          <Icon name="chevronRight" size={14} />
        </span>
        <span className="ax-strong">{turn.thoughtTitle}</span>
        <span className="ax-muted">{turn.thoughtMeta}</span>
      </button>
      {turn.thoughtOpen && (
        <ol className="ax-steps">
          {turn.steps.map((s, i) => (
            <li key={i} className="ax-step">
              <span className="ax-step-rail" aria-hidden="true">
                <span className={"ax-dot" + (s.live ? " is-live ax-pulse" : "")} />
                <span className="ax-dot-line" />
              </span>
              <span className="ax-step-text">
                <span className="ax-step-title">{s.title}</span>
                <span className="ax-step-detail">{s.detail}</span>
              </span>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
