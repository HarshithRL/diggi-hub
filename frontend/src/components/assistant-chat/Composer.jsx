import { useEffect, useRef, useState } from "react";
import { Icon } from "./icons.jsx";
import IconButton from "./IconButton.jsx";
import ModelPicker from "./ModelPicker.jsx";
import ProjectPicker from "./ProjectPicker.jsx";
import SuggestionChips from "./SuggestionChips.jsx";
import ComposerCommandMenu from "./ComposerCommandMenu.jsx";
import {
  activeCommandToken,
  applyCommandInsert,
  extractMentions,
  filterCommandItems,
  helpText,
  parseSlashCommand,
} from "./composerCommands.js";

export default function Composer({ session, composer, handlers }) {
  const [draft, setDraft] = useState("");
  const [menuIndex, setMenuIndex] = useState(0);
  const area = useRef(null);
  const composing = useRef(false);
  const streaming = Boolean(composer.streaming);
  const canSend = !streaming && draft.trim().length > 0;

  const mentionContext = {
    pageId: composer.pageId,
    pageLabel: composer.pageLabel,
    plant: composer.plant,
    scope: composer.scope,
    model: composer.selectedModelLabel || composer.selectedModelId,
  };

  const token = activeCommandToken(draft, area.current?.selectionStart ?? draft.length);
  const items = filterCommandItems(token, mentionContext);
  const menuOpen = Boolean(token && items.length);

  useEffect(() => {
    setMenuIndex(0);
  }, [token?.kind, token?.query, items.length]);

  function setValue(next, caret) {
    setDraft(next);
    requestAnimationFrame(() => {
      const el = area.current;
      if (!el) return;
      el.focus();
      if (typeof caret === "number") el.setSelectionRange(caret, caret);
    });
  }

  function clearDraft() {
    setDraft("");
  }

  function runSlash(id) {
    if (id === "help") {
      clearDraft();
      handlers.onLocalNote?.(helpText());
      return true;
    }
    if (id === "clear" || id === "new") {
      clearDraft();
      handlers.onNewChat?.();
      return true;
    }
    if (id === "model") {
      clearDraft();
      if (!composer.modelMenuOpen) handlers.onToggleModelMenu?.();
      return true;
    }
    if (id === "stop") {
      clearDraft();
      if (streaming) handlers.onStop?.();
      return true;
    }
    return false;
  }

  function pickItem(item) {
    if (!token) return;
    if (token.kind === "slash") {
      runSlash(item.id);
      return;
    }
    const insert = item.insert || item.label;
    const { value: next, caret } = applyCommandInsert(draft, token, insert);
    setValue(next, caret);
  }

  const send = () => {
    if (!canSend) return;
    const raw = draft.trim();
    const slash = parseSlashCommand(raw);
    if (slash) {
      runSlash(slash.id);
      return;
    }
    const { text, mentions } = extractMentions(raw);
    if (!text) return;
    handlers.onSend(text, { mentions });
    clearDraft();
  };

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
        const pos = area.current?.selectionStart ?? draft.length;
        setValue(draft.slice(0, pos) + " " + draft.slice(pos), pos + 1);
        return;
      }
    }
    if (e.key === "Enter" && !e.shiftKey && !composing.current) {
      e.preventDefault();
      send();
    }
  }

  return (
    <div className="ax-composer-wrap">
      <div className="ax-composer ax-composer-relative">
        {menuOpen ? (
          <ComposerCommandMenu items={items} activeIndex={menuIndex} onPick={pickItem} />
        ) : null}
        <textarea
          ref={area}
          aria-label="Message the assistant"
          placeholder={composer.placeholder}
          rows={2}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={onKeyDown}
          onCompositionStart={() => (composing.current = true)}
          onCompositionEnd={() => (composing.current = false)}
        />
        <div className="ax-composer-tools">
          <IconButton label="Attach a file" disabled className="ax-attach" title="Not supported here">
            <Icon name="attach" />
          </IconButton>
          <ModelPicker
            models={composer.models}
            selectedModelId={composer.selectedModelId}
            selectedModelLabel={composer.selectedModelLabel}
            open={Boolean(composer.modelMenuOpen)}
            disabled={streaming}
            onToggle={handlers.onToggleModelMenu}
            onPick={handlers.onPickModel}
          />
          {session === "new" && composer.projectChoices?.length > 0 && (
            <ProjectPicker
              label={composer.projectLabel}
              open={composer.menuOpen}
              onToggle={handlers.onToggleProjectMenu}
            />
          )}
          <span className="ax-scope">{composer.scope}</span>
          {streaming && handlers.onStop ? (
            <button
              type="button"
              className="ax-outline-btn ax-stop"
              aria-label="Stop response"
              title="Stop response"
              onClick={handlers.onStop}
            >
              <Icon name="stop" size={16} />
            </button>
          ) : (
            <button
              type="button"
              className="ax-primary ax-send"
              aria-label="Send"
              title="Send"
              disabled={!canSend}
              onClick={send}
            >
              <Icon name="send" size={18} />
            </button>
          )}
        </div>
      </div>

      {session === "new" && composer.menuOpen && composer.projectChoices?.length > 0 && (
        <div role="group" aria-label="Choose a project" className="ax-project-choices">
          {composer.projectChoices.map((o) => (
            <button
              key={o.id ?? "none"}
              type="button"
              className="ax-pill"
              aria-pressed={String(o.on)}
              onClick={() => handlers.onPickProject(o.id)}
            >
              {o.label}
            </button>
          ))}
        </div>
      )}

      {session !== "new" && composer.suggestions.length > 0 && (
        <SuggestionChips items={composer.suggestions} layout="inline" onPick={handlers.onSuggestion} />
      )}
      <div className="ax-disclaimer">
        Enter sends · / commands · @ context · Shift+Enter newline
        {composer.disclaimer ? ` · ${composer.disclaimer}` : ""}
      </div>
    </div>
  );
}
