export const DISLIKE_REASONS = ["Wrong figure", "Missing context", "Not what I asked", "Too long"];

// Shown after a dislike until a reason is picked.
export default function FeedbackReasons({ onPick }) {
  return (
    <div className="ax-reasons">
      <span className="ax-reasons-title">What was wrong with this answer?</span>
      {DISLIKE_REASONS.map((label) => (
        <button key={label} type="button" className="ax-pill" onClick={() => onPick(label)}>
          {label}
        </button>
      ))}
    </div>
  );
}
