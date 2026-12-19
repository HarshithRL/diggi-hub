"""Progressive-disclosure skills for the Retail harness."""

from __future__ import annotations

from pathlib import Path
from typing import Any

SKILLS_DIR = Path(__file__).resolve().parent / "skills"
MAX_SKILL_CHARS = 8000  # ~2k tokens budget

# name -> (description, roles that may load it). dashboard-design is shared.
SKILL_INDEX: dict[str, dict[str, Any]] = {
    "rca-exec": {
        "description": "Portfolio root cause for the Chief Commercial Officer",
        "roles": frozenset({"exec"}),
        "path": "rca-exec/SKILL.md",
    },
    "rca-kam": {
        "description": "Account root cause and call brief for the Key Account Manager",
        "roles": frozenset({"kam"}),
        "path": "rca-kam/SKILL.md",
    },
    "rca-lead": {
        "description": "Grounding check for the Retention Lead",
        "roles": frozenset({"lead"}),
        "path": "rca-lead/SKILL.md",
    },
    "rca-ds": {
        "description": "Score, calibration, and DQ root cause for the Model Owner",
        "roles": frozenset({"ds"}),
        "path": "rca-ds/SKILL.md",
    },
    "dashboard-design": {
        "description": "Layout rules for a dashboard artifact (one question, 3–6 numbers)",
        "roles": frozenset({"exec", "kam", "lead", "ds"}),
        "path": "dashboard-design/SKILL.md",
    },
}

ROLE_SKILL = {
    "exec": "rca-exec",
    "kam": "rca-kam",
    "lead": "rca-lead",
    "ds": "rca-ds",
}


def skill_index_lines() -> str:
    lines = []
    for name, meta in SKILL_INDEX.items():
        lines.append(f"- {name} — {meta['description']}")
    return "\n".join(lines)


def skill_allowed_for_role(name: str, role: str | None) -> bool:
    meta = SKILL_INDEX.get(name)
    if not meta:
        return False
    if name == "dashboard-design":
        return True
    return (role or "exec") in meta["roles"]


def load_skill_body(name: str, *, role: str | None = None) -> str:
    meta = SKILL_INDEX.get(name)
    if not meta:
        raise KeyError(f"Unknown skill '{name}'.")
    if not skill_allowed_for_role(name, role):
        raise PermissionError(f"Skill '{name}' is not allowed for role '{role}'.")
    path = SKILLS_DIR / meta["path"]
    if not path.is_file():
        raise FileNotFoundError(f"Skill file missing: {path}")
    text = path.read_text(encoding="utf-8").strip()
    if len(text) > MAX_SKILL_CHARS:
        text = text[: MAX_SKILL_CHARS - 1] + "…"
    return text
