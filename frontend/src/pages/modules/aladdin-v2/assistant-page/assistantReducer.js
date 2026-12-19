// Pure state for the Aladdin V2 full-page Assistant backed by agent_server.

export const NEW_CHAT_ID = "new";
export const RECENT_GROUPS = ["Today", "Yesterday", "Previous 7 days", "Older"];
export const DEFAULT_VERSION = { cur: 1, total: 1 };

export const NEW_CHAT_SUGGESTIONS = [];

export const COMPOSER_DEFAULTS = {
  placeholder: "Ask about costs, downtime or scrap",
  scope: "Live assistant",
  disclaimer: "Check figures against the live cockpit before you share them.",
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
    title: "Data table",
    data: {
      columns: table.head,
      rows: table.rows || [],
      totalRow: false,
      text: formatTableText(table),
    },
  };
}

export function sourcesToArtifact(turnId, sources) {
  if (!Array.isArray(sources) || sources.length === 0) return null;
  const lines = sources.map((s) => (s.to ? `**${s.label}** (${s.to})` : `**${s.label}**`));
  return {
    id: `${turnId}-sources`,
    kind: "doc",
    kindLabel: "Document",
    title: "Sources",
    data: {
      heading: "Sources",
      blocks: [{ ul: lines }],
      text: sources.map((s) => `${s.label}${s.to ? `: ${s.to}` : ""}`).join("\n"),
    },
  };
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
    const artifactIds = [];
    const tableArt = tableToArtifact(turnId, m.table);
    if (tableArt) {
      artifacts[tableArt.id] = tableArt;
      artifactIds.push(tableArt.id);
    }
    const sourcesArt = sourcesToArtifact(turnId, m.sources);
    if (sourcesArt) {
      artifacts[sourcesArt.id] = sourcesArt;
      artifactIds.push(sourcesArt.id);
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
      artifactIds,
      error: m.error || null,
      model: m.model || null,
    });
    pendingAsk = null;
  }
  return { turns, artifacts };
}

