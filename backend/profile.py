"""Mock data for the Profile page (demo / no DB).

Mirrors the frontend Profile sections (profile-section-*).
app.py mounts routes and holds mutable session state
(theme, model, avatar, memory edits).
"""

from platform_databricks import identity_fields


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _flag(value):
    """Parse demo toggle strings like \"True\" / \"False\" into booleans."""
    return str(value).strip().lower() in ("true", "1", "yes", "on")


# ---------------------------------------------------------------------------
# Profile  (profile-section-profile)
# Hero card: name, email, persona / status badges, avatar.
#
# profile_picture["pic"] = [use_image, image_path, initials]
#   use_image True  -> serve the image at image_path
#   use_image False -> fall back to initials (last list element)
# ---------------------------------------------------------------------------

profile_picture = {
    "pic": [True, r"C:\Users\HarshithR\Downloads\profile_image.jpg", "HR"],
}


def avatar_config():
    """Resolve profile_picture into use_image / path / initials for the hero avatar."""
    pic = profile_picture.get("pic") or [False, "", "HR"]
    use_image = bool(pic[0]) if len(pic) >= 1 else False
    path = str(pic[1]).strip() if len(pic) >= 2 else ""
    initials = str(pic[2]).strip() if len(pic) >= 3 and str(pic[2]).strip() else "HR"
    if use_image and path:
        return {"use_image": True, "path": path, "initials": initials}
    return {"use_image": False, "path": None, "initials": initials}


# ---------------------------------------------------------------------------
# Modules  (profile-section-modules)
# Apps the user can open from the hub. Also used as the /api/me grant list.
#
# module_associated: name -> [tagline, icon_id, status]
#   icon_id maps to ModuleIcon on the frontend
#   (aladdin = clipboard).
# ---------------------------------------------------------------------------

module_associated = {
    "Aladdin": [
        "Vendor shortlists, quote comparison, and purchase orders.",
        "aladdin",
        "active",
    ],
}


def modules_grant():
    """Assigned modules for Profile and hub access checks."""
    return [
        {
            "slug": icon,
            "name": name,
            "status": status,
            "subsection": tagline,
            "icon": icon,
        }
        for name, (tagline, icon, status) in module_associated.items()
    ]


# ---------------------------------------------------------------------------
# Connectors  (profile-section-connectors)
# Databricks lakehouse toggle + Microsoft 365 / SharePoint stubs.
# ---------------------------------------------------------------------------

# String flag: "True" = switch on, "False" = switch off.
databricks_connector = "False"

MicrosoftStatus = {
    "state": "disconnected",
    "account": None,
}

SharePointStatus = {
    "state": "not_configured",
    "sites": [],
}


def ms_status_payload():
    return dict(MicrosoftStatus)


def sp_status_payload():
    return dict(SharePointStatus)


# ---------------------------------------------------------------------------
# Memory  (profile-section-memory)
# "Use memory in chats" toggle + remembered preference items.
# ---------------------------------------------------------------------------

# String flag: "True" = switch on, "False" = switch off.
memory = "True"

Memory = [
    {
        "id": "m1",
        "text": "Prefers concise answers with a short recommendation first.",
        "source": "Learned from chat · Oct 21",
    },
    {
        "id": "m2",
        "text": "Works mostly with EMEA procurement data.",
        "source": "Learned from chat · Oct 18",
    },
    {
        "id": "m3",
        "text": "Asks for tables when comparing vendors or quotes.",
        "source": "Added manually · Oct 12",
    },
]


def memory_payload():
    return {
        "enabled": _flag(memory),
        "items": list(Memory),
    }


# ---------------------------------------------------------------------------
# Usage  (profile-section-usage)
# Token / message totals and per-module breakdown for the current period.
# ---------------------------------------------------------------------------

Usage = {
    "total_tokens": 2_500_000,
    "total_messages": 421,
    "tokens_by_module": {
        "aladdin": {"name": "Aladdin", "tokens": 2_500_000},
    },
}


def usage_payload(period):
    by_module = [
        {"slug": slug, "name": meta["name"], "tokens": meta["tokens"], "requests": 0}
        for slug, meta in Usage["tokens_by_module"].items()
    ]
    return {
        "period": period,
        "requests": Usage["total_messages"],
        "tokens": Usage["total_tokens"],
        "prompt_tokens": int(Usage["total_tokens"] * 0.65),
        "completion_tokens": int(Usage["total_tokens"] * 0.35),
        "tool_calls": Usage["total_messages"],
        "presentations": 0,
        "by_module": by_module,
    }


# ---------------------------------------------------------------------------
# Preferences  (profile-section-preferences)
# Theme mode + default model picker.
# ---------------------------------------------------------------------------

Theme = "dark"
Default_Model = "haiku"

Models = {
    "default": "haiku",
    "models": [
        {"id": "haiku", "alias": "haiku", "label": "Haiku"},
        {"id": "claude-haiku-4-5", "label": "Claude Haiku 4.5"},
        {"id": "claude-sonnet-4-6", "label": "Claude Sonnet 4.6"},
    ],
}


def models_payload():
    return {
        "default": Models["default"],
        "models": [dict(model) for model in Models["models"]],
    }


# ---------------------------------------------------------------------------
# Account  (profile-section-account)
# Persona, status, hub listing, start page.
# Name and email come from platform_databricks.identity_fields.
# ---------------------------------------------------------------------------

Account = {
    "persona": "member",
    "status": "active",
    "start_page": "Module hub",
    "listed_in_hub": True,
}


# ---------------------------------------------------------------------------
# Aggregate payloads
# Built from the blocks above for GET /api/me and related routes.
# ---------------------------------------------------------------------------

def profile_payload(identity):
    """Identity + preferences used by GET /api/me. Name and email come from Databricks."""
    return {
        **identity_fields(identity),
        "persona": Account["persona"],
        "status": Account["status"],
        "hub": Account["listed_in_hub"],
        "start_page": Account["start_page"],
        "preferred_mode": Theme,
        "preferred_model": Default_Model,
        "databricks_connector": _flag(databricks_connector),
        "modules": modules_grant(),
    }
