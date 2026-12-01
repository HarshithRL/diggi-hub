"""Per-module dashboard payloads keyed by hub module id."""

from __future__ import annotations


def get_dashboard(module_id: str, headers=None):
    """Return dashboard JSON for a granted module, or None if unsupported."""
    if module_id == "aladdin":
        from modules.aladdin.dashboard import dashboard_payload
        return dashboard_payload()
    return None


def get_dashboard_page(module_id: str, page_id: str, headers=None, params=None):
    """Return one live AI/BI page payload, or None if module has no pages.

    Raises KeyError when ``page_id`` is not allowlisted for the module.
    """
    if module_id == "aladdin-v2":
        plant = (params or {}).get("plant")
        if page_id == "blocks":
            from modules.aladdin_v2.blocks import blocks_payload
            return blocks_payload(plant, headers=headers)
        if page_id == "matrix":
            from modules.aladdin_v2.matrix import matrix_payload
            return matrix_payload(plant, headers=headers)
        if page_id == "cockpit":
            from modules.aladdin_v2.cockpit import cockpit_payload
            return cockpit_payload(plant, headers=headers)
        if page_id == "scrap":
            from modules.aladdin_v2.scrap import scrap_payload
            return scrap_payload(plant, headers=headers)
        if page_id == "scrap_ai":
            from modules.aladdin_v2.scrap_ai import scrap_ai_payload
            return scrap_ai_payload(plant, headers=headers)
        if page_id == "scrap_comments":
            from modules.aladdin_v2.scrap import comments_payload
            return comments_payload(plant, headers=headers, params=params)
        if page_id == "savings":
            from modules.aladdin_v2.savings import savings_payload
            return savings_payload(plant, headers=headers)
        raise KeyError(page_id)
    return None
