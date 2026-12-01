import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { api } from "../../api/index.js";
import ModuleIcon from "../ModuleIcon.jsx";
import ErrorBoundary from "../ErrorBoundary.jsx";
import Header from "../layout/Header.jsx";
import Loading from "../shared/Loading.jsx";
import ErrorBanner from "../shared/Error.jsx";
import ChatInput from "./ChatInput.jsx";
import ChatMessage from "./ChatMessage.jsx";
import {
  appendComposerFiles,
  defaultFileAsk,
  revokeComposerFiles,
  streamChatTurn,
  useChatModels,
} from "../../lib/chatSession.js";
import { useUser } from "../../context/index.js";
import { seesHub } from "../../lib/access.js";

function timeAgo(iso) {
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  if (s < 86400) return `${Math.round(s / 3600)} h ago`;
  return `${Math.round(s / 86400)} d ago`;
}

const consumedHomeDrafts = new Set();

export default function Chat({
  moduleId: moduleIdProp,
  basePath,
  embedded = false,
  hideRail = false,
  hideWelcome = false,
  defaultShowContext = true,
  starters = null,
  onConversationsChange,
  topPanel = null,
} = {}) {
  const params = useParams();
  const location = useLocation();
  const moduleId = moduleIdProp || params.moduleId;
  const conversationId = params.conversationId;
  const navigate = useNavigate();
  const chatRoot = basePath || `/m/${moduleId}`;

  const { user } = useUser();
  const [module, setModule] = useState(null);
  const [convs, setConvs] = useState([]);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [attachments, setAttachments] = useState([]);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [showContext, setShowContext] = useState(defaultShowContext);
  const [showRail, setShowRail] = useState(false);
  const {
    modelAlias,
    selectedModelLabel,
    selectedModelTitle,
    modelMenuItems,
    selectModel,
  } = useChatModels();

  const scrollRef = useRef(null);
  const abortRef = useRef(null);
  const activeConv = useRef(conversationId || null);
  const justCreated = useRef(null);

  useEffect(() => {
    setModule(null);
    api.module(moduleId).then(setModule).catch((e) => setError(e.message));
    api.conversations(moduleId)
      .then((d) => {
        setConvs(d.conversations || []);
        onConversationsChange?.(d.conversations || []);
      })
      .catch(() => {});
  }, [moduleId, onConversationsChange]);

  useEffect(() => {
    if (conversationId && conversationId === justCreated.current) {
      justCreated.current = null;
      return;
    }
    abortRef.current?.abort();
    setBusy(false);
    setStatus("");
    setShowRail(false);
    setAttachments((prev) => {
      revokeComposerFiles(prev);
      return [];
    });
    activeConv.current = conversationId || null;
    if (!conversationId) {
      setMessages([]);
      return;
    }
    api.conversation(conversationId)
      .then((c) => setMessages(c.messages || []))
      .catch((e) => setError(e.message));
  }, [conversationId]);

  useEffect(() => {
    const el = scrollRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages, status]);

  function onFilePicked(event) {
    const picked = Array.from(event.target.files || []);
    event.target.value = "";
    if (!picked.length) return;
    setAttachments((prev) => {
      const { attachments: next, errors } = appendComposerFiles(prev, picked);
      setError(errors.join(" "));
      return next;
    });
  }

  function removeAttachment(index) {
    setAttachments((prev) => {
      const next = prev.filter((_, i) => i !== index);
      revokeComposerFiles(prev.filter((_, i) => i === index));
      return next;
    });
  }

  async function send(text) {
    const typed = (text ?? input).trim();
    const pending = text == null ? attachments : [];
    const files = pending.map((item) => item.file);
    if (busy || (!typed && !files.length)) return;
    const message = typed || defaultFileAsk(files);
    setInput("");
    setAttachments([]);
    setError("");
    setBusy(true);

    const userMsg = {
      id: "u" + Date.now(),
      role: "user",
      content: message,
      created_at: new Date().toISOString(),
      attachments: pending.length
        ? pending.map((item) => ({
            name: item.file.name,
            size_bytes: item.file.size,
            href: item.href,
          }))
        : undefined,
    };
    const draftId = "a" + Date.now();
    setMessages((m) => [...m, userMsg, { id: draftId, role: "assistant", content: "", streaming: true }]);

    const controller = new AbortController();
    abortRef.current = controller;
    const patch = (fn) => setMessages((m) => m.map((x) => (x.id === draftId ? fn(x) : x)));

    try {
      await streamChatTurn({
        moduleId,
        message,
        conversationId: activeConv.current,
        modelAlias,
        files,
        signal: controller.signal,
        onStart: ({ conversation_id }) => {
          if (!activeConv.current) {
            activeConv.current = conversation_id;
            justCreated.current = conversation_id;
            navigate(`${chatRoot}/c/${conversation_id}`, { replace: true });
            setConvs((cs) => {
              const next = [
                { id: conversation_id, title: message.slice(0, 40), updated_at: new Date().toISOString() },
                ...cs,
              ];
              onConversationsChange?.(next);
              return next;
            });
          }
        },
        onStatus: (t) => setStatus(t),
        onToken: (t) => {
          setStatus("");
          patch((x) => ({ ...x, content: x.content + t }));
        },
        onDone: (d) => patch((x) => ({ ...x, ...d, streaming: false })),
      });
    } catch (e) {
      if (e.name === "AbortError") {
        patch((x) => ({ ...x, streaming: false, stopped: true }));
      } else {
        setMessages((m) => m.filter((x) => x.id !== draftId && x.id !== userMsg.id));
        setError(e.message);
        setInput(typed);
        if (pending.length) setAttachments(pending);
      }
    } finally {
      setBusy(false);
      setStatus("");
      abortRef.current = null;
    }
  }

  function stop() {
    abortRef.current?.abort();
  }

  useEffect(() => {
    if (conversationId) return;
    const draft = typeof location.state?.draft === "string" ? location.state.draft.trim() : "";
    if (!draft) return;
    const key = location.state?.draftId != null ? String(location.state.draftId) : draft;
    if (consumedHomeDrafts.has(key)) return;
    let cancelled = false;
    const frame = requestAnimationFrame(() => {
      if (cancelled || consumedHomeDrafts.has(key)) return;
      consumedHomeDrafts.add(key);
      navigate(location.pathname, { replace: true, state: {} });
      send(draft);
    });
    return () => {
      cancelled = true;
      cancelAnimationFrame(frame);
    };
  }, [conversationId, location.pathname, location.state, navigate]);

  const empty = messages.length === 0;
  const loading = module === null && !error;
  const subtitle = module
    ? `${selectedModelTitle}, typically replies in ${((module.latency_ms ?? 0) / 1000).toFixed(1)} s`
    : " ";

  const shell = (
    <ErrorBoundary
      fallback={({ reset }) => (
        <div
          className="chat-shell no-rail no-context"
          style={{
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            minHeight: "40vh",
            gap: 10,
          }}
        >
          <p>Chat panel failed to load.</p>
          <button type="button" onClick={reset} className="btn-send">Try again</button>
        </div>
      )}
    >
      {loading ? (
        <Loading />
      ) : (
        <div
          className={
            "chat-shell" +
            (hideRail ? " no-rail" : "") +
            (showContext ? "" : " no-context") +
            (showRail ? " rail-open" : "")
          }
        >
          {hideRail ? null : (
            <aside className="rail" aria-label="Conversations">
              <button type="button" className="btn-new" onClick={() => navigate(chatRoot)}>
                <span aria-hidden="true">+</span> New conversation
              </button>
              <h2 className="rail-title">History</h2>
              {convs.length === 0 && (
                <p className="rail-empty">Your conversations with this module will appear here.</p>
              )}
              <ul>
                {convs.map((c) => (
                  <li key={c.id}>
                    <Link
                      to={`${chatRoot}/c/${c.id}`}
                      className={conversationId === c.id ? "is-active" : ""}
                      aria-current={conversationId === c.id ? "page" : undefined}
                    >
                      <strong>{c.title}</strong>
                      <small>{timeAgo(c.updated_at)}</small>
                    </Link>
                  </li>
                ))}
              </ul>
              {seesHub(user) ? <Link to="/" className="rail-back">Switch module</Link> : null}
            </aside>
          )}

          <section className={"thread" + (hideWelcome ? " is-power" : "")} aria-label="Chat">
            <Header
              module={module}
              subtitle={subtitle}
              hideRailToggle={hideRail}
              onToggleRail={() => setShowRail((v) => !v)}
              showContext={showContext}
              onToggleContext={() => setShowContext((v) => !v)}
            />

            {topPanel}

            <div className="messages" ref={scrollRef}>
              {empty && module && hideWelcome ? (
                <div className="welcome welcome-power">
                  <ModuleIcon moduleId={module.id} size={56} solid />
                </div>
              ) : null}
              {empty && module && !hideWelcome ? (
                <div className="welcome">
                  <ModuleIcon moduleId={module.id} size={72} solid />
                  <h2>
                    Ask {module.name} anything about{" "}
                    {module.category ? module.category.toLowerCase() : ""}.
                  </h2>
                  <p>
                    {module.tagline ? `${module.tagline} ` : ""}
                    It can see
                    {module.data_sources?.length
                      ? ` ${module.data_sources.join(" and ")}`
                      : " no data sources"}
                    .
                  </p>
                  <div className="starters">
                    {(starters || module.starters || []).map((s, index) => (
                      <button key={`${index}-${s}`} type="button" onClick={() => send(s)}>
                        {s}
                      </button>
                    ))}
                  </div>
                </div>
              ) : null}

              {messages.map((m, index) => (
                <ChatMessage
                  key={m.id}
                  message={m}
                  module={module}
                  status={status}
                  busy={busy}
                  isLast={index === messages.length - 1}
                  onSendFollowup={send}
                />
              ))}
            </div>

            {error ? (
              <ErrorBanner title="Message not sent." message={error} inline />
            ) : null}

            <ChatInput
              value={input}
              onChange={setInput}
              onSend={() => send()}
              onStop={stop}
              busy={busy}
              placeholder={module ? `Message ${module.name}` : "Message"}
              attachments={attachments}
              onRemoveAttachment={removeAttachment}
              onFilePicked={onFilePicked}
              modelAlias={modelAlias}
              selectedModelLabel={selectedModelLabel}
              modelMenuItems={modelMenuItems}
              onSelectModel={selectModel}
            />
          </section>

          {showContext ? (
            <aside className="context context-history" aria-label="Conversations">
              <div className="context-history-head">
                <Link to={chatRoot} className="btn-new">
                  <span aria-hidden="true">+</span> New conversation
                </Link>
                <h2 className="context-history-title">Conversations</h2>
              </div>
              {convs.length === 0 ? (
                <p className="context-history-empty">
                  Your conversations with this module will appear here.
                </p>
              ) : (
                <ul className="context-history-list">
                  {convs.map((c) => (
                    <li key={c.id}>
                      <Link
                        to={`${chatRoot}/c/${c.id}`}
                        className={conversationId === c.id ? "is-active" : ""}
                        aria-current={conversationId === c.id ? "page" : undefined}
                      >
                        <strong>{c.title}</strong>
                        <small>{timeAgo(c.updated_at)}</small>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </aside>
          ) : null}
        </div>
      )}
    </ErrorBoundary>
  );

  if (embedded) return shell;
  return <div className="page chat">{shell}</div>;
}
