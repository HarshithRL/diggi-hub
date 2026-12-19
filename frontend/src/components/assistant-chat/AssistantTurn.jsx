import { Icon } from "./icons.jsx";
import ThoughtProcess from "./ThoughtProcess.jsx";
import ArtifactChips from "./ArtifactChips.jsx";
import ResponseActions from "./ResponseActions.jsx";
import FeedbackReasons from "./FeedbackReasons.jsx";
import MarkdownBody from "./MarkdownBody.jsx";

export default function AssistantTurn({ turn, artifacts, handlers }) {
  const chips = turn.artifactIds.map((id) => artifacts.find((a) => a.id === id)).filter(Boolean);
  const bodyText = turn.text || (turn.paragraphs || []).join("\n\n");
  const showBody = !turn.running || Boolean(bodyText) || Boolean(turn.error);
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

        {(turn.steps.length > 0 || turn.running) && (
          <ThoughtProcess turn={turn} onToggle={() => handlers.onToggleThought(turn.id)} />
        )}

        {showBody && (
          <div className="ax-reply-body">
            {bodyText ? <MarkdownBody text={bodyText} streaming={Boolean(turn.running)} /> : null}
            {turn.error && <p className="ax-warn">{turn.error}</p>}
            {!turn.running && chips.length > 0 && (
              <ArtifactChips chips={chips} onSelect={handlers.onSelectArtifact} />
            )}
            {!turn.running && <ResponseActions turn={turn} handlers={handlers} />}
            {!turn.running && turn.feedback === "down" && !turn.reason && (
              <FeedbackReasons onPick={(reason) => handlers.onReason(turn.id, reason)} />
            )}
          </div>
        )}
      </article>
    </div>
  );
}
