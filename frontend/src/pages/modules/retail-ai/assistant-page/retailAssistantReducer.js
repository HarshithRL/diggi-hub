// Pure reducer for Retail AI's standalone full-page <AssistantChat>.
// Mirrors Aladdin V2's assistantReducer while adding SQL query + call-brief doc artifacts
// and seamless handoff (`import-dock`) from the floating Diggibyte Assistant dock.

import { CUSTOMERS, INITIAL_RUNS, buildProposals } from "../data.js";
import { buildAnswer } from "../assistant/assistantModel.js";

export const NEW_CHAT_ID = "new";
export const RECENT_GROUPS = ["Today", "Yesterday", "Previous 7 days", "Older"];
export const DEFAULT_VERSION = { cur: 1, total: 1 };

export const NEW_CHAT_SUGGESTIONS = [
  "Who should I chase first?",
  "Explain the alert threshold",
  "Which plant drives service-hit accounts?",
  "Summarise pending proposals",
];

export const MOCK_MODELS = [
  { id: "retail-rag", label: "Retention Agent (mock)", kind: "alias", family: "retail", isDefault: true },
  { id: "claude-sonnet-4-6", label: "Claude Sonnet 4.6", kind: "model", family: "claude" },
  { id: "claude-haiku-4-5", label: "Claude Haiku 4.5", kind: "model", family: "claude" },
];

export const COMPOSER_DEFAULTS = {
  placeholder: "Ask about churn risk, segments, playbooks, or draft a call brief",
  scope: "Live Diggibyte Assistant",
  disclaimer: "Check figures against Retail AI before you share them. Drafts are never sent automatically.",
};

export function groupForTimestamp(isoOrMs, nowMs = Date.now()) {
  if (!isoOrMs) return "Today";
  const ts = typeof isoOrMs === "number" ? isoOrMs : Date.parse(isoOrMs);
  if (!Number.isFinite(ts)) return "Today";
  const startOfDay = (ms) => {
    const d = new Date(ms);
    return new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  };
  const diffDays = Math.round((startOfDay(nowMs) - startOfDay(ts)) / 86400000);
  if (diffDays <= 0) return "Today";
  if (diffDays === 1) return "Yesterday";
  if (diffDays <= 7) return "Previous 7 days";
  return "Older";
}

export function normalizeModelsPayload(payload) {
  const models = (payload?.models || []).map((m) => ({
    id: m.id,
    label: m.label || m.id,
    kind: "model",
    family: m.family || "other",
    description: m.description || "",
    aliases: m.aliases || [],
    isDefault: Boolean(m.is_default),
  }));
  const aliases = (payload?.aliases || []).map((a) => ({
    id: a.id,
    label: a.label || a.id,
    kind: "alias",
    family: a.family || "other",
    description: a.description || "",
    target: a.target,
    isDefault: a.id === (payload?.default || "default"),
  }));
  const combined = [...models, ...aliases];
  const defaultId = payload?.default || models.find((m) => m.isDefault)?.id || combined[0]?.id || "default";
  return { models: combined, defaultModelId: defaultId };
}

export function turnsFromMessages(messages) {
  const turns = [];
  const artifacts = {};
  let pendingAsk = null;
  let pendingIdx = 0;

  for (const m of messages || []) {
    if (m.role === "user") {
      pendingAsk = m.text || "";
      pendingIdx += 1;
      continue;
    }
    if (m.role !== "assistant") continue;
    const turnId = m.id || `turn-${pendingIdx}`;
    const { map, ids } = artifactsForTurnData(turnId, {
      table: m.table,
      sql: m.sql,
      draft: m.draft,
      sources: m.sources,
      meta: m.meta,
    });
    Object.assign(artifacts, map);
    const persistedIds = [];
    for (const art of m.artifacts || []) {
      if (!art || !art.id) continue;
      artifacts[art.id] = {
        id: art.id,
        kind: art.kind,
        kindLabel: art.kindLabel || art.kind,
        title: art.title || art.kind,
        data: art.data || {},
      };
      persistedIds.push(art.id);
    }
    turns.push({
      id: turnId,
      ask: pendingAsk ?? "",
      running: false,
      openByDefault: false,
      thoughtSeconds: m.thoughtSeconds ?? null,
      steps: (m.steps || []).map((s, idx) => ({
        id: s.id || `s-${idx}`,
        title: s.label || s.title || "Step",
        detail: "",
        live: s.done === false,
      })),
      text: m.text || "",
      paragraphs: splitParagraphs(m.text),
      artifactIds: [...ids, ...persistedIds],
      error: m.error || null,
      model: m.model || null,
    });
    pendingAsk = null;
  }
  return { turns, artifacts };
}

