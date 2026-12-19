import { useRef, useState } from "react";
import { ChevronDown, ChevronRight, FileText, Trash2, Upload } from "lucide-react";
import { Icon } from "./icons.jsx";
import IconButton from "./IconButton.jsx";
import { ArtifactBody, KIND_ICON } from "./artifactRenderers.jsx";

// Saves the artifact's plain text as a .txt file. Browser-only, so no module API is involved.
function downloadArtifact(artifact) {
  try {
    const blob = new Blob([artifact.data.text], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${artifact.title}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  } catch {
    // Download blocked: nothing else to do in a mock.
  }
}

function formatBytes(bytes) {
  const n = Number(bytes);
  if (!Number.isFinite(n) || n <= 0) return "0 B";
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(1)} MB`;
}

function ChatArtifactsBody({ artifacts, selected, view, copied, linkCopied, handlers }) {
  if (artifacts.length === 0) {
    return <div className="ax-explorer-empty">Charts, tables and documents made in this chat appear here.</div>;
  }
  return (
    <div className="ax-explorer-body">
      <div className="ax-artifact-list">
        {artifacts.map((a) => (
          <button
            key={a.id}
            type="button"
            className="ax-item"
            aria-current={selected && a.id === selected.id ? "true" : undefined}
            onClick={() => handlers.onSelectArtifact(a.id)}
          >
            <span className="ax-art-icon" aria-hidden="true">
              <Icon name={KIND_ICON[a.kind]} size={16} />
            </span>
            <span className="ax-grow ax-clip">{a.title}</span>
            <span className="ax-muted ax-small">{a.kindLabel}</span>
          </button>
        ))}
      </div>

      {selected && (
        <section className="ax-preview" aria-label="Artifact preview">
          <div className="ax-preview-head">
            <h3 className="ax-grow">{selected.title}</h3>
            {handlers.onCopyArtifactLink ? (
              <IconButton
                label={linkCopied ? "Link copied" : "Copy share link"}
                onClick={() => handlers.onCopyArtifactLink(selected.id)}
              >
                <Icon name={linkCopied ? "check" : "link"} />
              </IconButton>
            ) : null}
            <IconButton label={copied ? "Copied" : "Copy artifact"} onClick={handlers.onCopyArtifact}>
              <Icon name={copied ? "check" : "copy"} />
            </IconButton>
            <IconButton label="Download" onClick={() => downloadArtifact(selected)}>
              <Icon name="download" />
            </IconButton>
          </div>
          {typeof handlers.getArtifactShareUrl === "function" ? (
            (() => {
              const href = handlers.getArtifactShareUrl(selected.id);
              return href ? (
                <p className="ax-share-link">
                  <a href={href} onClick={(e) => handlers.onOpenArtifactLink?.(e, selected.id)}>
                    Open dashboard link
                  </a>
                </p>
              ) : null;
            })()
          ) : null}
          <ArtifactBody artifact={selected} view={view} onView={handlers.onArtifactView} />
        </section>
      )}
    </div>
  );
}

export default function ArtifactPanel({
  artifacts,
  selectedId,
  view,
  copied,
  linkCopied = false,
  handlers,
  projectSpace = null,
}) {
  const selected = artifacts.find((a) => a.id === selectedId) ?? artifacts[0] ?? null;
  const fileInputRef = useRef(null);
  const [artifactsExpanded, setArtifactsExpanded] = useState(true);

  function handleFileChange(e) {
    const fileList = Array.from(e.target.files || []);
    if (fileList.length > 0 && projectSpace?.onUpload) {
      const mapped = fileList.map((f) => ({
        id: `pf_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`,
        name: f.name,
        size: f.size,
        type: f.type || "application/octet-stream",
        uploadedAt: new Date().toISOString(),
      }));
      projectSpace.onUpload(mapped);
    }
    e.target.value = "";
  }

  if (projectSpace) {
    const files = projectSpace.files || [];
    return (
      <aside className="ax-glass ax-explorer" aria-label="Project Space">
        <div className="ax-explorer-head">
          <h2>Project Space</h2>
          <span className="ax-count">{files.length}</span>
          <span className="ax-grow" />
          <input
            ref={fileInputRef}
            type="file"
            multiple
            hidden
            onChange={handleFileChange}
            aria-label="Upload files to Project Space"
          />
          <button
            type="button"
            className="ax-ps-upload-btn"
            onClick={() => fileInputRef.current?.click()}
          >
            <Upload size={13} strokeWidth={2} aria-hidden="true" />
            Upload
          </button>
          <IconButton label="Collapse Project Space panel" onClick={handlers.onToggleArtifacts}>
            <Icon name="panel" size={19} />
          </IconButton>
        </div>

        <div className="ax-explorer-body ax-ps-body">
          <div className="ax-ps-section">
            {files.length === 0 ? (
              <div className="ax-ps-empty">Upload project documents, spreadsheets or notes to keep them in this space.</div>
            ) : (
              <ul className="ax-ps-files">
                {files.map((f) => (
                  <li key={f.id} className="ax-ps-file">
                    <span className="ax-art-icon" aria-hidden="true">
                      <FileText size={15} strokeWidth={1.8} />
                    </span>
                    <span className="ax-grow ax-clip" title={f.name}>
                      {f.name}
                    </span>
                    <span className="ax-muted ax-small">{formatBytes(f.size)}</span>
                    <button
                      type="button"
                      className="ax-ps-remove"
                      aria-label={`Remove ${f.name}`}
                      title="Remove file"
                      onClick={() => projectSpace.onRemove?.(f.id)}
                    >
                      <Trash2 size={13} strokeWidth={1.8} />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="ax-ps-artifacts">
            <button
              type="button"
              className="ax-ps-collapse-btn"
              aria-expanded={artifactsExpanded}
              onClick={() => setArtifactsExpanded((v) => !v)}
            >
              {artifactsExpanded ? (
                <ChevronDown size={15} strokeWidth={2} aria-hidden="true" />
              ) : (
                <ChevronRight size={15} strokeWidth={2} aria-hidden="true" />
              )}
              <span>Chat artifacts</span>
              <span className="ax-count">{artifacts.length}</span>
            </button>

            {artifactsExpanded ? (
              <ChatArtifactsBody
                artifacts={artifacts}
                selected={selected}
                view={view}
                copied={copied}
                linkCopied={linkCopied}
                handlers={handlers}
              />
            ) : null}
          </div>
        </div>
      </aside>
    );
  }

  return (
    <aside className="ax-glass ax-explorer" aria-label="Artifacts in this chat">
      <div className="ax-explorer-head">
        <h2>Artifacts</h2>
        <span className="ax-count">{artifacts.length}</span>
        <span className="ax-muted ax-grow ax-small">in this chat</span>
        <IconButton label="Collapse artifacts panel" onClick={handlers.onToggleArtifacts}>
          <Icon name="panel" size={19} />
        </IconButton>
      </div>

      <ChatArtifactsBody
        artifacts={artifacts}
        selected={selected}
        view={view}
        copied={copied}
        linkCopied={linkCopied}
        handlers={handlers}
      />
    </aside>
  );
}
