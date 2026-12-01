"""Load the signed-in user's display name and email."""

from platform_databricks._errors import public_sdk_message as _public_sdk_message
from platform_databricks.auth import AuthError
from platform_databricks.client import workspace_client


def fetch_identity(*, mode, profile=None, token=None):
    """Call current_user.me() and return display_name and email only."""
    try:
        client = workspace_client(mode=mode, profile=profile, token=token)
        me = client.current_user.me()
    except AuthError:
        raise
    except Exception as exc:
        raise AuthError(_public_sdk_message(exc)) from exc
    return identity_from_user(me)


def identity_from_user(me):
    user_name = (getattr(me, "user_name", None) or "").strip()
    email = _primary_email(me) or (user_name if "@" in user_name else "")
    display_name = (getattr(me, "display_name", None) or "").strip() or email or user_name
    if not display_name or not email:
        raise AuthError("Databricks did not return a user name and email.")
    return {"display_name": display_name, "email": email}


def _primary_email(me):
    primary = ""
    for item in getattr(me, "emails", None) or []:
        value = (getattr(item, "value", None) or "").strip()
        if not value and isinstance(item, dict):
            value = str(item.get("value") or "").strip()
        if not value:
            continue
        is_primary = getattr(item, "primary", None)
        if is_primary is None and isinstance(item, dict):
            is_primary = item.get("primary")
        if is_primary:
            return value
        if not primary:
            primary = value
    return primary


def identity_fields(identity):
    """Name and email fields the UI needs, derived from {display_name, email}."""
    display_name = (identity.get("display_name") or "").strip()
    email = (identity.get("email") or "").strip()
    parts = display_name.split()
    if len(parts) >= 2:
        initials = (parts[0][0] + parts[1][0]).upper()
    else:
        initials = (parts[0] if parts else "?")[:2].upper()
    return {
        "email": email,
        "display_name": display_name,
        "given_name": parts[0] if parts else "",
        "preferred_username": display_name,
        "initials": initials,
    }
