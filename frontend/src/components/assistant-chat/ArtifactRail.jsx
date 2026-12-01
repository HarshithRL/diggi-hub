import { Icon } from "./icons.jsx";
import IconButton from "./IconButton.jsx";
import { KIND_ICON } from "./artifactRenderers.jsx";

// The collapsed artifacts panel: one expand button, a count, and an icon per artifact.
export default function ArtifactRail({ artifacts, handlers }) {
  const label = `Show artifacts (${artifacts.length})`;
  return (
    <aside className="ax-glass ax-rail" aria-label="Artifacts panel, collapsed">
      <IconButton label={label} onClick={handlers.onToggleArtifacts}>
        <Icon name="panel" size={19} />
      </IconButton>
      <span className="ax-rail-count" aria-hidden="true">
        {artifacts.length}
      </span>
      {artifacts.map((a) => (
        <IconButton key={a.id} label={a.title} onClick={() => handlers.onSelectArtifact(a.id)}>
          <Icon name={KIND_ICON[a.kind]} />
        </IconButton>
      ))}
    </aside>
  );
}
