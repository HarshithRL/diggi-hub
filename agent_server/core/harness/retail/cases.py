"""Case-file offload for the Retail harness (not the git repo)."""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path
from typing import Any

_ROOT: Path | None = None


def _root() -> Path:
    global _ROOT
    if _ROOT is None:
        _ROOT = Path(tempfile.gettempdir()) / "diggi-hub-retail-cases"
        _ROOT.mkdir(parents=True, exist_ok=True)
    return _ROOT


def set_cases_root(path: Path | None) -> None:
    """Override storage root (tests)."""
    global _ROOT
    _ROOT = path
    if path is not None:
        path.mkdir(parents=True, exist_ok=True)


def case_path(conversation_id: str, customer_id: str) -> Path:
    safe_conv = "".join(c for c in conversation_id if c.isalnum() or c in "_-")[:64] or "anon"
    safe_cust = "".join(c for c in customer_id if c.isalnum() or c in "_-")[:64] or "unknown"
    folder = _root() / safe_conv
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{safe_cust}.json"


def write_case(conversation_id: str, customer_id: str, payload: dict[str, Any]) -> str:
    path = case_path(conversation_id, customer_id)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(path)


def read_case(conversation_id: str, customer_id: str) -> dict[str, Any] | None:
    path = case_path(conversation_id, customer_id)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    return data if isinstance(data, dict) else None


def delete_conversation_cases(conversation_id: str) -> None:
    safe_conv = "".join(c for c in conversation_id if c.isalnum() or c in "_-")[:64]
    folder = _root() / safe_conv
    if folder.is_dir():
        shutil.rmtree(folder, ignore_errors=True)
