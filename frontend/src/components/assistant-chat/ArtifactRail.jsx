import { Icon } from "./icons.jsx";
import IconButton from "./IconButton.jsx";
import { KIND_ICON } from "./artifactRenderers.jsx";

// The collapsed artifacts / Project Space panel: one expand button, a count, and an icon per artifact.
export default function ArtifactRail({ artifacts, handlers, projectSpace = null }) {
  const count = projectSpace ? (projectSpace.files?.length || 0) + artifacts.length : artifacts.length;
  const label = projectSpace ? `Show Project Space (${count})` : `Show artifacts (${artifacts.length})`;
  return (
    <aside className="ax-glass ax-rail" aria-label={projectSpace ? "Project Space panel, collapsed" : "Artifacts panel, collapsed"}>
      <IconButton label={label} onClick={handlers.onToggleArtifacts}>
        <Icon name="panel" size={19} />
      </IconButton>
      <span className="ax-rail-count" aria-hidden="true">
        {count}
      </span>
      {artifacts.map((a) => (
        <IconButton key={a.id} label={a.title} onClick={() => handlers.onSelectArtifact(a.id)}>
          <Icon name={KIND_ICON[a.kind]} />
        </IconButton>
      ))}
    </aside>
  );
}
