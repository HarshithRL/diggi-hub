import { useNavigate } from "react-router-dom";
import { Plus } from "lucide-react";
import { useFlowConfig } from "../../../../modules/aladdin/flows.js";

/**
 * Home CTA — opens Assistant until project create is wired in this shell.
 */
export default function CreateProjectDialog({ variant = "default" }) {
  const navigate = useNavigate();
  const cfg = useFlowConfig();

  return (
    <button
      className={variant === "home" ? "ala-home-new" : "btn-new"}
      type="button"
      onClick={() =>
        navigate("/aladdin/chat", {
          state: {
            draft: "Create a new sourcing project",
            draftId: Date.now(),
          },
        })
      }
    >
      {variant === "home" ? <Plus size={16} strokeWidth={2.25} aria-hidden="true" /> : <span>+</span>}
      {cfg.projects.newLabel}
    </button>
  );
}
