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

export default function ArtifactPanel({ artifacts, selectedId, view, copied, handlers }) {
  const selected = artifacts.find((a) => a.id === selectedId) ?? artifacts[0] ?? null;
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

      {artifacts.length === 0 ? (
        <div className="ax-explorer-empty">Charts, tables and documents made in this chat appear here.</div>
      ) : (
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
                <IconButton label={copied ? "Copied" : "Copy artifact"} onClick={handlers.onCopyArtifact}>
                  <Icon name={copied ? "check" : "copy"} />
                </IconButton>
                <IconButton label="Download" onClick={() => downloadArtifact(selected)}>
                  <Icon name="download" />
                </IconButton>
              </div>
              <ArtifactBody artifact={selected} view={view} onView={handlers.onArtifactView} />
            </section>
          )}
        </div>
      )}
    </aside>
  );
}
