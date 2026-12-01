"""What the agent knows about the request: the page snapshot from the UI and the per-turn context.

The snapshot says where the user is (page, plant, filters). Its `visible` figures are what the screen
shows and are never trusted for answers: tools rebuild the numbers on the server. Runtime context is
not checkpointed, so the token never reaches the database.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any, Collection

from pydantic import BaseModel, ConfigDict, Field, ValidationError

logger = logging.getLogger(__name__)

MAX_SNAPSHOT_BYTES = 4096
Scalar = str | int | float | bool | None


class PageSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=200)

    module_id: str = Field(max_length=40)
    page_id: str = Field(max_length=40)
    path: str = Field(default="/", max_length=200)
    title: str | None = Field(default=None, max_length=80)
    plant: str | None = Field(default=None, max_length=40)
    ui: dict[str, Scalar] = Field(default_factory=dict, max_length=12)
    visible: dict[str, Scalar] = Field(default_factory=dict, max_length=20)


def parse_snapshot(raw: Any, *, module_id: str, pages: Collection[str]) -> PageSnapshot | None:
    """A valid snapshot for this module, or None. Never raises: a bad snapshot must not block chat."""
    if not raw:
        return None
    try:
        if len(json.dumps(raw)) > MAX_SNAPSHOT_BYTES:
            logger.warning("Page snapshot ignored: over %s bytes", MAX_SNAPSHOT_BYTES)
            return None
        snap = PageSnapshot.model_validate(raw)
    except (TypeError, ValueError, ValidationError) as exc:
        logger.warning("Page snapshot ignored: %s", type(exc).__name__)
        return None
    if snap.module_id != module_id or snap.page_id not in pages:
        logger.warning("Page snapshot ignored: module %r page %r", snap.module_id, snap.page_id)
        return None
    return snap


@dataclass(frozen=True)
class AgentContext:
    """LangGraph runtime context for one turn (`runtime.context` in tools and middleware)."""

    email: str
    module_id: str
    conversation_id: str
    page: PageSnapshot | None = None
    model_alias: str | None = None
    token: str | None = field(default=None, repr=False)
    backend: Any = field(default=None, repr=False, compare=False)
