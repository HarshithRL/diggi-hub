import { useEffect, useRef, useState } from "react";
import { Check, ChevronDown, Plus, X } from "lucide-react";
import {
  COMPOSER_PLUS_OPTIONS,
  FILE_ACCEPT,
  IMAGE_ACCEPT,
} from "../../lib/chatSession.js";

export default function ChatInput({
  value,
  onChange,
  onSend,
  onStop,
  busy,
  disabled,
  placeholder,
  ariaLabel = "Message",
  hint = "Enter to send, Shift + Enter for a new line",
  submitLabel = "Send",
  canSubmit,
  attachments,
  onRemoveAttachment,
  onFilePicked,
  disableProject = true,
  modelAlias,
  selectedModelLabel,
  modelMenuItems,
  onSelectModel,
}) {
  const [plusOpen, setPlusOpen] = useState(false);
  const [modelOpen, setModelOpen] = useState(false);
  const fileRef = useRef(null);
  const plusMenuRef = useRef(null);
  const modelMenuRef = useRef(null);
  const pending = attachments || [];
  const ready = canSubmit ?? Boolean((value || "").trim() || pending.length);

  useEffect(() => {
    if (!plusOpen && !modelOpen) return;
    function onPointerDown(event) {
      if (plusOpen && !plusMenuRef.current?.contains(event.target)) setPlusOpen(false);
      if (modelOpen && !modelMenuRef.current?.contains(event.target)) setModelOpen(false);
    }
    function onKeyDown(event) {
      if (event.key === "Escape") {
        setPlusOpen(false);
        setModelOpen(false);
      }
    }
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [plusOpen, modelOpen]);

  function openFilePicker(accept) {
    setPlusOpen(false);
    const inputEl = fileRef.current;
    if (!inputEl || busy) return;
    inputEl.accept = accept;
    inputEl.click();
  }

  function onKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      if (!busy && ready) onSend();
    }
  }

  return (
    <div className="chat-composer-wrap">
      <form
        className="composer"
        onSubmit={(event) => {
          event.preventDefault();
          if (!busy) onSend();
        }}
      >
        <input ref={fileRef} type="file" hidden multiple onChange={onFilePicked} />
        {pending.length ? (
          <div className="composer-artifact">
            {pending.map((item, index) => (
              <div key={item.href || item.file.name} className="artifact-tile">
                <div className="artifact-tile-main is-static">
                  <span className="artifact-tile-icon is-text" aria-hidden="true">📄</span>
                  <span className="artifact-tile-copy">
                    <span className="artifact-tile-name">{item.file.name}</span>
                    <span className="artifact-tile-type">Ready to send</span>
                  </span>
                </div>
                <button
                  type="button"
                  className="artifact-tile-download"
                  aria-label={`Remove ${item.file.name}`}
                  onClick={() => onRemoveAttachment?.(index)}
                >
                  <X size={16} strokeWidth={2} aria-hidden="true" />
                </button>
              </div>
            ))}
          </div>
        ) : null}
        <div className="composer-main">
          <div className="composer-plus" ref={plusMenuRef}>
            <button
              type="button"
              className={"btn-composer-plus" + (plusOpen ? " is-open" : "")}
              aria-label="Add attachment or context"
              aria-haspopup="menu"
              aria-expanded={plusOpen}
              onClick={() => {
                setModelOpen(false);
                setPlusOpen((open) => !open);
              }}
            >
              <Plus size={18} strokeWidth={2.25} aria-hidden="true" />
            </button>
            {plusOpen ? (
              <div className="composer-plus-menu" role="menu" aria-label="Composer actions">
                {COMPOSER_PLUS_OPTIONS.map((opt) => {
                  const Icon = opt.icon;
                  return (
                    <button
                      key={opt.id}
                      type="button"
                      role="menuitem"
                      className="composer-plus-item"
                      disabled={(opt.id === "project" && disableProject) || busy}
                      onClick={() => {
                        if (opt.id === "image") openFilePicker(IMAGE_ACCEPT);
                        else if (opt.id !== "project") openFilePicker(FILE_ACCEPT);
                      }}
                    >
                      <Icon size={16} aria-hidden="true" />
                      <span className="composer-plus-copy">
                        <span className="composer-plus-label">{opt.label}</span>
                        <span className="composer-plus-hint">{opt.hint}</span>
                      </span>
                    </button>
                  );
                })}
              </div>
            ) : null}
          </div>
          <textarea
            rows={1}
            value={value}
            onChange={(event) => onChange(event.target.value)}
            onKeyDown={onKeyDown}
            placeholder={placeholder}
            aria-label={ariaLabel}
            disabled={disabled}
          />
        </div>
        <div className="composer-row">
          <span className="hint">{hint}</span>
          <div className="composer-row-actions">
            <div className="composer-model" ref={modelMenuRef}>
              <button
                type="button"
                className={"btn-composer-model" + (modelOpen ? " is-open" : "")}
                aria-label="Select model"
                aria-haspopup="listbox"
                aria-expanded={modelOpen}
                disabled={busy}
                onClick={() => {
                  setPlusOpen(false);
                  setModelOpen((open) => !open);
                }}
              >
                <span>{selectedModelLabel}</span>
                <ChevronDown size={14} strokeWidth={2.25} aria-hidden="true" />
              </button>
              {modelOpen && modelMenuItems?.length ? (
                <div className="composer-model-menu" role="listbox" aria-label="Select model">
                  <div className="composer-model-title">Select model</div>
                  {modelMenuItems.map((item) => {
                    const active = item.id === modelAlias;
                    return (
                      <button
                        key={item.id}
                        type="button"
                        role="option"
                        aria-selected={active}
                        className={"composer-model-item" + (active ? " is-active" : "")}
                        onClick={() => {
                          onSelectModel(item.id);
                          setModelOpen(false);
                        }}
                      >
                        <span className="composer-model-copy">
                          <span className="composer-model-label">{item.label}</span>
                          {item.hint ? <span className="composer-model-hint">{item.hint}</span> : null}
                        </span>
                        {active ? (
                          <Check size={16} strokeWidth={2.25} className="composer-model-check" aria-hidden="true" />
                        ) : null}
                      </button>
                    );
                  })}
                </div>
              ) : null}
            </div>
            {busy ? (
              <button type="button" className="btn-send is-stop" onClick={onStop}>
                Stop
              </button>
            ) : (
              <button type="submit" className="btn-send" disabled={disabled || !ready}>
                {submitLabel}
              </button>
            )}
          </div>
        </div>
      </form>
    </div>
  );
}
