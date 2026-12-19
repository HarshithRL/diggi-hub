/** Dropdown for `/` commands and `@` mentions. */
export default function ComposerCommandMenu({ items, activeIndex, onPick, className = "" }) {
  if (!items?.length) return null;
  return (
    <ul
      className={`ax-cmd-menu ${className}`.trim()}
      role="listbox"
      aria-label="Composer commands"
    >
      {items.map((item, i) => (
        <li key={item.id || item.label} role="option" aria-selected={i === activeIndex}>
          <button
            type="button"
            className={"ax-cmd-item" + (i === activeIndex ? " is-active" : "")}
            onMouseDown={(e) => {
              e.preventDefault();
              onPick(item);
            }}
          >
            <span className="ax-cmd-label">{item.label}</span>
            {item.description ? <span className="ax-cmd-desc">{item.description}</span> : null}
          </button>
        </li>
      ))}
    </ul>
  );
}
