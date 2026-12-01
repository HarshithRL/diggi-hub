import { useRef, useState } from "react";
import { ArrowUp, Square } from "lucide-react";

const MAX_PX = 144;

export default function ChatComposer({ streaming, scope, onSend, onStop }) {
  const [value, setValue] = useState("");
  const area = useRef(null);
  const composing = useRef(false);
  const canSend = value.trim().length > 0 && !streaming;

  function grow() {
    const el = area.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = Math.min(el.scrollHeight, MAX_PX) + "px";
  }

  function submit() {
    if (!canSend) return;
    onSend(value.trim());
    setValue("");
    requestAnimationFrame(() => {
      if (area.current) area.current.style.height = "auto";
    });
  }

  function onKeyDown(e) {
    // Enter sends; Shift+Enter adds a line. Ignore Enter while an IME is composing text.
    if (e.key === "Enter" && !e.shiftKey && !composing.current) {
      e.preventDefault();
      submit();
    }
  }

  return (
    <div className="ca-composer">
      <div className="ca-box">
        <textarea
          ref={area}
          rows={1}
          value={value}
          placeholder="Ask about this page or its numbers"
          aria-label="Message Diggibyte Assistant"
          onChange={(e) => {
            setValue(e.target.value);
            grow();
          }}
          onKeyDown={onKeyDown}
          onCompositionStart={() => (composing.current = true)}
          onCompositionEnd={() => (composing.current = false)}
        />
        <div className="ca-row">
          <span className="ca-scope" title="Questions are answered for this page">
            Scope: {scope}
          </span>
          {streaming ? (
            <button type="button" className="ca-send is-stop" onClick={onStop} aria-label="Stop replying" title="Stop">
              <Square size={12} strokeWidth={2.2} fill="currentColor" />
            </button>
          ) : (
            <button
              type="button"
              className="ca-send"
              onClick={submit}
              disabled={!canSend}
              aria-label="Send message"
              title="Send (Enter)"
            >
              <ArrowUp size={16} strokeWidth={2.2} />
            </button>
          )}
        </div>
      </div>
      <p className="ca-hint">
        <span>Enter sends · Shift+Enter for a new line · Esc minimizes</span>
      </p>
    </div>
  );
}
