import { Box, CircleDollarSign, ClipboardCheck, Users } from "lucide-react";

const ICONS = {
  aladdin: ClipboardCheck,
  "aladdin-v2": CircleDollarSign,
  "retail-ai": Users,
};

export default function ModuleIcon({ moduleId, size = 48, solid = false }) {
  const Icon = ICONS[moduleId] || Box;
  const iconSize = Math.round(size * 0.5);

  return (
    <span
      className={"module-icon" + (solid ? " is-solid" : "")}
      style={{ width: size, height: size }}
      aria-hidden="true"
    >
      <Icon size={iconSize} strokeWidth={1.8} />
    </span>
  );
}
