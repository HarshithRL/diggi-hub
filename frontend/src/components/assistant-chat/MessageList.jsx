import AssistantTurn from "./AssistantTurn.jsx";
import SuggestionChips from "./SuggestionChips.jsx";

export default function MessageList({ session, conversation, suggestions = [], handlers }) {
  const { turns, artifacts, subtitle, heroTitle } = conversation;
  return (
    <div className="ax-scroll" role="log" aria-live="polite">
      <div className={"ax-thread" + (session === "new" ? " is-new-hero" : "")}>
        {session === "new" && (
          <div className="ax-hero">
            <h2>{heroTitle || "What do you want to know about costs?"}</h2>
            {subtitle && <p>{subtitle}</p>}
            {suggestions.length > 0 && (
              <SuggestionChips
                items={suggestions}
                layout="grid"
                onPick={handlers.onSuggestion}
              />
            )}
          </div>
        )}
        {session !== "new" && turns.length === 0 && (
          <p className="ax-empty">No messages in this conversation yet.</p>
        )}
        {turns.map((turn) => (
          <AssistantTurn key={turn.id} turn={turn} artifacts={artifacts} handlers={handlers} />
        ))}
      </div>
    </div>
  );
}
