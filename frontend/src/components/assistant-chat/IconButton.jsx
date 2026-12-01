// A 44px square icon button. `pressed` makes it a toggle (aria-pressed).
export default function IconButton({ label, pressed, onClick, disabled = false, className = "", children }) {
  return (
    <button
      type="button"
      className={"ax-icon-btn " + className}
      aria-label={label}
      title={label}
      aria-pressed={pressed === undefined ? undefined : String(Boolean(pressed))}
      disabled={disabled}
      onClick={onClick}
    >
      {children}
    </button>
  );
}
