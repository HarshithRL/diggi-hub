export default function SuggestionChips({ items, center = false, onPick }) {
  return (
    <div className={"ax-suggest" + (center ? " is-center" : "")}>
      {items.map((text) => (
        <button key={text} type="button" className="ax-suggest-chip" onClick={() => onPick(text)}>
          {text}
        </button>
      ))}
    </div>
  );
}
