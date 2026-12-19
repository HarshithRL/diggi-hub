import { useEffect, useReducer, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useLocation } from "react-router-dom";
import { Maximize2, Minimize2, Minus, Plus, Sparkles, X } from "lucide-react";
import ChatComposer from "./ChatComposer.jsx";
import ChatThread from "./ChatThread.jsx";
import { loadConversation, streamAssistant } from "./chatApi.js";
import { buildPlan, pickScenario, runMockStream } from "./chatModel.js";
import { chatReducer, initialChat } from "./chatReducer.js";
import { pageFor, useAladdinV2Assistant } from "./pageContext.jsx";
import "./chat.css";

// Remembers the panel mode and width for this browser.
const STORAGE_KEY = "etex.aladdin-v2.assistant.v1";
// The server stores the conversation; this tab only remembers which one is open.
const CONVERSATION_KEY = "etex.aladdin-v2.assistant.conversation";
const MODES = ["closed", "open", "minimized"];
// Offline UI work: VITE_COST_ASSISTANT_MOCK=1 answers from the scripted scenarios, no network.
const MOCK = import.meta.env.VITE_COST_ASSISTANT_MOCK === "1";

const PLANT_LABEL = { delfzijl: "Delfzijl (NL)", kob: "KOB (BE)" };

function readUi() {
  try {
    const v = JSON.parse(window.localStorage.getItem(STORAGE_KEY) || "null");
    if (v && MODES.includes(v.mode)) return { mode: v.mode, wide: Boolean(v.wide) };
  } catch {
    // Storage can be blocked (private windows). The panel still works without it.
  }
  return { mode: "closed", wide: false };
}

function writeUi(ui) {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(ui));
  } catch {
    // Ignore: the mode simply resets on the next visit.
  }
}

function readConversationId() {
  try {
    return window.sessionStorage.getItem(CONVERSATION_KEY);
  } catch {
    return null;
  }
}

function writeConversationId(id) {
  try {
    if (id) window.sessionStorage.setItem(CONVERSATION_KEY, id);
    else window.sessionStorage.removeItem(CONVERSATION_KEY);
  } catch {
    // Ignore: the conversation is still on the server, this tab just won't reopen it.
  }
}