export function splitParagraphs(text) {
  const raw = String(text || "").trim();
  if (!raw) return [];
  return raw
    .split(/\n{2,}/)
    .map((p) => p.trim())
    .filter(Boolean);
}

function formatTableText(table) {
  const head = (table?.head || []).join("\t");
  const rows = (table?.rows || []).map((r) => r.join("\t"));
  return [head, ...rows].filter(Boolean).join("\n");
}

export function tableToArtifact(turnId, table) {
  if (!table || !Array.isArray(table.head)) return null;
  return {
    id: `${turnId}-table`,
    kind: "table",
    kindLabel: "Table",
    title: "Ranked accounts",
    data: {
      columns: table.head,
      rows: table.rows || [],
      totalRow: false,
      text: formatTableText(table),
    },
  };
}

export function sqlToArtifact(turnId, sql) {
  if (!sql) return null;
  return {
    id: `${turnId}-sql`,
    kind: "query",
    kindLabel: "SQL",
    title: "Generated SQL",
    data: {
      sql,
      note: "Executed against northvale_demo (synthetic Databricks Unity Catalog).",
      text: sql,
    },
  };
}

export function draftToArtifact(turnId, draft) {
  if (!draft) return null;
  const lines = String(draft)
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean);
  return {
    id: `${turnId}-draft`,
    kind: "doc",
    kindLabel: "Document",
    title: "Draft call brief",
    data: {
      heading: "Draft call brief (Agent C)",
      meta: "Draft only · nothing is sent without human approval",
      warning: "Do not mention the churn probability score to the customer.",
      blocks: [{ ul: lines }],
      text: draft,
    },
  };
}

export function sourcesToArtifact(turnId, sources, meta) {
  if ((!Array.isArray(sources) || sources.length === 0) && !meta) return null;
  const lines = (sources || []).map((s) => (s.to ? `**${s.label}** (${s.to})` : `**${s.label}**`));
  if (meta) lines.push(`Tables: ${meta}`);
  return {
    id: `${turnId}-sources`,
    kind: "doc",
    kindLabel: "Document",
    title: "Sources",
    data: {
      heading: "Sources & lineage",
      blocks: [{ ul: lines }],
      text: lines.join("\n"),
    },
  };
}

function artifactsForTurnData(turnId, { table, sql, draft, sources, meta }) {
  const list = [
    tableToArtifact(turnId, table),
    sqlToArtifact(turnId, sql),
    draftToArtifact(turnId, draft),
    sourcesToArtifact(turnId, sources, meta),
  ].filter(Boolean);
  const map = {};
  const ids = [];
  for (const a of list) {
    map[a.id] = a;
    ids.push(a.id);
  }
  return { map, ids };
}

