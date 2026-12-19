/** Shared `/` slash commands and `@` mention helpers for dock + full-page composers. */

export const SLASH_COMMANDS = [
  { id: "help", label: "/help", description: "Show composer shortcuts", kind: "slash" },
  { id: "clear", label: "/clear", description: "Clear the draft", kind: "slash" },
  { id: "new", label: "/new", description: "Start a new chat", kind: "slash" },
  { id: "model", label: "/model", description: "Open the model picker", kind: "slash" },
  { id: "stop", label: "/stop", description: "Stop the current reply", kind: "slash" },
];

export const MENTION_DEFS = [
  { id: "page", label: "@page", description: "Current page", kind: "mention" },
  { id: "plant", label: "@plant", description: "Current plant", kind: "mention" },
  { id: "scope", label: "@scope", description: "Current scope", kind: "mention" },
  { id: "model", label: "@model", description: "Selected model", kind: "mention" },
];

const HELP_TEXT =
  "Commands: /help /clear /new /model /stop · Mentions: @page @plant @scope @model · Enter sends · Shift+Enter newline";

/**
 * Token under the caret that starts with `/` or `@`.
 * @returns {{ kind: "slash"|"mention", query: string, start: number, end: number } | null}
 */
export function activeCommandToken(text, caret) {
  const value = String(text || "");
  const pos = Math.max(0, Math.min(caret ?? value.length, value.length));
  const before = value.slice(0, pos);
  const match = /(^|[\s\n])([/@][^\s]*)$/.exec(before);
  if (!match) return null;
  const raw = match[2];
  const start = before.length - raw.length;
  const kind = raw.startsWith("/") ? "slash" : "mention";
  return { kind, query: raw.slice(1).toLowerCase(), start, end: pos };
}

export function filterCommandItems(token, mentionContext = {}) {
  if (!token) return [];
  const q = token.query || "";
  if (token.kind === "slash") {
    return SLASH_COMMANDS.filter(
      (c) => !q || c.id.startsWith(q) || c.label.slice(1).startsWith(q),
    );
  }
  return MENTION_DEFS.filter((m) => {
    if (q && !m.id.startsWith(q) && !m.label.slice(1).startsWith(q)) return false;
    if (m.id === "plant" && !mentionContext.plant) return false;
    return true;
  }).map((m) => ({
    ...m,
    insert: mentionInsert(m.id, mentionContext),
  }));
}

export function mentionInsert(id, ctx = {}) {
  if (id === "page") return `@page:${ctx.pageId || ctx.pageLabel || "current"}`;
  if (id === "plant") return `@plant:${ctx.plant || "none"}`;
  if (id === "scope") return `@scope:${ctx.scope || "page"}`;
  if (id === "model") return `@model:${ctx.model || "default"}`;
  return `@${id}`;
}

/** Replace the active token with `insert` and return { value, caret }. */
export function applyCommandInsert(text, token, insert) {
  const value = String(text || "");
  const next = value.slice(0, token.start) + insert + " " + value.slice(token.end);
  const caret = token.start + insert.length + 1;
  return { value: next, caret };
}

/** Parse @tokens from a message into mentions[]; leave readable text. */
export function extractMentions(message) {
  const mentions = [];
  const text = String(message || "").replace(/@(page|plant|scope|model):([^\s]+)/g, (_, key, val) => {
    mentions.push({ type: key, value: val });
    return `@${key}`;
  });
  return { text: text.replace(/\s+/g, " ").trim(), mentions };
}

export function isSlashOnlyMessage(message) {
  const t = String(message || "").trim();
  return /^\/(help|clear|new|model|stop)(\s|$)/i.test(t);
}

export function parseSlashCommand(message) {
  const t = String(message || "").trim();
  const m = /^\/(help|clear|new|model|stop)(?:\s+(.*))?$/i.exec(t);
  if (!m) return null;
  return { id: m[1].toLowerCase(), arg: (m[2] || "").trim() };
}

export function helpText() {
  return HELP_TEXT;
}
