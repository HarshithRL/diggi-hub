import { useEffect, useReducer, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useLocation, useNavigate } from "react-router-dom";
import { Maximize2, Minus, Plus, Sparkles, X } from "lucide-react";
import ChatComposer from "../../aladdin-v2/assistant/ChatComposer.jsx";
import "../../aladdin-v2/assistant/chat.css";
import { BASE_PATH, PAGE_META, ROLES } from "../data.js";
import { RETAIL_ASSISTANT, retailChatPath } from "../assistant-page/RetailAssistantPage.jsx";
import { useRetailAssistantStore } from "../assistant-page/useRetailAssistantStore.jsx";
import { useRetailAI } from "../store.jsx";
import { SUGGESTIONS_BY_PAGE, pageIdFromPath } from "./assistantModel.js";
import { buildDemoReply, buildDemoResumePlan, buildDemoStreamPlan, runDemoStream } from "../demoAssistantEngine.js";
import { DEMO_FAST_MODE } from "../../../../api/retail-ai.js";
import InterruptCard from "../../../../components/assistant-chat/InterruptCard.jsx";
import { buildSnapshot, resumeAssistant, streamAssistant } from "./chatApi.js";
import { buildPageBrief } from "./pageBrief.js";
import RetailAssistantThread from "./RetailAssistantThread.jsx";

const STORAGE_KEY = "diggi.retail-ai.assistant.v1";
const MODES = ["closed", "open", "minimized"];
const USE_MOCK = DEMO_FAST_MODE || import.meta.env.VITE_RETAIL_ASSISTANT_MOCK === "1";

const EMPTY_ANSWER = {
  text: "",
  status: "thinking",
  steps: [],
  thoughtSeconds: null,
  sources: [],
  table: null,
  sql: null,
  draft: null,
  meta: null,
  followUps: [],
  artifacts: [],
};

function readUi() {
  try {
    const v = JSON.parse(window.localStorage.getItem(STORAGE_KEY) || "null");
    if (v && MODES.includes(v.mode)) return { mode: v.mode, wide: Boolean(v.wide) };
  } catch {
    // Ignore private-browsing storage errors.
  }
  return { mode: "closed", wide: false };
}

function writeUi(ui) {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(ui));
  } catch {
    // Ignore storage errors.
  }
}

