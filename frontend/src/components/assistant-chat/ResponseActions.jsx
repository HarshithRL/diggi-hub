import { Icon } from "./icons.jsx";
import IconButton from "./IconButton.jsx";

export default function ResponseActions({ turn, handlers }) {
  const hasVersions = turn.version.total > 1;
  let status = "";
  if (turn.copied) status = "Copied";
  else if (turn.feedback === "up") status = "Marked as helpful";
  else if (turn.feedback === "down" && turn.reason) status = `Feedback noted: ${turn.reason}`;

  return (
    <div role="group" aria-label="Response actions" className="ax-actions">
      <IconButton label={turn.copied ? "Copied" : "Copy"} onClick={() => handlers.onCopyTurn(turn.id)}>
        <Icon name={turn.copied ? "check" : "copy"} />
      </IconButton>
      <IconButton label="Like" pressed={turn.feedback === "up"} onClick={() => handlers.onFeedback(turn.id, "up")}>
        <Icon name="like" />
      </IconButton>
      <IconButton
        label="Dislike"
        pressed={turn.feedback === "down"}
        onClick={() => handlers.onFeedback(turn.id, "down")}
      >
        <Icon name="dislike" />
      </IconButton>
      <IconButton label="Retry" onClick={() => handlers.onRetry(turn.id)}>
        <Icon name="retry" />
      </IconButton>
      {hasVersions && (
        <span className="ax-versions">
          <IconButton label="Previous version" onClick={() => handlers.onVersion(turn.id, -1)}>
            <Icon name="chevronLeft" size={14} />
          </IconButton>
          <span>{turn.version.current} / {turn.version.total}</span>
          <IconButton label="Next version" onClick={() => handlers.onVersion(turn.id, 1)}>
            <Icon name="chevronRight" size={14} />
          </IconButton>
        </span>
      )}
      <span role="status" className="ax-status">
        {status}
      </span>
    </div>
  );
}
