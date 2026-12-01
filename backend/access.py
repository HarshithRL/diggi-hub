"""Who may open the admin page, and where each user lands when they open the app.

The landing rule matches `frontend/src/lib/access.js` (`landingFor`).
"""

from db.init_db import POWER_USER

# Only these emails can see or call the admin page. For now: the seeded power user.
ADMIN_EMAILS = frozenset({POWER_USER["email"].strip().lower()})


def is_admin(email):
    return (email or "").strip().lower() in ADMIN_EMAILS


def landing(hub_access, module_slugs):
    """'hub', the slug of the one module the user has, or 'contact_admin'.

    Hub access or two or more modules -> hub. Exactly one module and no hub access ->
    straight into that module. Nothing -> the contact-admin message on the hub page.
    """
    slugs = list(module_slugs)
    if hub_access or len(slugs) > 1:
        return "hub"
    if len(slugs) == 1:
        return slugs[0]
    return "contact_admin"


def landing_path(hub_access, module_slugs):
    where = landing(hub_access, module_slugs)
    return "/" if where in ("hub", "contact_admin") else f"/{where}"