export function turnsFromDockMessages(messages) {
  const turns = [];
  const artifacts = {};
  let pendingAsk = "";
  let idx = 0;

  for (const m of messages || []) {
    if (m.role === "user") {
      pendingAsk = m.text || "";
      continue;
    }
    if (m.role !== "assistant") continue;
    idx += 1;
    const turnId = m.id || `dock-${idx}`;
    const { map, ids } = artifactsForTurnData(turnId, {
      table: m.table,
      sql: m.sql,
      draft: m.draft,
      sources: m.sources,
      meta: m.meta,
    });
    Object.assign(artifacts, map);
    turns.push({
      id: turnId,
      ask: m.prompt || pendingAsk,
      running: false,
      openByDefault: false,
      thoughtSeconds: m.thoughtSeconds ?? 0.9,
      steps: (m.steps || []).map((s, sIdx) => ({
        id: s.id || `s-${sIdx}`,
        title: s.label || s.title || "Step",
        detail: "",
        live: false,
      })),
      text: m.text || "",
      paragraphs: splitParagraphs(m.text),
      artifactIds: ids,
      error: null,
      model: MOCK_MODELS[0].label,
    });
    pendingAsk = "";
  }
  return { turns, artifacts };
}

function buildSeedState() {
  const ctx = {
    customers: CUSTOMERS,
    scopedCustomers: CUSTOMERS,
    activeCustomer: CUSTOMERS[0],
    thr: 0.3,
    proposals: buildProposals(CUSTOMERS, 14),
    runs: INITIAL_RUNS,
  };

  const now = Date.now();
  const ans1 = buildAnswer("Who should I chase first?", ctx);
  const t1 = "seed-t1";
  const a1 = artifactsForTurnData(t1, ans1);

  const ans2 = buildAnswer("Which plant drives service-hit accounts?", ctx);
  const t2 = "seed-t2";
  const a2 = artifactsForTurnData(t2, ans2);

  return {
    sidePref: null,
    chats: {
      "seed-priority": {
        id: "seed-priority",
        title: "Top retention priorities",
        updatedAt: new Date(now - 3600 * 1000).toISOString(),
        group: "Today",
      },
      "seed-plants": {
        id: "seed-plants",
        title: "Service-hit accounts by plant",
        updatedAt: new Date(now - 26 * 3600 * 1000).toISOString(),
        group: "Yesterday",
      },
    },
    threads: {
      "seed-priority": [
        {
          id: t1,
          ask: "Who should I chase first?",
          running: false,
          openByDefault: false,
          thoughtSeconds: 0.9,
          steps: ans1.steps.map((s, i) => ({ id: `s-${i}`, title: s, detail: "", live: false })),
          text: ans1.text,
          paragraphs: splitParagraphs(ans1.text),
          artifactIds: a1.ids,
          error: null,
          model: MOCK_MODELS[0].label,
        },
      ],
      "seed-plants": [
        {
          id: t2,
          ask: "Which plant drives service-hit accounts?",
          running: false,
          openByDefault: false,
          thoughtSeconds: 0.8,
          steps: ans2.steps.map((s, i) => ({ id: `s-${i}`, title: s, detail: "", live: false })),
          text: ans2.text,
          paragraphs: splitParagraphs(ans2.text),
          artifactIds: a2.ids,
          error: null,
          model: MOCK_MODELS[0].label,
        },
      ],
    },
    artifactsByChat: {
      "seed-priority": a1.map,
      "seed-plants": a2.map,
    },
    followupsByChat: {
      "seed-priority": ans1.followUps || [],
      "seed-plants": ans2.followUps || [],
    },
    loadedChats: { "seed-priority": true, "seed-plants": true },
    ui: {},
    running: null,
    pendingInterrupt: null,
    resumeBusy: false,
    copiedTurnId: null,
    artifactCopied: false,
    artifactLinkCopied: false,
    query: "",
    projects: [],
    chatProjects: {},
    openProjects: {},
    artifactId: null,
    artifactsOpen: false,
    artifactView: "table",
    menuOpen: false,
    modelMenuOpen: false,
    models: MOCK_MODELS,
    defaultModelId: MOCK_MODELS[0].id,
    selectedModelId: MOCK_MODELS[0].id,
    modelsError: null,
    conversationsError: null,
  };
}

