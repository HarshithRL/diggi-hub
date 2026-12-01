/**
 * Logging levels supported by the centralized logger.
 * @typedef {"DEBUG" | "INFO" | "WARN" | "ERROR"} LogLevel
 */

/**
 * A single structured log entry emitted to the browser console.
 * @typedef {Object} LogEntry
 * @property {string} timestamp - ISO 8601 timestamp when the entry was created
 * @property {LogLevel} level - Severity level of the log entry
 * @property {string} message - Human-readable log message
 * @property {string} [module] - Optional module or component name for filtering
 * @property {unknown} [data] - Optional structured context data
 */

/**
 * Console styling for each log level.
 * @type {Record<LogLevel, string>}
 */
export const LOG_STYLES = {
  DEBUG: "color: gray",
  INFO: "color: blue",
  WARN: "color: orange",
  ERROR: "color: red; font-weight: bold",
};

/**
 * Transport configuration for the logger.
 * @typedef {Object} LoggerTransportConfig
 * @property {boolean} sendToServer - When true, entries are POSTed to
 *   `/api/client-logs` and written to rotating log files under `LOG_DIR`
 *   on the backend (same pattern as backend logging).
 *   Set via `VITE_LOG_TO_SERVER=true` in `.env` or Vite env.
 */

/**
 * Server transport is enabled when VITE_LOG_TO_SERVER is "true" or "1".
 * @type {boolean}
 */
export const SEND_TO_SERVER =
  import.meta.env.VITE_LOG_TO_SERVER === "true" ||
  import.meta.env.VITE_LOG_TO_SERVER === "1";
