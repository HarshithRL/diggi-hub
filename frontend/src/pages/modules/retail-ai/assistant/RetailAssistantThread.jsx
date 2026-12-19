import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowDown, ArrowUpRight, Check, ChevronDown, Copy, RotateCcw, Sparkles, ThumbsDown, ThumbsUp } from "lucide-react";
import { ArtifactBody } from "../../../../components/assistant-chat/artifactRenderers.jsx";
import MarkdownBody from "../../../../components/assistant-chat/MarkdownBody.jsx";
import "../../../../components/assistant-chat/assistant-chat.css";

const STICK_PX = 48;

function formatTime(ts) {
  if (!ts) return "";
  return new Date(ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function Rich({ text, streaming, onEvidenceClick }) {
  return (
    <MarkdownBody
      className="ca-rich"
      text={text}
      streaming={streaming}
      onEvidenceClick={onEvidenceClick}
    />
  );
}

function Thinking({ message }) {
  const finished = message.thoughtSeconds !== null;
  const [open, setOpen] = useState(true);

  useEffect(() => {
    if (finished) setOpen(false);
  }, [finished]);

  if (!message.steps.length) return null;
  const doneCount = message.steps.filter((s) => s.done).length;

  return (
    <div className={`ca-think ${finished ? "is-done" : ""}`}>
      <button type="button" className="ca-think-head" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        {finished ? (
          <span>Thought for {message.thoughtSeconds.toFixed(1)}s</span>
        ) : (
          <span className="ca-think-live">
            Thinking
            <span className="ca-dots" aria-hidden="true">
              <i />
              <i />
              <i />
            </span>
            <span className="ca-think-count">
              {doneCount} of {message.steps.length}
            </span>
          </span>
        )}
        <ChevronDown size={14} strokeWidth={1.8} className={open ? "is-open" : ""} aria-hidden="true" />
      </button>
      {open ? (
        <ol className="ca-steps">
          {message.steps.map((s) => (
            <li key={s.id} className={s.done ? "is-done" : "is-live"}>
              <span className="ca-step-mark" aria-hidden="true">
                {s.done ? <Check size={12} strokeWidth={2.4} /> : <span className="ca-spin" />}
              </span>
              {s.label}
            </li>
          ))}
        </ol>
      ) : null}
    </div>
  );
}

function AnswerTable({ table }) {
  return (
    <div className="ca-table-wrap">
      <table>
        <thead>
          <tr>
            {table.head.map((h, i) => (
              <th key={h} scope="col" className={i === 0 ? "" : "is-num"}>
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {table.rows.map((row) => (
            <tr key={row.join("|")}>
              {row.map((cell, i) => (
                <td key={i} className={i === 0 ? "" : "is-num"}>
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function AssistantTurn({ message, onRetry, onAsk, onEvidenceClick }) {
  const [copied, setCopied] = useState(false);
  const [vote, setVote] = useState(null);
  const streaming = message.status === "streaming";
  const finished = message.status === "done";

  async function copy() {
    try {
      await navigator.clipboard.writeText(message.text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1400);
    } catch {
      // Clipboard may be unavailable.
    }
  }

  return (
    <article className={`ca-turn is-assistant is-${message.status}`} aria-label="Diggibyte Assistant reply">
      <header className="ca-turn-meta">
        <span className="ca-avatar" aria-hidden="true">
          <Sparkles size={13} strokeWidth={2} />
        </span>
        Diggibyte Assistant
        <span className="ca-faint">{formatTime(message.createdAt)}</span>
      </header>

      <Thinking message={message} />

      {message.text ? <Rich text={message.text} streaming={streaming} onEvidenceClick={onEvidenceClick} /> : null}
      {message.draft ? <pre className="rt-chat-draft">{message.draft}</pre> : null}
      {message.table ? <AnswerTable table={message.table} /> : null}
      {message.sql ? (
        <details className="rt-chat-sql">
          <summary>Generated SQL</summary>
          <pre>{message.sql}</pre>
        </details>
      ) : null}
      {message.artifacts?.length > 0 ? (
        <div className="ca-artifacts" aria-label="Artifacts">
          {message.artifacts.map((art) => (
            <div key={art.id} className="ca-artifact ax-art-card">
              <div className="ca-artifact-head">
                <strong>{art.title || art.kindLabel || art.kind}</strong>
                <span className="ca-faint">{art.kindLabel || art.kind}</span>
              </div>
              <ArtifactBody artifact={art} view="chart" />
            </div>
          ))}
        </div>
      ) : null}

      {message.status === "stopped" ? <p className="ca-note">Stopped. You can regenerate this reply.</p> : null}

      {message.sources?.length > 0 && finished ? (
        <div className="ca-sources" aria-label="Sources">
          {message.sources.map((s) => (
            <Link key={s.label} to={s.to} className="ca-source">
              {s.label}
              <ArrowUpRight size={12} strokeWidth={2} aria-hidden="true" />
            </Link>
          ))}
        </div>
      ) : null}

      {message.meta && finished ? <div className="ca-note">Sources: {message.meta}</div> : null}

      {finished && message.followUps?.length > 0 ? (
        <div className="ca-followups" aria-label="Follow-up questions">
          {message.followUps.map((f) => (
            <button key={f} type="button" className="ca-chip" onClick={() => onAsk(f)}>
              {f}
            </button>
          ))}
        </div>
      ) : null}

      {finished || message.status === "stopped" ? (
        <div className="ca-actions">
          <button type="button" className="ca-icon-btn" onClick={copy} aria-label="Copy reply" title="Copy">
            {copied ? <Check size={14} strokeWidth={2} /> : <Copy size={14} strokeWidth={1.8} />}
          </button>
          <button type="button" className="ca-icon-btn" onClick={() => onRetry(message.id)} aria-label="Regenerate reply" title="Regenerate">
            <RotateCcw size={14} strokeWidth={1.8} />
          </button>
          <button
            type="button"
            className={`ca-icon-btn ${vote === "up" ? "is-on" : ""}`}
            aria-pressed={vote === "up"}
            aria-label="Helpful"
            onClick={() => setVote(vote === "up" ? null : "up")}
          >
            <ThumbsUp size={14} strokeWidth={1.8} />
          </button>
          <button
            type="button"
            className={`ca-icon-btn ${vote === "down" ? "is-on" : ""}`}
            aria-pressed={vote === "down"}
            aria-label="Not helpful"
            onClick={() => setVote(vote === "down" ? null : "down")}
          >
            <ThumbsDown size={14} strokeWidth={1.8} />
          </button>
        </div>
      ) : null}
    </article>
  );
}

export default function RetailAssistantThread({ messages, starters, onAsk, onRetry, onEvidenceClick }) {
  const scroller = useRef(null);
  const stick = useRef(true);
  const [showJump, setShowJump] = useState(false);

  useLayoutEffect(() => {
    const el = scroller.current;
    if (el && stick.current) el.scrollTop = el.scrollHeight;
  });

  function onScroll() {
    const el = scroller.current;
    if (!el) return;
    const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < STICK_PX;
    stick.current = atBottom;
    setShowJump(!atBottom);
  }

  function jump() {
    const el = scroller.current;
    if (!el) return;
    stick.current = true;
    setShowJump(false);
    el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }

  if (messages.length === 0) {
    return (
      <div className="ca-empty">
        <span className="ca-avatar is-lg" aria-hidden="true">
          <Sparkles size={20} strokeWidth={1.9} />
        </span>
        <h3>Ask about retention</h3>
        <p>
          I answer from the synthetic Databricks gold tables and cite evidence IDs. Nothing I draft is ever sent
          without human approval.
        </p>
        <div className="ca-starters">
          {starters.map((s) => (
            <button key={s} type="button" className="ca-chip" onClick={() => onAsk(s)}>
              {s}
            </button>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="ca-thread-wrap">
      <div className="ca-thread" ref={scroller} onScroll={onScroll} role="log" aria-live="off">
        {messages.map((m) =>
          m.role === "user" ? (
            <div key={m.id} className="ca-turn is-user">
              <div className="ca-bubble">{m.text}</div>
            </div>
          ) : (
            <AssistantTurn
              key={m.id}
              message={m}
              onRetry={onRetry}
              onAsk={onAsk}
              onEvidenceClick={onEvidenceClick}
            />
          ),
        )}
      </div>
      {showJump ? (
        <button type="button" className="ca-jump" onClick={jump}>
          <ArrowDown size={13} strokeWidth={2} aria-hidden="true" /> Latest
        </button>
      ) : null}
    </div>
  );
}
