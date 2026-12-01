import { Icon } from "./icons.jsx";

// Button that opens the project choices (the choices render under the composer).
export default function ProjectPicker({ label, open, onToggle }) {
  return (
    <button type="button" className="ax-outline-btn" aria-expanded={open} onClick={onToggle}>
      <Icon name="folder" size={14} />
      {label}
    </button>
  );
}
