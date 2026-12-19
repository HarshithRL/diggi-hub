import { useEffect, useRef } from "react";
import { Icon } from "./icons.jsx";

/**
 * Model & alias selector rendered inside `.ax-composer` -> `.ax-composer-tools`.
 * Opens an upward menu anchored to the composer bar with all registry models and aliases.
 */
export default function ModelPicker({
  models = [],
  selectedModelId = "",
  selectedModelLabel = "",
  open = false,
  disabled = false,
  onToggle,
  onPick,
}) {
  const wrapRef = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => {
      if (e.key === "Escape") onToggle?.();
    };
    const onPointerDown = (e) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target)) onToggle?.();
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onPointerDown);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("mousedown", onPointerDown);
    };
  }, [open, onToggle]);

  if (!models.length && !selectedModelLabel) return null;

  const modelItems = models.filter((m) => m.kind !== "alias");
  const aliasItems = models.filter((m) => m.kind === "alias");

  const renderItem = (item) => {
    const active = item.id === selectedModelId;
    return (
      <button
        key={`${item.kind || "model"}:${item.id}`}
        type="button"
        role="option"
        aria-selected={active}
        className={"ax-model-option" + (active ? " is-active" : "")}
        onClick={() => onPick?.(item.id)}
      >
        <span className="ax-model-option-main">
          <span className="ax-model-option-title">
            <span className="ax-clip">{item.label}</span>
            {item.family && item.family !== "other" && (
              <span className="ax-model-badge">{item.family}</span>
            )}
            {item.isDefault && <span className="ax-model-badge is-default">Default</span>}
          </span>
          {item.description && <span className="ax-model-option-desc">{item.description}</span>}
        </span>
        <span className="ax-model-check" aria-hidden="true">
          {active ? <Icon name="check" size={14} /> : null}
        </span>
      </button>
    );
  };

  return (
    <div ref={wrapRef} className="ax-model-picker">
      <button
        type="button"
        className="ax-outline-btn ax-model-btn"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={`Model: ${selectedModelLabel || selectedModelId || "Default"}`}
        disabled={disabled || models.length === 0}
        onClick={onToggle}
      >
        <Icon name="sparkle" size={14} />
        <span className="ax-clip ax-model-btn-label">{selectedModelLabel || selectedModelId || "Default"}</span>
        <Icon name="chevronDown" size={14} />
      </button>

      {open && (
        <div role="listbox" aria-label="Choose a model" className="ax-model-menu ax-glass">
          <div className="ax-model-menu-head">Model</div>
          <div className="ax-model-menu-scroll">
            {modelItems.length > 0 && (
              <div className="ax-model-group">
                {aliasItems.length > 0 && <div className="ax-model-group-label">Models</div>}
                {modelItems.map(renderItem)}
              </div>
            )}
            {aliasItems.length > 0 && (
              <div className="ax-model-group">
                <div className="ax-model-group-label">Aliases</div>
                {aliasItems.map(renderItem)}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