export function createLiveInitialState({ selectedModelId = "default" } = {}) {
  return {
    sidePref: null,
    chats: {},
    threads: {},
    artifactsByChat: {},
    followupsByChat: {},
    loadedChats: {},
    ui: {},
    running: null,
    pendingInterrupt: null,
    resumeBusy: false,
    copiedTurnId: null,
    artifactCopied: false,
    artifactLinkCopied: false,
    query: "",
    projects: [],
    chatProjects: {},
    openProjects: {},
    artifactId: null,
    artifactsOpen: false,
    artifactView: "table",
    menuOpen: false,
    modelMenuOpen: false,
    models: [],
    defaultModelId: "default",
    selectedModelId: selectedModelId || "default",
    modelsError: null,
    conversationsError: null,
  };
}

export function createInitialState({ mock = false, selectedModelId } = {}) {
  if (mock) return buildSeedState();
  return createLiveInitialState({ selectedModelId });
}

export function findTurn(state, turnId) {
  for (const turns of Object.values(state.threads)) {
    const turn = turns.find((t) => t.id === turnId);
    if (turn) return turn;
  }
  return null;
}

function setUi(state, turnId, patch) {
  return { ...state, ui: { ...state.ui, [turnId]: { ...state.ui[turnId], ...patch } } };
}

function patchTurn(state, chatId, turnId, updater) {
  const list = state.threads[chatId];
  if (!list) return state;
  return {
    ...state,
    threads: {
      ...state.threads,
      [chatId]: list.map((t) => (t.id === turnId ? updater(t) : t)),
    },
  };
}

function addArtifact(state, chatId, turnId, artifact) {
  if (!artifact) return state;
  const chatArts = { ...(state.artifactsByChat[chatId] || {}), [artifact.id]: artifact };
  const next = patchTurn(state, chatId, turnId, (t) => ({
    ...t,
    artifactIds: t.artifactIds.includes(artifact.id) ? t.artifactIds : [...t.artifactIds, artifact.id],
  }));
  const shouldOpen = ["dashboard", "slides", "doc", "worksheet"].includes(artifact.kind);
  return {
    ...next,
    artifactsByChat: { ...next.artifactsByChat, [chatId]: chatArts },
    artifactId: shouldOpen ? artifact.id : (next.artifactId || artifact.id),
    artifactsOpen: shouldOpen ? true : next.artifactsOpen,
    sidePref: shouldOpen && typeof window !== "undefined" && window.innerWidth < 1620 ? "closed" : next.sidePref,
  };
}

