import { Icon } from "./icons.jsx";
import { KIND_ICON } from "./artifactRenderers.jsx";

export default function ArtifactChips({ chips, onSelect }) {
  return (
    <div className="ax-chips">
      {chips.map((a) => (
        <button key={a.id} type="button" className="ax-chip" onClick={() => onSelect(a.id)}>
          <span className="ax-chip-icon" aria-hidden="true">
            <Icon name={KIND_ICON[a.kind]} />
          </span>
          <span className="ax-clip">{a.title}</span>
          <span className="ax-muted">{a.kindLabel}</span>
        </button>
      ))}
    </div>
  );
}
