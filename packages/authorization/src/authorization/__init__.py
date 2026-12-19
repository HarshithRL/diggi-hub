"""Shared DiggiHub authorization helpers (default-deny)."""

from authorization.permissions import can_use_model, effective_model_ids

__all__ = ["can_use_model", "effective_model_ids"]
