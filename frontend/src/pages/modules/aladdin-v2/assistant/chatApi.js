// Network side of the cost assistant: streams one reply from the agent (through Flask) as
// Server-Sent Events, and loads a stored conversation. Events come out in the dock's contract:
// start, step, step-done, thought-done, token, table, sources, followups, done, error.

const STREAM_URL = "/api/modules/aladdin-v2/chat/stream";
const CONVERSATION_URL = "/api/conversations/";
// Above this size the page's visible figures are left out; ids and UI state are always sent.
const MAX_SNAPSHOT_BYTES = 3584;

/** Parses one SSE block into { event, data }. Comment lines (":") are skipped; null if there is no data. */
export function parseSseBlock(raw) {
  let event = "message";
  const data = [];
  for (const line of String(raw).split("\n")) {
    if (!line || line.startsWith(":")) continue;
    const colon = line.indexOf(":");
    const field = colon === -1 ? line : line.slice(0, colon);
    let value = colon === -1 ? "" : line.slice(colon + 1);
    if (value.startsWith(" ")) value = value.slice(1);
    if (field === "event") event = value;
    else if (field === "data") data.push(value);
  }
  return data.length ? { event, data: data.join("\n") } : null;
}

/** The page snapshot sent with each message. `visible` is dropped when the JSON is over 3.5 KB. */
export function buildSnapshot({ page, path, title, plant, fallbackId }) {
  const snap = {
    module_id: "aladdin-v2",
    page_id: page?.page_id || fallbackId || null,
    path,
    title,
    plant,
    ui: page?.ui || {},
  };
  if (page?.visible !== undefined) {
    const full = { ...snap, visible: page.visible };
    if (new TextEncoder().encode(JSON.stringify(full)).length <= MAX_SNAPSHOT_BYTES) return full;
  }
  return snap;
}

/**
 * Streams one assistant reply. `emit` receives `{type, ...data}` for each event and exactly one
 * final `done` or `error`. Returns `cancel()`, which aborts the request and silences `emit`.
 */
export function streamAssistant({ message, conversationId, page }, emit, { fetchImpl = globalThis.fetch } = {}) {
  const controller = new AbortController();
  let finished = false;

  function out(event) {
    if (finished || controller.signal.aborted) return;
    if (event.type === "done" || event.type === "error") finished = true;
    emit(event);
  }

  function dispatch(raw) {
    const block = parseSseBlock(raw);
    if (!block) return;
    let data;
    try {
      data = block.data ? JSON.parse(block.data) : {};
    } catch {
      return; // A malformed block is skipped; the missing `done` still surfaces as an error.
    }
    out({ ...(data && typeof data === "object" ? data : {}), type: block.event });
  }

  (async () => {
    let res;
    try {
      res = await fetchImpl(STREAM_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
        body: JSON.stringify({ message, conversation_id: conversationId || undefined, page }),
        signal: controller.signal,
      });
    } catch {
      out({ type: "error", message: "Couldn't reach the assistant. Check your connection and try again." });
      return;
    }
    if (!res.ok || !res.body) {
      const body = await res.json().catch(() => ({}));
      out({ type: "error", message: body.error || `The assistant didn't answer (HTTP ${res.status}).` });
      return;
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    try {
      while (!finished) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true }).replace(/\r\n?/g, "\n");
        const blocks = buffer.split("\n\n");
        buffer = blocks.pop();
        blocks.forEach(dispatch);
      }
      buffer += decoder.decode();
      if (buffer.trim()) dispatch(buffer);
    } catch {
      // Falls through to the "stopped" error below unless the reader was aborted.
    } finally {
      if (finished) reader.cancel().catch(() => {});
    }
    out({ type: "error", message: "The reply stopped before it finished. Try again." });
  })();

  return () => controller.abort();
}

/** Loads a stored conversation: `{id, title, messages}` with messages already in the dock shape. */
export async function loadConversation(id, { fetchImpl = globalThis.fetch } = {}) {
  const res = await fetchImpl(CONVERSATION_URL + encodeURIComponent(id), { headers: { Accept: "application/json" } });
  if (!res.ok) {
    const error = new Error(`Couldn't load the conversation (HTTP ${res.status}).`);
    error.status = res.status;
    throw error;
  }
  return res.json();
}
