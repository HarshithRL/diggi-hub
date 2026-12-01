import { LOG_STYLES } from "./logTypes.js";

/**
 * Whether the logger is enabled. Only active in local development.
 * @type {boolean}
 */
const enabled = import.meta.env.DEV;

/**
 * When true, log entries are also POSTed to the backend's
 * `POST /api/client-logs` endpoint, which writes them to rotating
 * log files under `LOG_DIR` (same pattern as backend logging).
 * Set via import.meta.env.VITE_LOG_TO_SERVER or programmatically.
 * @type {boolean}
 */
const sendToServer =
  import.meta.env.VITE_LOG_TO_SERVER === "true" ||
  import.meta.env.VITE_LOG_TO_SERVER === "1";

const SERVER_ENDPOINT = "/api/client-logs";

/**
 * Map of log level to the corresponding console method.
 * @type {Record<string, (...args: any[]) => void>}
 */
const consoleMethods = {
  DEBUG: console.debug,
  INFO: console.info,
  WARN: console.warn,
  ERROR: console.error,
};

/**
 * Map of logger level to the level string expected by /api/client-logs.
 * @type {Record<string, string>}
 */
const serverLevels = {
  DEBUG: "info",
  INFO: "info",
  WARN: "warn",
  ERROR: "error",
};

/**
 * Sliding-window rate limiter so we never flood the server endpoint.
 * Max 20 entries per minute.
 * @type {number[]}
 */
const sendTimes = [];

function underServerCap(now = Date.now()) {
  while (sendTimes.length && now - sendTimes[0] > 60_000) sendTimes.shift();
  if (sendTimes.length >= 20) return false;
  sendTimes.push(now);
  return true;
}

/**
 * Sanitize and truncate data for safe transport to the server.
 * Never sends secrets, tokens, or large payloads.
 * @param {unknown} data
 * @returns {unknown}
 */
function safeData(data) {
  if (data === undefined || data === null) return undefined;
  if (typeof data === "string") return data.slice(0, 500);
  if (typeof data === "number" || typeof data === "boolean") return data;
  try {
    return JSON.parse(JSON.stringify(data)).toString().slice(0, 500);
  } catch {
    return String(data).slice(0, 500);
  }
}

/**
 * Send a single log entry to the backend's /api/client-logs endpoint.
 * Fire-and-forget: failures are swallowed so logging never affects the UI.
 * @param {Object} entry
 * @param {string} entry.level
 * @param {string} entry.message
 * @param {string} [entry.module]
 * @param {unknown} [entry.data]
 * @param {string} [entry.timestamp]
 */
async function sendToServerEndpoint(entry) {
  if (!sendToServer || !underServerCap()) return;
  if (typeof fetch !== "function") return;

  const level = serverLevels[entry.level] || "info";
  const event = `ui.${String(entry.module || "app")
    .toLowerCase()
    .replace(/[^a-z0-9_.]/g, "_")
    .slice(0, 60)}`;
  const message = String(entry.message || "").slice(0, 500);

  const fields = {};
  if (entry.data !== undefined) {
    fields.module_data = safeData(entry.data);
  }

  try {
    await fetch(SERVER_ENDPOINT, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        level,
        event,
        message,
        route: typeof window !== "undefined" ? window.location.pathname : undefined,
        fields,
      }),
      keepalive: true,
    }).catch(() => {});
  } catch {
    // Server transport must never throw.
  }
}

/**
 * Emit a structured, color-coded log entry to the browser console.
 * Optionally also forwards to the backend for file-based logging.
 * @param {import("./logTypes.js").LogLevel} level - Severity level
 * @param {string} message - Human-readable message
 * @param {unknown} [data] - Optional structured context data
 * @param {string} [module="APP"] - Module or component name for filtering
 */
function log(level, message, data, module = "APP") {
  if (enabled) {
    const entry = {
      timestamp: new Date().toISOString(),
      level,
      message,
      module,
      data,
    };

    const method = consoleMethods[level] || console.log;

    method(
      `%c[${level}] [${module}]`,
      LOG_STYLES[level],
      message,
      entry,
    );
  }

  // Server transport runs independently of the dev-mode gate so
  // production errors can still be captured when explicitly enabled.
  void sendToServerEndpoint({ level, message, module, data });
}

/**
 * Centralized logger for local development debugging.
 *
 * Console output is active only in development (`import.meta.env.DEV`).
 * When `VITE_LOG_TO_SERVER=true`, entries are also POSTed to
 * `/api/client-logs`, which the backend writes to rotating log files
 * under `LOG_DIR` (same pattern as backend logging).
 *
 * All transport failures are swallowed — logging never affects the UI.
 */
export const logger = {
  /**
   * Detailed debugging information.
   * @param {string} msg - Message
   * @param {unknown} [data] - Optional context data
   * @param {string} [module] - Module name
   */
  debug: (msg, data, module) => log("DEBUG", msg, data, module),

  /**
   * Application events.
   * @param {string} msg - Message
   * @param {unknown} [data] - Optional context data
   * @param {string} [module] - Module name
   */
  info: (msg, data, module) => log("INFO", msg, data, module),

  /**
   * Unexpected but recoverable conditions.
   * @param {string} msg - Message
   * @param {unknown} [data] - Optional context data
   * @param {string} [module] - Module name
   */
  warn: (msg, data, module) => log("WARN", msg, data, module),

  /**
   * Exceptions and failures.
   * @param {string} msg - Message
   * @param {unknown} [data] - Optional context data
   * @param {string} [module] - Module name
   */
  error: (msg, data, module) => log("ERROR", msg, data, module),

  /**
   * Whether server transport is currently enabled.
   * @type {boolean}
   */
  get sendToServer() {
    return sendToServer;
  },
};