export function retailAssistantReducer(state, action) {
  switch (action.type) {
    case "search":
      return { ...state, query: action.query };

    case "sidebar-pref":
      return state.sidePref === action.value ? state : { ...state, sidePref: action.value };

    case "new-chat":
      return {
        ...state,
        menuOpen: false,
        modelMenuOpen: false,
        artifactId: null,
        artifactCopied: false,
        artifactLinkCopied: false,
      };

    case "reset-transient": {
      const keepRun = state.running && state.running.chatId === action.chatId;
      return {
        ...state,
        running: keepRun ? state.running : null,
        menuOpen: false,
        modelMenuOpen: false,
        artifactId: null,
        artifactCopied: false,
        artifactLinkCopied: false,
        copiedTurnId: null,
      };
    }

    case "toggle-model-menu":
      return { ...state, modelMenuOpen: !state.modelMenuOpen, menuOpen: false };

    case "pick-model":
      return { ...state, selectedModelId: action.modelId, modelMenuOpen: false };

    case "models-loaded": {
      const { models, defaultModelId } = normalizeModelsPayload(action.payload);
      const validIds = new Set(models.map((m) => m.id));
      const selectedModelId = validIds.has(state.selectedModelId) ? state.selectedModelId : defaultModelId;
      return { ...state, models, defaultModelId, selectedModelId, modelsError: null };
    }

    case "models-error":
      return { ...state, modelsError: action.error || "Couldn't load models." };

    case "conversations-loaded": {
      const nextChats = { ...state.chats };
      const nowMs = action.nowMs ?? Date.now();
      for (const c of action.conversations || []) {
        nextChats[c.id] = {
          id: c.id,
          title: c.title || "Untitled chat",
          updatedAt: c.updated_at || null,
          group: groupForTimestamp(c.updated_at, nowMs),
        };
      }
      return { ...state, chats: nextChats, conversationsError: null };
    }

    case "conversations-error":
      return { ...state, conversationsError: action.error || "Couldn't load conversations." };

    case "conversation-loaded": {
      const { id, title, updated_at: updatedAt, messages } = action.conversation;
      const { turns, artifacts } = turnsFromMessages(messages);
      const nowMs = action.nowMs ?? Date.now();
      return {
        ...state,
        chats: {
          ...state.chats,
          [id]: {
            id,
            title: title || state.chats[id]?.title || "Untitled chat",
            updatedAt: updatedAt || state.chats[id]?.updatedAt || null,
            group: groupForTimestamp(updatedAt || state.chats[id]?.updatedAt, nowMs),
          },
        },
        threads: { ...state.threads, [id]: turns },
        artifactsByChat: { ...state.artifactsByChat, [id]: artifacts },
        loadedChats: { ...state.loadedChats, [id]: true },
      };
    }

    case "import-dock": {
      const { chatId, messages, followUps = [] } = action;
      const { turns, artifacts } = turnsFromDockMessages(messages);
      if (turns.length === 0) return state;
      const firstAsk = turns[0].ask || "Retention chat";
      const title = firstAsk.length > 48 ? `${firstAsk.slice(0, 48)}…` : firstAsk;
      const firstArtId = Object.keys(artifacts)[0] || null;
      return {
        ...state,
        chats: {
          ...state.chats,
          [chatId]: {
            id: chatId,
            title,
            updatedAt: new Date().toISOString(),
            group: "Today",
          },
        },
        threads: { ...state.threads, [chatId]: turns },
        artifactsByChat: { ...state.artifactsByChat, [chatId]: artifacts },
        followupsByChat: { ...state.followupsByChat, [chatId]: followUps },
        artifactId: firstArtId,
        artifactsOpen: Boolean(firstArtId),
      };
    }

    case "local-note": {
      const text = String(action.text || "").trim();
      if (!text || !action.chatId) return state;
      const turnId = action.turnId || `note_${Date.now().toString(36)}`;
      const turn = {
        id: turnId,
        ask: "",
        running: false,
        openByDefault: false,
        thoughtSeconds: null,
        steps: [],
        text,
        paragraphs: [text],
        artifactIds: [],
        error: null,
        model: null,
        local: true,
      };
      return {
        ...state,
        threads: {
          ...state.threads,
          [action.chatId]: [...(state.threads[action.chatId] || []), turn],
        },
      };
    }

    case "send-start": {
      const text = String(action.text || "").trim();
      if (!text) return state;
      const { chatId, turnId } = action;
      const modelLabel =
        state.models.find((m) => m.id === state.selectedModelId)?.label || state.selectedModelId;
      const turn = {
        id: turnId,
        ask: text,
        running: true,
        openByDefault: true,
        thoughtSeconds: null,
        steps: [],
        text: "",
        paragraphs: [],
        artifactIds: [],
        error: null,
        model: modelLabel,
      };
      const existing = state.chats[chatId];
      const chatMeta = existing || {
        id: chatId,
        title: text.length > 48 ? `${text.slice(0, 48)}…` : text,
        updatedAt: new Date().toISOString(),
        group: "Today",
      };
      return {
        ...state,
        chats: { ...state.chats, [chatId]: { ...chatMeta, updatedAt: new Date().toISOString() } },
        threads: { ...state.threads, [chatId]: [...(state.threads[chatId] || []), turn] },
        ui: { ...state.ui, [turnId]: { thoughtOpen: true } },
        running: { turnId, chatId },
        modelMenuOpen: false,
      };
    }

    case "retry-start": {
      const { chatId, turnId } = action;
      const turn = findTurn(state, turnId);
      if (!turn) return state;
      const modelLabel =
        state.models.find((m) => m.id === (action.modelId || state.selectedModelId))?.label ||
        action.modelId ||
        state.selectedModelId;
      const next = patchTurn(state, chatId, turnId, (t) => ({
        ...t,
        running: true,
        thoughtSeconds: null,
        steps: [],
        text: "",
        paragraphs: [],
        artifactIds: [],
        error: null,
        model: modelLabel || t.model,
      }));
      return {
        ...setUi(next, turnId, { feedback: null, reason: null, thoughtOpen: true }),
        running: { turnId, chatId },
      };
    }

    case "stream-started": {
      const { tempChatId, conversationId, turnId } = action;
      if (!conversationId || tempChatId === conversationId) return state;
      const chats = { ...state.chats };
      const pendingMeta = chats[tempChatId];
      delete chats[tempChatId];
      chats[conversationId] = {
        ...(pendingMeta || {}),
        ...(chats[conversationId] || {}),
        id: conversationId,
        group: "Today",
      };

      const threads = { ...state.threads };
      threads[conversationId] = threads[tempChatId] || threads[conversationId] || [];
      delete threads[tempChatId];

      const artifactsByChat = { ...state.artifactsByChat };
      if (artifactsByChat[tempChatId]) {
        artifactsByChat[conversationId] = {
          ...(artifactsByChat[conversationId] || {}),
          ...artifactsByChat[tempChatId],
        };
        delete artifactsByChat[tempChatId];
      }

      const followupsByChat = { ...state.followupsByChat };
      if (followupsByChat[tempChatId]) {
        followupsByChat[conversationId] = followupsByChat[tempChatId];
        delete followupsByChat[tempChatId];
      }

      const loadedChats = { ...state.loadedChats, [conversationId]: true };
      delete loadedChats[tempChatId];

      return {
        ...state,
        chats,
        threads,
        artifactsByChat,
        followupsByChat,
        loadedChats,
        running: state.running?.turnId === turnId ? { turnId, chatId: conversationId } : state.running,
      };
    }

    case "stream-event": {
      const { chatId, turnId, event } = action;
      const e = event || {};
      switch (e.type) {
        case "step":
          return patchTurn(state, chatId, turnId, (t) => ({
            ...t,
            steps: [
              ...t.steps.map((s) => ({ ...s, live: false })),
              { id: e.id || `s-${t.steps.length}`, title: e.label, detail: "", live: true },
            ],
          }));
        case "step-done":
          return patchTurn(state, chatId, turnId, (t) => ({
            ...t,
            steps: t.steps.map((s) => (s.id === e.id ? { ...s, live: false } : s)),
          }));
        case "thought-done": {
          const next = patchTurn(state, chatId, turnId, (t) => ({
            ...t,
            thoughtSeconds: e.seconds ?? t.thoughtSeconds,
            steps: t.steps.map((s) => ({ ...s, live: false })),
          }));
          return setUi(next, turnId, { thoughtOpen: false });
        }
        case "token":
          return patchTurn(state, chatId, turnId, (t) => {
            const text = (t.text || "") + (e.text || "");
            return { ...t, text, paragraphs: splitParagraphs(text) };
          });
        case "artifact": {
          const art = e.id
            ? {
                id: e.id,
                kind: e.kind,
                kindLabel: e.kindLabel || e.kind,
                title: e.title || e.kind,
                data: e.data || {},
              }
            : null;
          return art ? addArtifact(state, chatId, turnId, art) : state;
        }
        case "table":
          return addArtifact(state, chatId, turnId, tableToArtifact(turnId, e.table));
        case "sql":
          return addArtifact(state, chatId, turnId, sqlToArtifact(turnId, e.sql));
        case "draft":
          return addArtifact(state, chatId, turnId, draftToArtifact(turnId, e.draft));
        case "sources":
          return addArtifact(state, chatId, turnId, sourcesToArtifact(turnId, e.items, e.meta));
        case "followups":
          return {
            ...state,
            followupsByChat: { ...state.followupsByChat, [chatId]: Array.isArray(e.items) ? e.items : [] },
          };
        case "interrupt": {
          const next = patchTurn(state, chatId, turnId, (t) => ({
            ...t,
            running: false,
            steps: t.steps.map((s) => ({ ...s, live: false })),
          }));
          return {
            ...setUi(next, turnId, { thoughtOpen: false }),
            running: null,
            pendingInterrupt: {
              chatId,
              turnId,
              conversation_id: e.conversation_id,
              id: e.id,
              action_requests: e.action_requests || [],
              review_configs: e.review_configs || [],
            },
          };
        }
        case "done": {
          const next = patchTurn(state, chatId, turnId, (t) => ({
            ...t,
            running: false,
            steps: t.steps.map((s) => ({ ...s, live: false })),
          }));
          return {
            ...next,
            running: state.running?.turnId === turnId ? null : state.running,
            pendingInterrupt: null,
          };
        }
        case "error": {
          const next = patchTurn(state, chatId, turnId, (t) => ({
            ...t,
            running: false,
            error: e.message || "Something went wrong.",
            steps: t.steps.map((s) => ({ ...s, live: false })),
          }));
          return {
            ...setUi(next, turnId, { thoughtOpen: false }),
            running: state.running?.turnId === turnId ? null : state.running,
            pendingInterrupt: null,
          };
        }
        default:
          return state;
      }
    }

    case "clear-interrupt":
      return { ...state, pendingInterrupt: null };

    case "resume-start": {
      const { chatId, turnId } = action;
      const next = patchTurn(state, chatId, turnId, (t) => ({
        ...t,
        running: true,
        error: null,
      }));
      return {
        ...next,
        running: { turnId, chatId },
        pendingInterrupt: null,
        resumeBusy: true,
      };
    }

    case "resume-done":
      return { ...state, resumeBusy: false };

    case "stream-stop": {
      const next = patchTurn(state, action.chatId, action.turnId, (t) => ({
        ...t,
        running: false,
        steps: t.steps.map((s) => ({ ...s, live: false })),
      }));
      return { ...next, running: state.running?.turnId === action.turnId ? null : state.running };
    }

    case "toggle-thought": {
      const turn = findTurn(state, action.turnId);
      if (!turn) return state;
      const current = state.ui[action.turnId]?.thoughtOpen ?? turn.openByDefault;
      return setUi(state, action.turnId, { thoughtOpen: !current });
    }

    case "feedback": {
      const current = state.ui[action.turnId]?.feedback ?? null;
      const next = current === action.value ? null : action.value;
      return setUi(state, action.turnId, { feedback: next, reason: null });
    }

    case "reason":
      return setUi(state, action.turnId, { reason: action.reason });

    case "copy-turn":
      return { ...state, copiedTurnId: action.turnId };

    case "copy-turn-clear":
      return state.copiedTurnId === null ? state : { ...state, copiedTurnId: null };

    case "select-artifact":
      return {
        ...state,
        artifactId: action.artifactId,
        artifactsOpen: true,
        artifactCopied: false,
        artifactLinkCopied: false,
      };

    case "toggle-artifacts":
      return { ...state, artifactsOpen: !state.artifactsOpen };

    case "artifact-view":
      return { ...state, artifactView: action.view };

    case "copy-artifact":
      return { ...state, artifactCopied: true, artifactLinkCopied: false };

    case "copy-artifact-clear":
      return state.artifactCopied ? { ...state, artifactCopied: false } : state;

    case "copy-artifact-link":
      return { ...state, artifactLinkCopied: true, artifactCopied: false };

    case "copy-artifact-link-clear":
      return state.artifactLinkCopied ? { ...state, artifactLinkCopied: false } : state;

    default:
      return state;
  }
}