function reducer(state, action) {
  const patch = (id, fn) => ({
    ...state,
    messages: state.messages.map((m) => (m.id === id && m.role === "assistant" ? { ...m, ...fn(m) } : m)),
  });

  switch (action.type) {
    case "send":
      return {
        ...state,
        messages: [
          ...state.messages,
          { id: action.userId, role: "user", text: action.text, createdAt: action.now },
          { id: action.assistantId, role: "assistant", prompt: action.text, createdAt: action.now, ...EMPTY_ANSWER },
        ],
        streamingId: action.assistantId,
      };
    case "event": {
      const target = state.messages.find((m) => m.id === action.id);
      if (!target || (target.status !== "thinking" && target.status !== "streaming")) return state;
      const e = action.event;
      switch (e.type) {
        case "step":
          return patch(action.id, (m) => ({ steps: [...m.steps, { id: e.id, label: e.label, done: false }] }));
        case "step-done":
          return patch(action.id, (m) => ({
            steps: m.steps.map((s) => (s.id === e.id ? { ...s, done: true } : s)),
          }));
        case "thought-done":
          return patch(action.id, () => ({ thoughtSeconds: e.seconds, status: "streaming" }));
        case "token":
          return patch(action.id, (m) => ({ text: m.text + e.text, status: "streaming" }));
        case "table":
          return patch(action.id, () => ({ table: e.table }));
        case "sql":
          return patch(action.id, () => ({ sql: e.sql }));
        case "draft":
          return patch(action.id, () => ({ draft: e.draft }));
        case "sources":
          return patch(action.id, () => ({ sources: e.items }));
        case "meta":
          return patch(action.id, () => ({ meta: e.meta }));
        case "followups":
          return patch(action.id, () => ({ followUps: e.items }));
        case "artifact": {
          const art = e.id
            ? {
                id: e.id,
                kind: e.kind || "dashboard",
                kindLabel: e.kindLabel || e.kind || "Dashboard",
                title: e.title || e.kind || "Artifact",
                data: e.data || {},
              }
            : null;
          if (!art) return state;
          return patch(action.id, (m) => {
            const prev = m.artifacts || [];
            if (prev.some((a) => a.id === art.id)) return {};
            return { artifacts: [...prev, art], status: "streaming" };
          });
        }
        case "done":
          return {
            ...patch(action.id, (m) => ({ status: "done", steps: m.steps.map((s) => ({ ...s, done: true })) })),
            streamingId: null,
          };
        case "error":
          return {
            ...patch(action.id, (m) => ({
              status: "error",
              text: m.text || e.message || "The assistant failed on this turn.",
              steps: m.steps.map((s) => ({ ...s, done: true })),
            })),
            streamingId: null,
          };
        default:
          return state;
      }
    }
    case "stop":
      return {
        ...patch(action.id, (m) => ({ status: "stopped", steps: m.steps.map((s) => ({ ...s, done: true })) })),
        streamingId: null,
      };
    case "restart":
      return { ...patch(action.id, () => ({ ...EMPTY_ANSWER })), streamingId: action.id };
    case "resume-stream":
      return {
        ...patch(action.id, (m) => ({
          status: m.text ? "streaming" : "thinking",
          error: null,
        })),
        streamingId: action.id,
      };
    case "clear":
      return { messages: [], streamingId: null };
    case "local-note":
      return {
        ...state,
        messages: [
          ...state.messages,
          {
            id: action.id,
            role: "assistant",
            text: action.text,
            createdAt: action.now,
            status: "done",
            steps: [],
            thoughtSeconds: null,
            sources: [],
            table: null,
            sql: null,
            draft: null,
            meta: null,
            followUps: [],
            local: true,
            artifacts: [],
          },
        ],
      };
    default:
      return state;
  }
}