export function createInitialState({
  sidePref = null,
  selectedModelId = "default",
  projects = [],
  chatProjects = {},
  projectFiles = {},
} = {}) {
  return {
    sidePref,
    chats: {},
    threads: {},
    artifactsByChat: {},
    followupsByChat: {},
    loadedChats: {},
    ui: {},
    running: null, // { turnId, chatId }
    pendingInterrupt: null,
    resumeBusy: false,
    copiedTurnId: null,
    artifactCopied: false,
    query: "",
    projects: Array.isArray(projects) ? projects : [],
    chatProjects: chatProjects && typeof chatProjects === "object" ? chatProjects : {},
    projectFiles: projectFiles && typeof projectFiles === "object" ? projectFiles : {},
    openProjects: {},
    artifactId: null,
    artifactsOpen: true,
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
  let next = patchTurn(state, chatId, turnId, (t) => ({
    ...t,
    artifactIds: t.artifactIds.includes(artifact.id) ? t.artifactIds : [...t.artifactIds, artifact.id],
  }));
  next = {
    ...next,
    artifactsByChat: { ...next.artifactsByChat, [chatId]: chatArts },
    artifactId: next.artifactId || artifact.id,
  };
  return next;
}

export function assistantReducer(state, action) {
  switch (action.type) {
    case "search":
      return { ...state, query: action.query };

    case "sidebar-pref":
      return state.sidePref === action.value ? state : { ...state, sidePref: action.value };

    case "toggle-project":
      return { ...state, openProjects: { ...state.openProjects, [action.projectId]: !state.openProjects[action.projectId] } };

    case "create-project": {
      const nowIso = action.nowIso || new Date().toISOString();
      const name = String(action.name || "").trim();
      if (!name) return state;
      const project = {
        id: action.id,
        name,
        description: String(action.description || "").trim(),
        instructions: String(action.instructions || "").trim(),
        createdAt: nowIso,
        updatedAt: nowIso,
      };
      return {
        ...state,
        projects: [project, ...state.projects],
        openProjects: { ...state.openProjects, [project.id]: true },
      };
    }

    case "update-project": {
      const nowIso = action.nowIso || new Date().toISOString();
      return {
        ...state,
        projects: state.projects.map((p) =>
          p.id === action.projectId
            ? {
                ...p,
                name: action.patch?.name !== undefined ? String(action.patch.name).trim() || p.name : p.name,
                description:
                  action.patch?.description !== undefined ? String(action.patch.description).trim() : p.description,
                instructions:
                  action.patch?.instructions !== undefined ? String(action.patch.instructions).trim() : p.instructions,
                updatedAt: nowIso,
              }
            : p,
        ),
      };
    }

    case "delete-project": {
      const nextChatProjects = {};
      for (const [cid, pid] of Object.entries(state.chatProjects)) {
        if (pid !== action.projectId) nextChatProjects[cid] = pid;
      }
      const nextProjectFiles = { ...(state.projectFiles || {}) };
      delete nextProjectFiles[action.projectId];
      return {
        ...state,
        projects: state.projects.filter((p) => p.id !== action.projectId),
        chatProjects: nextChatProjects,
        projectFiles: nextProjectFiles,
      };
    }

    case "upload-project-files": {
      const pid = action.projectId;
      const incoming = Array.isArray(action.files) ? action.files : [];
      if (!pid || incoming.length === 0) return state;
      const existing = state.projectFiles?.[pid] || [];
      return {
        ...state,
        projectFiles: {
          ...(state.projectFiles || {}),
          [pid]: [...incoming, ...existing],
        },
      };
    }

    case "remove-project-file": {
      const pid = action.projectId;
      if (!pid) return state;
      const existing = state.projectFiles?.[pid] || [];
      return {
        ...state,
        projectFiles: {
          ...(state.projectFiles || {}),
          [pid]: existing.filter((f) => f.id !== action.fileId),
        },
      };
    }

    case "assign-chat-project": {
      const nextChatProjects = { ...state.chatProjects };
      if (action.projectId) nextChatProjects[action.chatId] = action.projectId;
      else delete nextChatProjects[action.chatId];
      return { ...state, chatProjects: nextChatProjects };
    }

    case "new-chat":
      return { ...state, menuOpen: false, modelMenuOpen: false, artifactId: null, artifactCopied: false };

    case "reset-transient": {
      const keepRun = state.running && state.running.chatId === action.chatId;
      return {
        ...state,
        running: keepRun ? state.running : null,
        menuOpen: false,
        modelMenuOpen: false,
        artifactId: null,
        artifactCopied: false,
        copiedTurnId: null,
      };
    }

    case "models-loaded": {
      const { models, defaultModelId } = normalizeModelsPayload(action.payload);
      const validIds = new Set(models.map((m) => m.id));
      const selectedModelId = validIds.has(state.selectedModelId) ? state.selectedModelId : defaultModelId;
      return { ...state, models, defaultModelId, selectedModelId, modelsError: null };
    }

    case "models-error":
      return { ...state, modelsError: action.error || "Couldn't load models." };

    case "toggle-model-menu":
      return { ...state, modelMenuOpen: !state.modelMenuOpen, menuOpen: false };

    case "pick-model":
      return { ...state, selectedModelId: action.modelId, modelMenuOpen: false };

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
      const text = (action.text || "").trim();
      if (!text) return state;
      const { chatId, turnId, modelId } = action;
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
        model: modelId || state.selectedModelId,
      };
      const existingChat = state.chats[chatId];
      const chatMeta = existingChat || {
        id: chatId,
        title: text.length > 48 ? text.slice(0, 48) + "…" : text,
        updatedAt: new Date(action.nowMs ?? Date.now()).toISOString(),
        group: "Today",
      };
      const nextChatProjects = action.projectId
        ? { ...state.chatProjects, [chatId]: action.projectId }
        : state.chatProjects;
      return {
        ...state,
        chats: { ...state.chats, [chatId]: chatMeta },
        chatProjects: nextChatProjects,
        threads: { ...state.threads, [chatId]: [...(state.threads[chatId] || []), turn] },
        loadedChats: { ...state.loadedChats, [chatId]: true },
        ui: { ...state.ui, [turnId]: { thoughtOpen: true } },
        running: { turnId, chatId },
        modelMenuOpen: false,
      };
    }

    case "retry-start": {
      const { chatId, turnId, modelId } = action;
      const turn = findTurn(state, turnId);
      if (!turn) return state;
      let next = patchTurn(state, chatId, turnId, (t) => ({
        ...t,
        running: true,
        thoughtSeconds: null,
        steps: [],
        text: "",
        paragraphs: [],
        artifactIds: [],
        error: null,
        model: modelId || state.selectedModelId,
      }));
      next = setUi(next, turnId, { feedback: null, reason: null, thoughtOpen: true });
      return { ...next, running: { turnId, chatId } };
    }

    case "stream-started": {
      const { tempChatId, conversationId, turnId } = action;
      if (!conversationId || tempChatId === conversationId) return state;
      const chats = { ...state.chats };
      const pendingMeta = chats[tempChatId];
      delete chats[tempChatId];
      chats[conversationId] = { ...(pendingMeta || {}), ...(chats[conversationId] || {}), id: conversationId, group: "Today" };

      const threads = { ...state.threads };
      threads[conversationId] = threads[tempChatId] || threads[conversationId] || [];
      delete threads[tempChatId];

      const artifactsByChat = { ...state.artifactsByChat };
      if (artifactsByChat[tempChatId]) {
        artifactsByChat[conversationId] = { ...(artifactsByChat[conversationId] || {}), ...artifactsByChat[tempChatId] };
        delete artifactsByChat[tempChatId];
      }

      const loadedChats = { ...state.loadedChats, [conversationId]: true };
      delete loadedChats[tempChatId];

      const chatProjects = { ...state.chatProjects };
      if (chatProjects[tempChatId]) {
        chatProjects[conversationId] = chatProjects[tempChatId];
        delete chatProjects[tempChatId];
      }

      return {
        ...state,
        chats,
        chatProjects,
        threads,
        artifactsByChat,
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
        case "table":
          return addArtifact(state, chatId, turnId, tableToArtifact(turnId, e.table));
        case "sources":
          return addArtifact(state, chatId, turnId, sourcesToArtifact(turnId, e.items));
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
            model: e.meta?.model || t.model,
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
            ...next,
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
      return { ...state, artifactId: action.artifactId, artifactsOpen: true, artifactCopied: false };

    case "toggle-artifacts":
      return { ...state, artifactsOpen: !state.artifactsOpen };

    case "artifact-view":
      return { ...state, artifactView: action.view };

    case "copy-artifact":
      return { ...state, artifactCopied: true };

    case "copy-artifact-clear":
      return state.artifactCopied ? { ...state, artifactCopied: false } : state;

    default:
      return state;
  }
}
