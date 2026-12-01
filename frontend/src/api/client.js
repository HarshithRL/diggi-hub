import { log } from "../lib/log.js";
import { logger } from "../utils/logger/index.js";

const BASE = "/api";
const REQUEST_ID_HEADER = "X-Request-ID";

let lastRequestId = null;

export function getLastRequestId() {
  return lastRequestId;
}

function newRequestId() {
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
}

function referenceOf(res, requestId) {
  return res.headers.get(REQUEST_ID_HEADER) || requestId;
}

function failure(res, message, requestId, op) {
  const reference = referenceOf(res, requestId);
  lastRequestId = reference;
  const error = new Error(`${message} (Reference: ${reference})`);
  error.status = res.status;
  const level = res.status >= 500 ? "error" : "warn";
  log[level](`request_${res.status >= 500 ? "failed" : "rejected"}`, error, {
    requestId: reference,
    status: res.status,
    op,
  });
  return error;
}

export async function request(path, options = {}) {
  const requestId = newRequestId();
  const op = `${options.method || "GET"} ${path.split("?")[0]}`;
  const start = performance.now();

  logger.debug("API request started", { url: path, method: options.method || "GET" }, "API");

  let res;
  try {
    res = await fetch(BASE + path, {
      ...options,
      headers: { ...(options.headers || {}), [REQUEST_ID_HEADER]: requestId },
    });
  } catch (err) {
    lastRequestId = requestId;
    logger.error("API network error", { url: path, error: err }, "API");
    log.error("request_unreachable", err, { requestId, op });
    throw err;
  }

  const duration = Math.round(performance.now() - start);
  lastRequestId = referenceOf(res, requestId);

  logger.info("API response received", {
    url: path,
    status: res.status,
    duration,
  }, "API");

  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const message = body.error || `Request failed (${res.status}). Check that the Flask server is running on port 5000.`;
    logger.error("API request failed", { url: path, status: res.status }, "API");
    throw failure(res, message, requestId, op);
  }
  return res.json();
}

export function get(path) {
  return request(path);
}

export function put(path, body) {
  return request(path, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function post(path, body) {
  return request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function del(path) {
  return request(path, { method: "DELETE" });
}

export async function streamChat(moduleId, { message, conversationId, modelAlias, projectId, flow, file, files }, handlers, signal) {
  const requestId = newRequestId();
  const op = "POST /modules/chat/stream";
  let body;
  let headers = { [REQUEST_ID_HEADER]: requestId };
  const uploads = files || (file ? [file] : []);
  if (uploads.length) {
    body = new FormData();
    body.append("message", message || "");
    if (conversationId) body.append("conversation_id", conversationId);
    if (modelAlias) body.append("model_alias", modelAlias);
    if (projectId) body.append("project_id", projectId);
    if (flow) body.append("flow", flow);
    for (const upload of uploads) {
      body.append("file", upload, upload.name);
    }
  } else {
    headers = { ...headers, "Content-Type": "application/json" };
    body = JSON.stringify({
      message,
      conversation_id: conversationId,
      model_alias: modelAlias || undefined,
      project_id: projectId || undefined,
      flow: flow || undefined,
    });
  }
  let res;
  try {
    res = await fetch(`${BASE}/modules/${moduleId}/chat/stream`, {
      method: "POST",
      headers,
      body,
      signal,
    });
  } catch (err) {
    if (err?.name !== "AbortError") log.error("stream_unreachable", err, { requestId, op });
    throw err;
  }
  if (!res.ok || !res.body) {
    const errBody = await res.json().catch(() => ({}));
    const msg = errBody.error || "The server didn't return a reply. Check the Flask console for errors.";
    throw failure(res, msg, requestId, op);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    let read;
    try {
      read = await reader.read();
    } catch (err) {
      if (err?.name !== "AbortError") {
        log.error("stream_interrupted", err, { requestId: referenceOf(res, requestId), op });
      }
      throw err;
    }
    const { value, done } = read;
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const events = buffer.split("\n\n");
    buffer = events.pop();
    for (const raw of events) {
      if (!raw.trim() || raw.trimStart().startsWith(":")) continue;
      const ev = /^event: (.*)$/m.exec(raw)?.[1];
      const data = /^data: (.*)$/m.exec(raw)?.[1];
      if (!ev || !data) continue;
      const payload = JSON.parse(data);
      if (ev === "start") handlers.onStart?.(payload);
      else if (ev === "status") handlers.onStatus?.(payload.text);
      else if (ev === "token") {
        handlers.onToken?.(payload.text);
        await new Promise((resolve) => requestAnimationFrame(resolve));
      } else if (ev === "done") handlers.onDone?.(payload);
    }
  }
}
