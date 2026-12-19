"""Pure permission helpers (no Flask / DB imports).

Callers supply the allowlists already loaded from the control-plane DB.
"""

from __future__ import annotations


def effective_model_ids(module_model_ids, user_module_model_ids) -> set[str]:
    """M_effective = M_module ∩ M_user,module."""
    return set(module_model_ids or []) & set(user_module_model_ids or [])


def can_use_model(
    *,
    user_active: bool,
    module_active: bool,
    model_active: bool,
    has_module_access: bool,
    module_allows_model: bool,
    user_allows_model: bool,
) -> bool:
    """Default-deny gate matching the DiggiHub authorization flowchart."""
    return bool(
        user_active
        and has_module_access
        and module_active
        and model_active
        and module_allows_model
        and user_allows_model
    )
