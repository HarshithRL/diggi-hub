// Browser error reports, sent to POST /api/client-logs. Fire-and-forget: reporting must never
// reach the UI, so every path here swallows its own errors. Local console output is kept.

const ENDPOINT = "/api/client-logs";
const MAX_PER_MINUTE = 10;
const MAX_MESSAGE = 500;
const FIELD_KEYS = ["status", "op", "module_id", "file_count", "duration_ms"];

const sentAt = [];

function underCap(now = Date.now()) {
  while (sentAt.length && now - sentAt[0] > 60_000) sentAt.shift();
  if (sentAt.length >= MAX_PER_MINUTE) return false;
  sentAt.push(now);
  return true;
}

function allowedFields(fields) {
  const kept = {};
  for (const key of FIELD_KEYS) {
    const value = fields?.[key];
    if (typeof value === "number" || (typeof value === "string" && value)) kept[key] = value;
  }
  return kept;
}

function send(entry) {
  try {
    if (typeof fetch !== "function" || !underCap()) return;
    fetch(ENDPOINT, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(entry),
      keepalive: true,
    }).catch(() => {});
  } catch {
    // Reporting must never throw.
  }
}

// options: { requestId, status, op, module_id, file_count, duration_ms }; only the allow-listed keys are sent.
function emit(level, slug, error, options = {}) {
  try {
    const { requestId, ...fields } = options;
    const text = String(error?.message ?? error ?? "");
    send({
      level,
      event: slug.startsWith("ui.") ? slug : `ui.${slug}`,
      message: text.slice(0, MAX_MESSAGE),
      route: typeof window !== "undefined" ? window.location.pathname : undefined,
      request_id: requestId || undefined,
      fields: allowedFields(fields),
    });
  } catch {
    // Reporting must never throw.
  }
}

export const log = {
  error(slug, error, options) {
    console.error(error);
    emit("error", slug, error, options);
  },
  warn(slug, error, options) {
    console.warn(error);
    emit("warn", slug, error, options);
  },
  info(slug, message, options) {
    emit("info", slug, message, options);
  },
};
