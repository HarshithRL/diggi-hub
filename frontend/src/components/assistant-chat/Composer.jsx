import { useState } from "react";
import { Icon } from "./icons.jsx";
import IconButton from "./IconButton.jsx";
import ProjectPicker from "./ProjectPicker.jsx";
import SuggestionChips from "./SuggestionChips.jsx";

export default function Composer({ session, composer, handlers }) {
  const [draft, setDraft] = useState("");
  const canSend = draft.trim().length > 0;

  const send = () => {
    if (!canSend) return;
    handlers.onSend(draft.trim());
    setDraft("");
  };

  return (
    <div className="ax-composer-wrap">
      <div className="ax-composer">
        <textarea
          aria-label="Message the assistant"
          placeholder={composer.placeholder}
          rows={2}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              send();
            }
          }}
        />
        <div className="ax-composer-tools">
          <IconButton label="Attach a file" disabled className="ax-attach" title="Not in this mock">
            <Icon name="attach" />
          </IconButton>
          {session === "new" && (
            <ProjectPicker
              label={composer.projectLabel}
              open={composer.menuOpen}
              onToggle={handlers.onToggleProjectMenu}
            />
          )}
          <span className="ax-scope">{composer.scope}</span>
          <button
            type="button"
            className="ax-primary ax-send"
            aria-label="Send"
            title="Send"
            disabled={!canSend}
            onClick={send}
          >
            <Icon name="send" size={18} />
          </button>
        </div>
      </div>

      {session === "new" && composer.menuOpen && (
        <div role="group" aria-label="Choose a project" className="ax-project-choices">
          {composer.projectChoices.map((o) => (
            <button
              key={o.id ?? "none"}
              type="button"
              className="ax-pill"
              aria-pressed={String(o.on)}
              onClick={() => handlers.onPickProject(o.id)}
            >
              {o.label}
            </button>
          ))}
        </div>
      )}

      {composer.suggestions.length > 0 && (
        <SuggestionChips items={composer.suggestions} center={session === "new"} onPick={handlers.onSuggestion} />
      )}
      <div className="ax-disclaimer">{composer.disclaimer}</div>
    </div>
  );
}
