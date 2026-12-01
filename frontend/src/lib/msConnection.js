// Microsoft 365 sign-in state for the Profile connectors card. Pure functions so node --test can cover them.

export const MS_LOGIN_PATH = "/api/connectors/microsoft/login";
// Outlook needs the per-user Microsoft sign-in. SharePoint is app-only and has its own status.
export const MS_CONNECTOR_IDS = ["outlook"];

// "unavailable": signed in, but Microsoft did not answer the last refresh; the server keeps the session.
const USABLE_STATES = new Set(["connected", "unavailable"]);

// Fixed text per server reason code; the page never shows Microsoft's own error text.
const REASON_TEXT = {
  not_configured: "Microsoft sign-in is not set up for this app yet.",
  access_denied: "Microsoft sign-in was cancelled.",
  state_expired: "That sign-in link expired or was already used. Try again.",
  session_mismatch: "That sign-in was started by another hub session. Try again.",
  unavailable: "Microsoft could not be reached. Try again in a moment.",
  sign_in_failed: "Microsoft sign-in failed. Try again.",
};

export function connectorUsable(id, msStatus, spStatus) {
  if (id === "sharepoint") return spStatus?.state === "connected";
  if (MS_CONNECTOR_IDS.includes(id)) return USABLE_STATES.has(msStatus?.state);
  return true;
}

export function readMsReturn(search) {
  const params = new URLSearchParams(search || "");
  const outcome = params.get("ms");
  if (outcome === "connected") return { ok: true, message: "Microsoft 365 connected. Outlook is on." };
  if (outcome === "error") {
    return { ok: false, message: REASON_TEXT[params.get("reason")] || REASON_TEXT.sign_in_failed };
  }
  return null;
}

// After a Microsoft sign-in only Outlook is switched on; SharePoint does not depend on it.
export function activateMsConnectors(selection) {
  const next = { ...(selection || {}) };
  for (const id of MS_CONNECTOR_IDS) next[id] = true;
  return next;
}

export function spBadgeText(spStatus) {
  switch (spStatus?.state) {
    case "connected":
      return "Connected";
    case "unavailable":
      return "Unavailable";
    case "not_configured":
      return "Not set up";
    case "loading":
      return "Checking";
    default:
      return "Could not check";
  }
}

export function spStatusText(spStatus) {
  const sites = spStatus?.sites || [];
  switch (spStatus?.state) {
    case "connected":
      return `Read access to ${sites.length} SharePoint site${sites.length === 1 ? "" : "s"}.`;
    case "not_configured":
      return "No SharePoint sites are set up for this app yet.";
    case "unavailable":
      if (sites.some((site) => site.state === "site_not_granted")) {
        return "An admin has not yet granted this app access to a configured site.";
      }
      return "SharePoint could not be reached right now.";
    case "loading":
      return "Checking SharePoint access…";
    default:
      return "Could not check SharePoint access.";
  }
}

// Badge next to the "Microsoft 365" name, as in the approved design.
export function msBadgeText(msStatus) {
  switch (msStatus?.state) {
    case "connected":
      return "Connected";
    case "unavailable":
      return "Unavailable";
    case "expired":
      return "Expired";
    case "not_configured":
      return "Not set up";
    case "loading":
      return "Checking";
    case "error":
      return "Error";
    default:
      return "Not connected";
  }
}

export function msStatusText(msStatus) {
  switch (msStatus?.state) {
    case "connected":
      return msStatus.account ? `Signed in as ${msStatus.account}` : "Signed in";
    case "unavailable":
      return `Signed in${msStatus.account ? ` as ${msStatus.account}` : ""}. Microsoft is not reachable right now.`;
    case "expired":
      return "Your Microsoft sign-in expired. Sign in again.";
    case "not_configured":
      return REASON_TEXT.not_configured;
    case "loading":
      return "Checking Microsoft sign-in…";
    case "error":
      return "Could not check your Microsoft sign-in.";
    default:
      return "Sign in once to enable Outlook and SharePoint.";
  }
}
