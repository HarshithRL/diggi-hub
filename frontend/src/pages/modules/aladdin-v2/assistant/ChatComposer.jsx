import { useEffect, useRef, useState } from "react";
import { ArrowUp, Square } from "lucide-react";
import ComposerCommandMenu from "../../../../components/assistant-chat/ComposerCommandMenu.jsx";
import {
  activeCommandToken,
  applyCommandInsert,
  extractMentions,
  filterCommandItems,
  helpText,
  parseSlashCommand,
} from "../../../../components/assistant-chat/composerCommands.js";

const MAX_PX = 144;

/**
 * Dock composer shared by Aladdin + Retail.
 * `mentionContext`: { pageId, pageLabel, plant, scope, model }
 * `onSend(text, { mentions })`
 * `onNewChat`, `onStop`, `onModel` (optional), `onLocalNote(text)` for /help
 */
export default function ChatComposer({
  streaming,
  scope,
  mentionContext = {},
  onSend,
  onStop,
  onNewChat,
  onModel,
  onLocalNote,
}) {
  const [value, setValue] = useState("");
  const [menuIndex, setMenuIndex] = useState(0);
  const area = useRef(null);
  const composing = useRef(false);
  const canSend = value.trim().length > 0 && !streaming;

  const token = activeCommandToken(value, area.current?.selectionStart ?? value.length);
  const items = filterCommandItems(token, { ...mentionContext, scope: mentionContext.scope || scope });
  const menuOpen = Boolean(token && items.length);

  useEffect(() => {
    setMenuIndex(0);
  }, [token?.kind, token?.query, items.length]);

  function grow() {
    const el = area.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = Math.min(el.scrollHeight, MAX_PX) + "px";
  }

  function setDraft(next, caret) {
    setValue(next);
    requestAnimationFrame(() => {
      const el = area.current;
      if (!el) return;
      el.focus();
      if (typeof caret === "number") el.setSelectionRange(caret, caret);
      grow();
    });
  }

  function clearDraft() {
    setValue("");
    requestAnimationFrame(() => {
      if (area.current) area.current.style.height = "auto";
    });
  }

  function pickItem(item) {
    if (!token) return;
    if (token.kind === "slash") {
      // Replace the slash token with the full command, then run it on Enter / immediately for some.
      const insert = item.label;
      const { value: next, caret } = applyCommandInsert(value, token, insert);
      setDraft(next, caret);
      // Run slash commands immediately when picked from the menu.
      runSlash(item.id);
      return;
    }
    const insert = item.insert || item.label;
    const { value: next, caret } = applyCommandInsert(value, token, insert);
    setDraft(next, caret);
  }

  function runSlash(id) {
    if (id === "help") {
      clearDraft();
      onLocalNote?.(helpText());
      return true;
    }
    if (id === "clear" || id === "new") {
      clearDraft();
      onNewChat?.();
      return true;
    }
    if (id === "model") {
      clearDraft();
      onModel?.();
      return true;
    }
    if (id === "stop") {
      clearDraft();
      if (streaming) onStop?.();
      return true;
    }
    return false;
  }

  function submit() {
    if (!canSend) return;
    const raw = value.trim();
    const slash = parseSlashCommand(raw);
    if (slash) {
      runSlash(slash.id);
      return;
    }
    const { text, mentions } = extractMentions(raw);
    if (!text) return;
    onSend(text, { mentions });
    clearDraft();
  }

  function onKeyDown(e) {
    if (menuOpen) {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        setMenuIndex((i) => (i + 1) % items.length);
        return;
      }
      if (e.key === "ArrowUp") {
        e.preventDefault();
        setMenuIndex((i) => (i - 1 + items.length) % items.length);
        return;
      }
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        pickItem(items[menuIndex] || items[0]);
        return;
      }
      if (e.key === "Escape") {
        e.preventDefault();
        e.stopPropagation();
        // Close menu by appending a space so the token is no longer active.
        const pos = area.current?.selectionStart ?? value.length;
        setDraft(value.slice(0, pos) + " " + value.slice(pos), pos + 1);
        return;
      }
    }
    if (e.key === "Enter" && !e.shiftKey && !composing.current) {
      e.preventDefault();
      submit();
    }
  }

  return (
    <div className="ca-composer">
      <div className="ca-box ca-box-relative">
        {menuOpen ? (
          <ComposerCommandMenu
            className="ca-cmd-menu"
            items={items}
            activeIndex={menuIndex}
            onPick={pickItem}
          />
        ) : null}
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
        <span>Enter sends · / commands · @ context · Shift+Enter newline</span>
      </p>
    </div>
  );
}
