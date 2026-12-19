"""Profile and hub payloads driven by backend/config/profile.yml."""

from __future__ import annotations

from config import load_profile
from platform_databricks import identity_fields


def _cfg() -> dict:
    return load_profile()


def is_admin(email: str) -> bool:
    emails = {str(e).strip().lower() for e in (_cfg().get("admin_emails") or []) if e}
    return (email or "").strip().lower() in emails


def landing(hub_access, module_slugs):
    """'hub', the slug of the one module the user has, or 'contact_admin'."""
    slugs = list(module_slugs)
    if hub_access or len(slugs) > 1:
        return "hub"
    if len(slugs) == 1:
        return slugs[0]
    return "contact_admin"


def landing_path(hub_access, module_slugs):
    where = landing(hub_access, module_slugs)
    return "/" if where in ("hub", "contact_admin") else f"/{where}"


def modules_grant():
    """Assigned modules for Profile and hub access checks."""
    return [dict(row) for row in (_cfg().get("modules_grant") or [])]


def modules_catalog():
    """Full module catalog for the hub (before grant / filter)."""
    return [dict(row) for row in (_cfg().get("modules_catalog") or [])]


def hub_categories(modules=None):
    """Ordered category labels for the hub filter tabs."""
    catalog = modules if modules is not None else modules_catalog()
    order = list(_cfg().get("category_order") or [])
    ordered = [c for c in order if any(m.get("category") == c for m in catalog)]
    ordered += sorted({m.get("category") for m in catalog if m.get("category")} - set(ordered))
    return ordered


def hub_greeting(display_name=""):
    """Format the hub hero title as \"Hey {first name}\"."""
    name = (display_name or "").strip()
    first = name.split()[0] if name else ""
    return f"Hey {first}" if first else "Hey"


def avatar_config():
    """Resolve avatar into use_image / path / initials for the hero avatar."""
    pic = _cfg().get("avatar") or {}
    use_image = bool(pic.get("use_image"))
    path = str(pic.get("path") or "").strip()
    initials = str(pic.get("initials") or "HR").strip() or "HR"
    if use_image and path:
        return {"use_image": True, "path": path, "initials": initials}
    return {"use_image": False, "path": None, "initials": initials}


def ms_status_payload():
    ms = (_cfg().get("connectors") or {}).get("microsoft") or {}
    return {
        "state": ms.get("state") or "disconnected",
        "account": ms.get("account"),
    }


def sp_status_payload():
    sp = (_cfg().get("connectors") or {}).get("sharepoint") or {}
    return {
        "state": sp.get("state") or "not_configured",
        "sites": list(sp.get("sites") or []),
    }


def memory_payload():
    mem = _cfg().get("memory") or {}
    return {
        "enabled": bool(mem.get("enabled")),
        "items": [dict(item) for item in (mem.get("items") or [])],
    }


def usage_payload(period):
    usage = _cfg().get("usage") or {}
    tokens = int(usage.get("total_tokens") or 0)
    messages = int(usage.get("total_messages") or 0)
    by_module = [
        {
            "slug": slug,
            "name": meta.get("name") or slug,
            "tokens": int(meta.get("tokens") or 0),
            "requests": 0,
        }
        for slug, meta in (usage.get("tokens_by_module") or {}).items()
    ]
    return {
        "period": period,
        "requests": messages,
        "tokens": tokens,
        "prompt_tokens": int(tokens * 0.65),
        "completion_tokens": int(tokens * 0.35),
        "tool_calls": messages,
        "presentations": 0,
        "by_module": by_module,
    }


def models_payload():
    prefs = _cfg().get("preferences") or {}
    return {
        "default": prefs.get("default_model") or "haiku",
        "models": [dict(model) for model in (prefs.get("models") or [])],
    }


def default_theme():
    return str((_cfg().get("preferences") or {}).get("theme") or "dark")


def default_model():
    return str((_cfg().get("preferences") or {}).get("default_model") or "haiku")


def databricks_connector_enabled():
    return bool((_cfg().get("connectors") or {}).get("databricks_lakehouse"))


def profile_payload(identity):
    """Identity + preferences used by GET /api/me. Name and email come from Databricks."""
    account = _cfg().get("account") or {}
    grants = modules_grant()
    slugs = [g["slug"] for g in grants if g.get("slug")]
    hub_access = bool(account.get("listed_in_hub"))
    email = (identity.get("email") or "").strip()
    no_access = not hub_access and not grants
    return {
        **identity_fields(identity),
        "persona": account.get("persona") or "member",
        "status": account.get("status") or "active",
        "hub": hub_access,
        "hub_access": hub_access,
        "start_page": account.get("start_page") or "Module hub",
        "preferred_mode": default_theme(),
        "preferred_model": default_model(),
        "databricks_connector": databricks_connector_enabled(),
        "contact_admin": no_access,
        "landing": landing(hub_access, slugs),
        "landing_path": landing_path(hub_access, slugs),
        "is_admin": is_admin(email),
        "modules": [
            {
                "slug": g.get("slug"),
                "name": g.get("name"),
                "icon": g.get("icon") or g.get("slug"),
                "permission": "admin" if is_admin(email) else "member",
                "status": g.get("status"),
                "subsection": g.get("subsection"),
            }
            for g in grants
        ],
    }
