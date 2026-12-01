export default function ErrorBanner({ title = "Something went wrong.", message, onRetry, inline = false }) {
  if (!message && !onRetry) return null;
  return (
    <div className={"banner-error" + (inline ? " inline" : "")} role="alert">
      <strong>{title}</strong> {message}
      {onRetry ? (
        <button type="button" onClick={onRetry} className="btn-send" style={{ marginLeft: 12 }}>
          Try again
        </button>
      ) : null}
    </div>
  );
}
