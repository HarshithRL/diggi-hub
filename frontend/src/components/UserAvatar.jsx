export default function UserAvatar({
  user,
  size = 40,
  className = "",
  editable = false,
  onPick,
  onClear,
  busy = false,
}) {
  const initials = user?.initials || "?";
  const src = user?.profileImageUrl || null;
  const classes = ["user-avatar", className, editable ? "is-editable" : "", busy ? "is-busy" : ""]
    .filter(Boolean)
    .join(" ");

  const body = src ? (
    <img src={src} alt="" className="user-avatar-img" />
  ) : (
    <span className="user-avatar-initials">{initials}</span>
  );

  if (!editable) {
    return (
      <span className={classes} style={{ width: size, height: size, fontSize: Math.max(11, Math.round(size * 0.32)) }} aria-hidden="true">
        {body}
      </span>
    );
  }

  return (
    <div className="user-avatar-edit">
      <label
        className={classes}
        style={{ width: size, height: size, fontSize: Math.max(11, Math.round(size * 0.32)) }}
        title="Upload profile photo"
      >
        {body}
        <span className="user-avatar-hint">Change</span>
        <input
          type="file"
          accept="image/jpeg,image/png,image/webp,image/gif"
          className="sr-only"
          disabled={busy}
          onChange={(e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            if (file && onPick) onPick(file);
          }}
        />
      </label>
      {src && onClear ? (
        <button
          type="button"
          className="user-avatar-clear"
          disabled={busy}
          onClick={onClear}
        >
          Remove photo
        </button>
      ) : null}
    </div>
  );
}
