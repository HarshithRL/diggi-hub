"""Turn SDK errors into messages that are safe to show. Shared by every product in the package."""


def public_sdk_message(
    exc,
    *,
    subject="Could not load the Databricks user.",
    hint="Check the CLI profile or App user authorization.",
):
    """Keep the SDK's own sentence, unless it looks like it carries a credential."""
    text = " ".join(str(exc).split())
    for marker in (". Config:", " Env:"):
        cut = text.find(marker)
        if cut != -1:
            text = text[:cut]
    lowered = text.lower()
    leaked = ("dapi", "bearer ", "access_token=", "authorization:", "x-forwarded-access-token")
    if not text or any(marker in lowered for marker in leaked):
        return f"{subject} {hint}"
    if len(text) > 240:
        text = text[:240].rstrip() + "..."
    return f"{subject} {text}"
