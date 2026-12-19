// Pure selectors: turn store state + the route's chat id into the props that <AssistantChat> takes.
import {
  COMPOSER_DEFAULTS,
  DEFAULT_VERSION,
  NEW_CHAT_ID,
  NEW_CHAT_SUGGESTIONS,
  RECENT_GROUPS,
} from "./assistantReducer.js";

export function isNewChat(chatId) {
  return chatId === NEW_CHAT_ID;
}

export function resolveChat(state, chatId) {
  if (isNewChat(chatId)) return { id: NEW_CHAT_ID, title: "New chat" };
  return state.chats[chatId] ?? null;
}

export function chatExists(state, chatId) {
  if (isNewChat(chatId)) return true;
  if (state.chats[chatId]) return true;
  return /^cv_[0-9a-f]{32}$/.test(chatId || "");
}

function sidebarItem(chat, chatId) {
  return {
    id: chat.id,
    title: chat.title,
    current: chat.id === chatId,
  };
}

export function selectSidebar(state, chatId, { projectId = null } = {}) {
  const q = state.query.trim().toLowerCase();
  const allChats = Object.values(state.chats).filter((c) => !c.id.startsWith("pending_"));
  const scopedChats = projectId ? allChats.filter((c) => state.chatProjects[c.id] === projectId) : allChats;
  const matching = q ? scopedChats.filter((c) => c.title.toLowerCase().includes(q)) : scopedChats;

  const projects = projectId
    ? []
    : (state.projects || []).map((p) => {
        const pChats = matching
          .filter((c) => state.chatProjects[c.id] === p.id)
          .sort((a, b) => String(b.updatedAt || "").localeCompare(String(a.updatedAt || "")))
          .map((c) => sidebarItem(c, chatId));
        return {
          id: p.id,
          name: p.name,
          open: Boolean(state.openProjects[p.id]),
          chats: pChats,
        };
      });

  const recentsSource = projectId ? matching : matching.filter((c) => !state.chatProjects[c.id]);

  const recents = RECENT_GROUPS.map((when) => ({
    when,
    chats: recentsSource
      .filter((c) => (c.group || "Today") === when)
      .sort((a, b) => String(b.updatedAt || "").localeCompare(String(a.updatedAt || "")))
      .map((c) => sidebarItem(c, chatId)),
  })).filter((g) => g.chats.length > 0);

  const hasProjectHits = projects.some((p) => p.chats.length > 0);
  return {
    projects,
    recents,
    query: state.query,
    noMatch: Boolean(q) && recents.length === 0 && !hasProjectHits,
  };
}

function selectTurn(state, turn, chatId) {
  const ui = state.ui[turn.id] || {};
  const running = Boolean(turn.running);
  const liveCount = turn.steps.filter((s) => !s.live).length;
  const secs = turn.thoughtSeconds != null ? `${Number(turn.thoughtSeconds).toFixed(1)} s` : null;
  const stepLabel = `${turn.steps.length} ${turn.steps.length === 1 ? "step" : "steps"}`;
  const modelSuffix = turn.model ? ` · ${turn.model}` : "";
  const thoughtMeta = running
    ? turn.steps.length > 0
      ? `step ${Math.min(liveCount + 1, turn.steps.length)} of ${turn.steps.length}`
      : "connecting…"
    : [stepLabel, secs].filter(Boolean).join(" · ") + modelSuffix;

  const version = ui.version ?? DEFAULT_VERSION;
  return {
    id: turn.id,
    ask: turn.ask,
    running,
    thoughtOpen: ui.thoughtOpen ?? Boolean(turn.openByDefault),
    thoughtTitle: running ? "Thinking…" : "Thought process",
    thoughtMeta,
    steps: turn.steps,
    paragraphs: turn.paragraphs || [],
    artifactIds: turn.artifactIds || [],
    error: turn.error || null,
    feedback: ui.feedback ?? null,
    reason: ui.reason ?? null,
    copied: state.copiedTurnId === turn.id,
    version: { current: version.cur, total: version.total },
    chatId,
  };
}

export function artifactsForChat(state, chatId) {
  if (isNewChat(chatId)) return [];
  return Object.values(state.artifactsByChat[chatId] || {});
}

export function selectedArtifactIdFor(state, chatId) {
  const list = artifactsForChat(state, chatId);
  if (state.artifactId && list.some((a) => a.id === state.artifactId)) return state.artifactId;
  return list[0]?.id ?? null;
}

export function selectView(state, chatId, { projectId = null } = {}) {
  const chat = resolveChat(state, chatId);
  const isNew = isNewChat(chatId);
  const resolvedProjectId = projectId || (!isNew ? state.chatProjects[chatId] || null : null);
  const project = resolvedProjectId ? (state.projects || []).find((p) => p.id === resolvedProjectId) || null : null;
  const session = project ? (isNew ? "new" : "project") : isNew ? "new" : "standalone";
  const artifacts = artifactsForChat(state, chatId);
  const turns = isNew ? [] : (state.threads[chatId] || []).map((t) => selectTurn(state, t, chatId));
  const suggestions = isNew ? NEW_CHAT_SUGGESTIONS : state.followupsByChat[chatId] || [];
  const activeModel = state.models.find((m) => m.id === state.selectedModelId);

  return {
    session,
    project,
    conversation: {
      id: chatId,
      title: chat?.title ?? "Conversation",
      projectName: project?.name,
      subtitle: isNew
        ? project
          ? project.description || `Project workspace · ${project.name}`
          : "Aladdin V2 · Assistant"
        : undefined,
      turns,
      artifacts,
      pendingInterrupt: state.pendingInterrupt,
    },
    sidebar: selectSidebar(state, chatId, { projectId }),
    composer: {
      suggestions,
      projectChoices: [],
      projectLabel: "",
      menuOpen: false,
      models: state.models,
      selectedModelId: state.selectedModelId,
      selectedModelLabel: activeModel?.label || state.selectedModelId || "Default",
      modelMenuOpen: state.modelMenuOpen,
      streaming: Boolean(state.running) || Boolean(state.resumeBusy),
      scope: COMPOSER_DEFAULTS.scope,
      placeholder: COMPOSER_DEFAULTS.placeholder,
      disclaimer: COMPOSER_DEFAULTS.disclaimer,
      pageId: project?.id || "assistant",
      pageLabel: project?.name || "Assistant",
      plant: null,
    },
    sidePref: state.sidePref,
    selectedArtifactId: selectedArtifactIdFor(state, chatId),
    artifactsOpen: state.artifactsOpen,
    artifactView: state.artifactView,
    artifactCopied: state.artifactCopied,
    demoLabel: activeModel?.label || "Live agent",
  };
}
