import { Icon } from "./icons.jsx";
import ThoughtProcess from "./ThoughtProcess.jsx";
import ArtifactChips from "./ArtifactChips.jsx";
import ResponseActions from "./ResponseActions.jsx";
import FeedbackReasons from "./FeedbackReasons.jsx";
import { renderRich } from "./richText.jsx";

export default function AssistantTurn({ turn, artifacts, handlers }) {
  const chips = turn.artifactIds.map((id) => artifacts.find((a) => a.id === id)).filter(Boolean);
  return (
    <div className="ax-turn">
      <div className="ax-user-bubble">{turn.ask}</div>
      <article className="ax-reply" aria-label="Assistant response">
        <div className="ax-reply-head">
          <span className="ax-avatar" aria-hidden="true">
            <Icon name="sparkle" size={15} />
          </span>
          Diggibyte Assistant
        </div>

        <ThoughtProcess turn={turn} onToggle={() => handlers.onToggleThought(turn.id)} />

        {!turn.running && (
          <div className="ax-reply-body">
            {turn.paragraphs.map((p, i) => (
              <p key={i}>{renderRich(p)}</p>
            ))}
            {chips.length > 0 && <ArtifactChips chips={chips} onSelect={handlers.onSelectArtifact} />}
            <ResponseActions turn={turn} handlers={handlers} />
            {turn.feedback === "down" && !turn.reason && (
              <FeedbackReasons onPick={(reason) => handlers.onReason(turn.id, reason)} />
            )}
          </div>
        )}
      </article>
    </div>
  );
}
