# Local Development Logger

A centralized, color-coded logging utility for local React development. Logs appear in the browser's Developer Tools Console and are **disabled in production** (`import.meta.env.DEV` is false).

## Files

```
src/utils/logger/
├── logTypes.js   — LogLevel / LogEntry types + LOG_STYLES
├── logger.js     — Centralized logger implementation
└── index.js      — Barrel export
```

## Logging Levels

| Level | Purpose | Console color |
|-------|---------|---------------|
| DEBUG | Detailed debugging information | gray |
| INFO | Application events | blue |
| WARN | Unexpected but recoverable conditions | orange |
| ERROR | Exceptions and failures | red, bold |

## Basic Usage

```jsx
import { logger } from "@/utils/logger";

function MyComponent() {
  const handleAction = async () => {
    logger.info("Action started", null, "MyComponent");

    try {
      await doSomething();
      logger.info("Action completed", null, "MyComponent");
    } catch (error) {
      logger.error("Action failed", error, "MyComponent");
    }
  };

  return <button onClick={handleAction}>Run</button>;
}
```

## API Request Logging

Integrate into your existing fetch/axios client. Capture endpoint, method, status, duration, and failures:

```js
import { logger } from "@/utils/logger";

export async function apiRequest(url, options = {}) {
  const start = performance.now();

  logger.debug("API request started", {
    url,
    method: options.method || "GET",
  }, "API");

  try {
    const response = await fetch(url, options);

    logger.info("API response received", {
      url,
      status: response.status,
      duration: Math.round(performance.now() - start),
    }, "API");

    if (!response.ok) {
      logger.error("API request failed", {
        url,
        status: response.status,
      }, "API");
    }

    return response;
  } catch (error) {
    logger.error("API network error", {
      url,
      error,
    }, "API");
    throw error;
  }
}
```

## Error Boundary

Wrap component trees with `ErrorBoundary` to catch rendering failures:

```jsx
import ErrorBoundary from "@/components/ErrorBoundary";

<ErrorBoundary downloadLink={url} downloadName="file.pdf">
  <MyComponent />
</ErrorBoundary>
```

When a child throws, the boundary logs the error message, component stack, and error info via `logger.error` with module `"ErrorBoundary"`, then renders a fallback UI.

## Browser DevTools Workflow

1. Open the React app in development mode.
2. Press F12 → Console tab.
3. Look for color-coded entries like `[INFO] [MyComponent]`.
4. Filter by level (INFO, WARN, ERROR) or module name.
5. Enable **Preserve log** to keep messages across navigation.
6. Use the Network tab to correlate failed API requests.

## Local Development Standards

- Use this logger instead of scattered `console.log` statements.
- Use `DEBUG` for temporary diagnostics.
- Use `INFO` for important application events.
- Use `WARN` for recoverable issues.
- Use `ERROR` for failures.
- Include meaningful module names (e.g. `"DocumentUpload"`, `"API"`).
- Log relevant context, not entire application state.
- **Never** log secrets, access tokens, or sensitive document contents.
- Remove temporary debugging statements before merging changes.

## Collecting logs in a folder (like the backend)

By default, logs only appear in the browser Console. To persist them to files on the server — matching the backend's file-based logging pattern — enable server transport:

### 1. Set the env variable

Add to your frontend `.env` (or Vite env):

```env
VITE_LOG_TO_SERVER=true
```

### 2. Set LOG_DIR on the backend

The backend writes client log entries to rotating files when `LOG_DIR` is configured:

```bash
export LOG_DIR=/var/log/etex/frontend
```

This creates `frontend.log` and `frontend.audit.log` under `LOG_DIR` with rotation (20 MB max, 3 backups). Entries from `POST /api/client-logs` are written by the `frontend.client` logger.

### How it works

- The frontend logger POSTs each entry to `POST /api/client-logs` (fire-and-forget, rate-limited to 20/min).
- The backend validates, rate-limits (30/min per user), and writes the entry via `shared.logging` to the rotating file handler.
- Console output still works independently in dev mode.
- Transport failures are swallowed — logging never affects the UI.

### Notes

- The existing `src/lib/log.js` also sends error reports to `POST /api/client-logs`. Both loggers share the same endpoint and backend rate limit.
- Logs are silent in production builds unless `VITE_LOG_TO_SERVER=true` is explicitly set.
- Never log secrets, access tokens, or sensitive document contents — server transport sends entries over the network.
