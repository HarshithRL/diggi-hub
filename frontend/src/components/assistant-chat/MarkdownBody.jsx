import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

const EVIDENCE_RE = /(\[E\d+\])/g;

function splitEvidence(text, onEvidenceClick) {
  if (!onEvidenceClick || !text) return text;
  const parts = String(text).split(EVIDENCE_RE);
  if (parts.length === 1) return text;
  return parts.map((part, i) => {
    const m = /^\[(E\d+)\]$/.exec(part);
    if (!m) return part;
    return (
      <button
        key={`e-${i}-${m[1]}`}
        type="button"
        className="ax-md-evidence"
        onClick={() => onEvidenceClick(m[1])}
      >
        {m[1]}
      </button>
    );
  });
}

function mapChildren(children, onEvidenceClick) {
  if (!onEvidenceClick) return children;
  return Array.isArray(children)
    ? children.map((child, i) => {
        if (typeof child === "string") {
          return <span key={i}>{splitEvidence(child, onEvidenceClick)}</span>;
        }
        return child;
      })
    : typeof children === "string"
      ? splitEvidence(children, onEvidenceClick)
      : children;
}

/**
 * GitHub-flavored Markdown for assistant replies.
 * Raw HTML in model output is not rendered (react-markdown default).
 */
export default function MarkdownBody({
  text,
  className = "",
  streaming = false,
  onEvidenceClick = null,
}) {
  const source = String(text || "");
  if (!source && !streaming) return null;

  const components = onEvidenceClick
    ? {
        p: ({ children }) => <p>{mapChildren(children, onEvidenceClick)}</p>,
        li: ({ children }) => <li>{mapChildren(children, onEvidenceClick)}</li>,
        td: ({ children }) => <td>{mapChildren(children, onEvidenceClick)}</td>,
        strong: ({ children }) => <strong>{mapChildren(children, onEvidenceClick)}</strong>,
      }
    : undefined;

  return (
    <div className={`ax-md ${className}`.trim()}>
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
        {source}
      </ReactMarkdown>
      {streaming ? <span className="ax-md-caret" aria-hidden="true" /> : null}
    </div>
  );
}
