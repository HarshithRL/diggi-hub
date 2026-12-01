import ModuleIcon from "../ModuleIcon.jsx";
import { messageAttachments } from "../../lib/chatSession.js";

function renderMarkdownLite(text) {
  if (!text) return null;
  return text.split("\n").map((line, index) => (
    <p key={index} style={{ margin: line.trim() ? "0 0 0.55em" : "0 0 0.35em" }}>
      {line || "\u00a0"}
    </p>
  ));
}

export default function ChatMessage({
  message,
  module,
  status,
  busy,
  isLast,
  onSendFollowup,
}) {
  if (message.role === "user") {
    const attachments = messageAttachments(message);
    return (
      <div className="msg msg-user">
        <div className="user-stack">
          {attachments.length ? (
            <div className="artifact-tiles">
              {attachments.map((item) => (
                <div key={item.name + (item.href || "")} className="artifact-tile">
                  <div className="artifact-tile-main is-static">
                    <span className="artifact-tile-icon is-text" aria-hidden="true">
                      📄
                    </span>
                    <span className="artifact-tile-copy">
                      <span className="artifact-tile-name">{item.name}</span>
                      <span className="artifact-tile-type">Attachment</span>
                    </span>
                  </div>
                </div>
              ))}
            </div>
          ) : null}
          <div className="bubble">{message.content}</div>
        </div>
      </div>
    );
  }

  return (
    <article className="msg msg-ai">
      {module ? <ModuleIcon moduleId={module.id} size={30} /> : null}
      <div className="ai-body">
        {message.streaming && !message.content ? (
          <div className="thinking" aria-live="polite">
            <span className="dots"><i /><i /><i /></span>
            {status || "Starting"}
          </div>
        ) : null}
        {message.content ? (
          <div className={"md" + (message.streaming ? " is-streaming" : "")}>
            {renderMarkdownLite(message.content)}
          </div>
        ) : null}
        {message.stopped ? <p className="stopped">Stopped. Send a new message to continue.</p> : null}

        {!message.streaming && message.sources ? (
          <div className="sources">
            <span>Sources</span>
            {message.sources.map((s) => (
              <span key={s} className="source">{s}</span>
            ))}
          </div>
        ) : null}

        {!message.streaming && message.meta ? (
          <div className="msg-actions">
            <button type="button" onClick={() => navigator.clipboard?.writeText(message.content)}>Copy</button>
            <button type="button" aria-label="Mark helpful">Helpful</button>
            <button type="button" aria-label="Mark not helpful">Not helpful</button>
            <span className="meta">
              {message.meta.tokens} tokens in {(message.meta.latency_ms / 1000).toFixed(2)} s
            </span>
          </div>
        ) : null}

        {!message.streaming && message.followups && isLast ? (
          <div className="followups">
            {message.followups.map((f) => (
              <button key={f} type="button" onClick={() => onSendFollowup(f)} disabled={busy}>
                {f}
              </button>
            ))}
          </div>
        ) : null}
      </div>
    </article>
  );
}