function RetailAssistantDockView() {
  const location = useLocation();
  const navigate = useNavigate();
  const ctx = useRetailAI();
  const { bindDock, selectedId, role, roles, liveSnapshot, highlightEvidence } = ctx;
  const activeThr = liveSnapshot?.model_summary?.xgb_threshold ?? 0.24;
  const { importFromDock } = useRetailAssistantStore();

  const [ui, setUi] = useState(readUi);
  const [chat, dispatch] = useReducer(reducer, { messages: [], streamingId: null });
  const [interrupt, setInterrupt] = useState(null);
  const [resumeBusy, setResumeBusy] = useState(false);
  const [unread, setUnread] = useState(0);
  const cancels = useRef(new Map());
  const pendingMetaRef = useRef(null);
  const seq = useRef(0);
  const conversationIdRef = useRef(null);
  const modeRef = useRef(ui.mode);
  const chatRef = useRef(chat);
  chatRef.current = chat;
  const ctxRef = useRef(ctx);
  ctxRef.current = ctx;

  const hideDock =
    location.pathname === RETAIL_ASSISTANT || location.pathname.startsWith(`${RETAIL_ASSISTANT}/`);

  const pageId = pageIdFromPath(location.pathname);
  const pageLabel = PAGE_META[pageId]?.label || "Command center";
  const starters = SUGGESTIONS_BY_PAGE[pageId] || SUGGESTIONS_BY_PAGE.command;
  const scope = [
    pageLabel,
    pageId === "c360" && selectedId ? `Account ${selectedId}` : null,
    roles?.[role]?.short || ROLES[role]?.short,
    `thr ${Number(activeThr).toFixed(2)}`,
  ]
    .filter(Boolean)
    .join(" · ");

  useEffect(() => {
    modeRef.current = ui.mode;
    writeUi(ui);
    if (ui.mode === "open") setUnread(0);
  }, [ui]);

  useEffect(() => {
    if (ui.mode !== "open" || hideDock) return undefined;
    function onKey(e) {
      if (e.key === "Escape") setUi((u) => ({ ...u, mode: "minimized" }));
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [ui.mode, hideDock]);

  useEffect(() => {
    const live = cancels.current;
    return () => {
      live.forEach((cancel) => cancel());
      live.clear();
    };
  }, []);

  function run(id, prompt, mentions = []) {
    cancels.current.get(id)?.();

    function onEvent(event) {
      if (event.type === "start" && event.conversation_id) {
        conversationIdRef.current = event.conversation_id;
      }
      if (event.type === "interrupt") {
        setInterrupt(event);
        setResumeBusy(false);
        dispatch({ type: "event", id, event: { type: "thought-done", seconds: 0 } });
        dispatch({ type: "stop", id });
        cancels.current.delete(id);
        return;
      }
      dispatch({ type: "event", id, event });
      if (event.type === "done" || event.type === "error") {
        setInterrupt(null);
        setResumeBusy(false);
        cancels.current.delete(id);
        if (event.type === "done" && modeRef.current !== "open") setUnread((n) => n + 1);
      }
    }

    if (USE_MOCK) {
      const reply = buildDemoReply(prompt, {
        role: ctxRef.current?.role || "exec",
        selectedId: ctxRef.current?.selectedId || "",
        pageId,
      });
      const plan = buildDemoStreamPlan(reply);
      const cancel = runDemoStream(plan, (event) => {
        if (event.type === "interrupt") {
          pendingMetaRef.current = {
            pendingArtifact: event.pendingArtifact,
            resumeText: event.resumeText,
          };
          onEvent({ ...event, conversation_id: conversationIdRef.current || `dock_${id}` });
          return;
        }
        onEvent(event);
      });
      cancels.current.set(id, cancel);
      return;
    }

    const snap = ctxRef.current?.liveSnapshot || liveSnapshot || null;
    const brief = buildPageBrief({
      pageId,
      ctx: ctxRef.current,
      pageData: snap,
      filters: { thr: activeThr },
    });
    const page = buildSnapshot({
      path: location.pathname,
      title: pageLabel,
      fallbackId: pageId,
      page: {
        ...brief,
        ui: {
          ...(brief?.ui || {}),
          ...(mentions?.length ? { mentions } : {}),
        },
      },
    });
    const cancel = streamAssistant(
      {
        message: prompt,
        conversationId: conversationIdRef.current || undefined,
        page,
        trigger: "retail_page",
      },
      onEvent,
    );
    cancels.current.set(id, cancel);
  }

  function send(text, meta = {}) {
    const t = String(text || "").trim();
    if (!t || chatRef.current.streamingId) return;
    seq.current += 1;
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

  function stop() {
    const id = chat.streamingId;
    if (!id) return;
    cancels.current.get(id)?.();
    cancels.current.delete(id);
    dispatch({ type: "stop", id });
  }

  function retry(id) {
    const msg = chat.messages.find((m) => m.id === id);
    if (!msg?.prompt || chat.streamingId) return;
    dispatch({ type: "restart", id });
    run(id, msg.prompt);
  }

  function newChat() {
    cancels.current.forEach((cancel) => cancel());
    cancels.current.clear();
    conversationIdRef.current = null;
    setInterrupt(null);
    setResumeBusy(false);
    dispatch({ type: "clear" });
    setUnread(0);
  }

  function decideInterrupt(decisions) {
    if (!interrupt || resumeBusy) return;
    const conversationId = interrupt.conversation_id || conversationIdRef.current;
    const replyId = interrupt.id || chat.streamingId;
    if (!conversationId) return;
    setResumeBusy(true);
    const lastAssistant = [...chat.messages].reverse().find((m) => m.role === "assistant");
    const id = lastAssistant?.id || `a-resume-${Date.now().toString(36)}`;
    if (lastAssistant) dispatch({ type: "resume-stream", id });
    setInterrupt(null);
    if (USE_MOCK) {
      const meta = pendingMetaRef.current || {};
      pendingMetaRef.current = null;
      const plan = buildDemoResumePlan(decisions, meta.pendingArtifact, meta.resumeText);
      const cancel = runDemoStream(plan, (event) => {
        dispatch({ type: "event", id, event });
        if (event.type === "done" || event.type === "error") {
          setInterrupt(null);
          setResumeBusy(false);
          cancels.current.delete(id);
        }
      });
      cancels.current.set(id, cancel);
      return;
    }
    const cancel = resumeAssistant(
      { conversationId, decisions, replyId },
      (event) => {
        if (event.type === "start" && event.conversation_id) {
          conversationIdRef.current = event.conversation_id;
        }
        if (event.type === "interrupt") {
          setInterrupt(event);
          setResumeBusy(false);
          dispatch({ type: "stop", id });
          cancels.current.delete(id);
          return;
        }
        // Skip a second "start" wiping UI; continue tokens onto the same turn.
        if (event.type === "start") return;
        dispatch({ type: "event", id, event });
        if (event.type === "done" || event.type === "error") {
          setInterrupt(null);
          setResumeBusy(false);
          cancels.current.delete(id);
        }
      },
    );
    cancels.current.set(id, cancel);
  }

  function handleEvidenceClick(evId) {
    if (document.getElementById(`rt-ev-${evId}`)) {
      highlightEvidence(evId);
      return;
    }
    navigate(`${BASE_PATH}/c360/${selectedId || "1006376"}`);
    setTimeout(() => highlightEvidence(evId, false), 120);
  }

  useEffect(() => {
    return bindDock({
      open: (draft) => {
        setUi((u) => ({ ...u, mode: "open" }));
        if (draft) send(draft);
      },
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [bindDock]);

  function expandToAssistantPage() {
    cancels.current.forEach((cancel) => cancel());
    cancels.current.clear();
    const importedId = importFromDock(chatRef.current.messages);
    dispatch({ type: "clear" });
    setUnread(0);
    setUi((u) => ({ ...u, mode: "closed" }));
    navigate(importedId ? retailChatPath(importedId) : `${RETAIL_ASSISTANT}/new`);
  }

  const streaming = Boolean(chat.streamingId);
  const setMode = (mode) => setUi((u) => ({ ...u, mode }));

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
      <section className={`ca-panel ${ui.wide ? "is-wide" : ""}`} aria-label="Diggibyte Assistant">
        <header className="ca-head">
          <span className="ca-avatar is-lg" aria-hidden="true">
            <Sparkles size={18} strokeWidth={1.9} />
          </span>
          <div className="ca-title">
            <strong>Diggibyte Assistant</strong>
            <small>
              <span className="ca-live-dot" aria-hidden="true" />
              {streaming ? "Replying" : "Ready"}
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
              className="ca-icon-btn"
              onClick={expandToAssistantPage}
              aria-label="Expand to Assistant page"
              title="Open in full Assistant"
            >
              <Maximize2 size={14} strokeWidth={1.8} />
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

        <RetailAssistantThread
          messages={chat.messages}
          starters={starters}
          onAsk={send}
          onRetry={retry}
          onEvidenceClick={handleEvidenceClick}
        />
        {interrupt ? (
          <div style={{ padding: "0 16px 8px" }}>
            <InterruptCard interrupt={interrupt} onDecide={decideInterrupt} busy={resumeBusy} />
          </div>
        ) : null}
        <ChatComposer
          streaming={streaming || resumeBusy}
          scope={scope}
          mentionContext={{ pageId, pageLabel, scope }}
          onSend={send}
          onStop={stop}
          onNewChat={newChat}
          onLocalNote={localNote}
          onModel={() => localNote("Open the full Assistant page to pick a model (/model).")}
        />
      </section>
    </div>
  );
}

export default function RetailAssistantDock() {
  return createPortal(<RetailAssistantDockView />, document.body);
}
