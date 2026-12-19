import { ArrowUpRight, Sparkles } from "lucide-react";

/**
 * Two calm modes:
 * - `layout="grid"`: balanced 2x2 prompt-starter cards for the empty new-chat hero.
 * - `layout="inline"`: sleek compact follow-up pills above the disclaimer in active chats.
 */
export default function SuggestionChips({ items, center = false, layout = "inline", onPick }) {
  if (!items || items.length === 0) return null;

  if (layout === "grid") {
    return (
      <div className="ax-starter-grid" role="group" aria-label="Suggested questions">
        {items.map((item) => {
          const text = typeof item === "string" ? item : item.text;
          const label = typeof item === "string" ? null : item.label;
          return (
            <button
              key={text}
              type="button"
              className="ax-starter-card"
              onClick={() => onPick?.(text)}
            >
              <span className="ax-starter-icon" aria-hidden="true">
                <Sparkles size={15} strokeWidth={1.7} />
              </span>
              <span className="ax-starter-body">
                {label ? <span className="ax-starter-label">{label}</span> : null}
                <span className="ax-starter-text">{text}</span>
              </span>
              <ArrowUpRight size={15} strokeWidth={1.7} className="ax-starter-arrow" aria-hidden="true" />
            </button>
          );
        })}
      </div>
    );
  }

  return (
    <div className={"ax-suggest" + (center ? " is-center" : "")}>
      {items.map((item) => {
        const text = typeof item === "string" ? item : item.text;
        return (
          <button key={text} type="button" className="ax-suggest-chip" onClick={() => onPick?.(text)}>
            {text}
          </button>
        );
      })}
    </div>
  );
}