function ChatDockView() {
  const location = useLocation();
  const assistant = useAladdinV2Assistant();
  const [ui, setUi] = useState(readUi);
  const [chat, dispatch] = useReducer(chatReducer, initialChat);
  const [unread, setUnread] = useState(0);
  const cancels = useRef(new Map());
  const seq = useRef(0);
  const modeRef = useRef(ui.mode);
  const chatRef = useRef(chat);
  chatRef.current = chat;
  // Bumped by New chat, a send or a newer load, so a slow load can't overwrite what came after it.
  const loadSeq = useRef(0);

  const hideDock =
    location.pathname === "/aladdin-v2/assistant" ||
    location.pathname.startsWith("/aladdin-v2/assistant/") ||
    location.pathname === "/aladdin-v2/projects" ||
    location.pathname.startsWith("/aladdin-v2/projects/");

  useEffect(() => {
    modeRef.current = ui.mode;
    writeUi(ui);
    if (ui.mode === "open") setUnread(0);
  }, [ui]);

  // Esc folds the open panel into the slim bar.
  useEffect(() => {
    if (ui.mode !== "open" || hideDock) return undefined;
    function onKey(e) {
      if (e.key === "Escape") setUi((u) => ({ ...u, mode: "minimized" }));
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [ui.mode, hideDock]);

  // Reopen this tab's conversation after a reload.
  useEffect(() => {
    if (MOCK) return;
    const id = readConversationId();
    if (id) openConversation(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Pages open the dock or ask it a question through the cost assistant context.
  const handlers = useRef(null);
  handlers.current = { handle };
  useEffect(() => assistant.bindDock(() => handlers.current), [assistant]);

  // Stop any reply still running when the module unmounts (leaving /aladdin-v2).
  useEffect(() => {
    const live = cancels.current;
    return () => {
      live.forEach((cancel) => cancel());
      live.clear();
    };
  }, []);

  const streaming = Boolean(chat.streamingId);
  const page = pageFor(location.pathname);
  const plant = new URLSearchParams(location.search).get("plant");
  const scope = [page.label, PLANT_LABEL[plant]].filter(Boolean).join(" · ");

  function run(id, prompt, mentions = []) {
    cancels.current.get(id)?.();
    function emit(event) {
      if (event.type === "start") {
        if (event.conversation_id) writeConversationId(event.conversation_id);
        dispatch({ type: "started", id, conversationId: event.conversation_id });
        return;
      }
      dispatch({ type: "event", id, event });
      if (event.type === "done" || event.type === "error") cancels.current.delete(id);
      if (event.type === "done" && modeRef.current !== "open") setUnread((n) => n + 1);
    }
    const base = assistant.getSnapshot();
    const page =
      mentions?.length > 0
        ? { ...base, ui: { ...(base.ui || {}), mentions } }
        : base;
    const cancel = MOCK
      ? runMockStream(buildPlan(pickScenario(prompt)), emit)
      : streamAssistant(
          { message: prompt, conversationId: chatRef.current.conversationId, page },
          emit,
        );
    cancels.current.set(id, cancel);
  }

  function send(text, meta = {}) {
    const t = String(text || "").trim();
    if (!t || chatRef.current.streamingId) return;
    loadSeq.current += 1; // a question asked now wins over a conversation still loading
    seq.current += 1;
    // Local ids only; the time prefix keeps them apart from ids in a loaded conversation.
    const tag = `${Date.now().toString(36)}-${seq.current}`;
    const assistantId = `a-${tag}`;
    dispatch({ type: "send", userId: `u-${tag}`, assistantId, text: t, now: Date.now() });
    run(assistantId, t, meta.mentions || []);
  }

  function localNote(text) {
    seq.current += 1;
    dispatch({
      type: "local-note",
      id: `note-${Date.now().toString(36)}-${seq.current}`,
      text: String(text || "").trim(),
      now: Date.now(),
    });
  }

  function openConversation(id) {
    const mine = ++loadSeq.current;
    loadConversation(id)
      .then((conv) => {
        if (mine !== loadSeq.current) return;
        dispatch({ type: "load", messages: conv.messages, conversationId: conv.id || id });
        writeConversationId(conv.id || id);
      })
      .catch((err) => {
        // A conversation that is gone (or not this user's) is simply forgotten.
        if (mine === loadSeq.current && (err.status === 404 || err.status === 403)) writeConversationId(null);
      });
  }

  // A request from a page: open the dock, then send the draft or load a stored conversation.
  function handle({ draft, conversationId }) {
    setUi((u) => ({ ...u, mode: "open" }));
    if (draft) send(draft);
    else if (conversationId && !MOCK && conversationId !== chatRef.current.conversationId) {
      cancelAll();
      openConversation(conversationId);
    }
  }

  function cancelAll() {
    cancels.current.forEach((cancel) => cancel());
    cancels.current.clear();
  }

  function stop() {
    const id = chat.streamingId;
    if (!id) return;
    cancels.current.get(id)?.();
    cancels.current.delete(id);
    dispatch({ type: "stop", id });
  }

  function retry(id) {
    const msg = chat.messages.find((m) => m.id === id);
    if (!msg || !msg.prompt || streaming) return;
    dispatch({ type: "restart", id });
    run(id, msg.prompt);
  }

  function newChat() {
    loadSeq.current += 1;
    cancelAll();
    writeConversationId(null);
    dispatch({ type: "clear" });
    setUnread(0);
  }

  function setMode(mode) {
    setUi((u) => ({ ...u, mode }));
  }

  if (hideDock) return null;

  if (ui.mode === "closed") {
    return (
      <div className="ca-root">
        <button type="button" className="ca-launch" onClick={() => setMode("open")}>
          <span className="ca-avatar is-brand" aria-hidden="true">
            <Sparkles size={15} strokeWidth={2} />
          </span>
          <span>Ask the assistant</span>
          {streaming ? <span className="ca-live-dot" aria-hidden="true" /> : null}
          {unread > 0 ? (
            <span className="ca-badge" aria-label={`${unread} new ${unread === 1 ? "reply" : "replies"}`}>
              {unread}
            </span>
          ) : null}
        </button>
      </div>
    );
  }

  if (ui.mode === "minimized") {
    const status = streaming ? "Replying" : unread > 0 ? `${unread} new` : "Ready";
    return (
      <div className="ca-root">
        <div className="ca-bar" role="region" aria-label="Diggibyte Assistant, minimized">
          <span className="ca-avatar" aria-hidden="true">
            <Sparkles size={13} strokeWidth={2} />
          </span>
          <button type="button" className="ca-bar-title" onClick={() => setMode("open")}>
            <strong>Diggibyte Assistant</strong>
            <span className="ca-faint">{status}</span>
          </button>
          {streaming ? <span className="ca-live-dot" aria-hidden="true" /> : null}
          <button type="button" className="ca-icon-btn" onClick={() => setMode("open")} aria-label="Expand">
            <Maximize2 size={14} strokeWidth={1.8} />
          </button>
          <button type="button" className="ca-icon-btn" onClick={() => setMode("closed")} aria-label="Close">
            <X size={15} strokeWidth={1.8} />
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="ca-root">
      <section className={"ca-panel" + (ui.wide ? " is-wide" : "")} aria-label="Diggibyte Assistant">
        <header className="ca-head">
          <span className="ca-avatar is-lg" aria-hidden="true">
            <Sparkles size={18} strokeWidth={1.9} />
          </span>
          <div className="ca-title">
            <strong>Diggibyte Assistant</strong>
            <small>
              <span className="ca-live-dot" aria-hidden="true" />
              {streaming ? "Replying" : MOCK ? "Demo data" : "Live data"}
            </small>
          </div>
          <div className="ca-head-actions">
            <button
              type="button"
              className="ca-icon-btn"
              onClick={newChat}
              disabled={chat.messages.length === 0}
              aria-label="New chat"
              title="New chat"
            >
              <Plus size={16} strokeWidth={1.8} />
            </button>
            <button
              type="button"
              className={"ca-icon-btn" + (ui.wide ? " is-on" : "")}
              onClick={() => setUi((u) => ({ ...u, wide: !u.wide }))}
              aria-pressed={ui.wide}
              aria-label={ui.wide ? "Narrow panel" : "Widen panel"}
              title={ui.wide ? "Narrow panel" : "Widen panel"}
            >
              {ui.wide ? <Minimize2 size={14} strokeWidth={1.8} /> : <Maximize2 size={14} strokeWidth={1.8} />}
            </button>
            <button
              type="button"
              className="ca-icon-btn"
              onClick={() => setMode("minimized")}
              aria-label="Minimize"
              title="Minimize (Esc)"
            >
              <Minus size={16} strokeWidth={1.8} />
            </button>
            <button type="button" className="ca-icon-btn" onClick={() => setMode("closed")} aria-label="Close" title="Close">
              <X size={16} strokeWidth={1.8} />
            </button>
          </div>
        </header>

        <ChatThread messages={chat.messages} starters={page.starters} onAsk={send} onRetry={retry} />
        <ChatComposer
          streaming={streaming}
          scope={scope}
          mentionContext={{
            pageId: page.id,
            pageLabel: page.label,
            plant,
            scope,
          }}
          onSend={send}
          onStop={stop}
          onNewChat={newChat}
          onLocalNote={localNote}
          onModel={() =>
            localNote("Open the full Assistant page to pick a model (/model).")
          }
        />
      </section>
    </div>
  );
}

// Rendered into <body> so no page stacking context (sticky headers, the rail, module grids)
// can draw over the panel. Theme variables still apply because data-theme sits on <html>.
export default function ChatDock() {
  return createPortal(<ChatDockView />, document.body);
}
