import AssistantTurn from "./AssistantTurn.jsx";

export default function MessageList({ session, conversation, handlers }) {
  const { turns, artifacts, subtitle } = conversation;
  return (
    <div className="ax-scroll" role="log" aria-live="polite">
      <div className="ax-thread">
        {session === "new" && (
          <div className="ax-hero">
            <h2>What do you want to know about costs?</h2>
            {subtitle && <p>{subtitle}</p>}
          </div>
        )}
        {session !== "new" && turns.length === 0 && (
          <p className="ax-empty">This sample design has no messages for this chat.</p>
        )}
        {turns.map((turn) => (
          <AssistantTurn key={turn.id} turn={turn} artifacts={artifacts} handlers={handlers} />
        ))}
      </div>
    </div>
  );
}
