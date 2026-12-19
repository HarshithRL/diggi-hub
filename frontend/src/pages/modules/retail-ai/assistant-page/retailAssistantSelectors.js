// Pure selectors turning Retail AI assistant store state + chatId into <AssistantChat> props.
import {
  COMPOSER_DEFAULTS,
  DEFAULT_VERSION,
  NEW_CHAT_ID,
  NEW_CHAT_SUGGESTIONS,
  RECENT_GROUPS,
} from "./retailAssistantReducer.js";

export function isNewChat(chatId) {
  return chatId === NEW_CHAT_ID;
}

export function chatExists(state, chatId) {
  if (isNewChat(chatId)) return true;
  if (state.chats[chatId]) return true;
  return /^cv_[0-9a-f]{32}$/.test(chatId || "") || String(chatId || "").startsWith("pending_");
}

function selectSidebar(state, chatId) {
  const q = state.query.trim().toLowerCase();
  const all = Object.values(state.chats).filter((c) => !String(c.id).startsWith("pending_"));
  const matching = q ? all.filter((c) => c.title.toLowerCase().includes(q)) : all;

  const recents = RECENT_GROUPS.map((when) => ({
    when,
    chats: matching
      .filter((c) => (c.group || "Today") === when)
      .sort((a, b) => String(b.updatedAt || "").localeCompare(String(a.updatedAt || "")))
      .map((c) => ({ id: c.id, title: c.title, current: c.id === chatId })),
  })).filter((g) => g.chats.length > 0);

  return {
    projects: [],
    recents,
    query: state.query,
    noMatch: Boolean(q) && recents.length === 0,
  };
}

function selectTurn(state, turn, chatId) {
  const ui = state.ui[turn.id] || {};
  const running = Boolean(turn.running);
  const doneCount = turn.steps.filter((s) => !s.live).length;
  const secs = turn.thoughtSeconds != null ? `${Number(turn.thoughtSeconds).toFixed(1)} s` : null;
  const stepLabel = `${turn.steps.length} ${turn.steps.length === 1 ? "step" : "steps"}`;
  const modelSuffix = turn.model ? ` · ${turn.model}` : "";
  const thoughtMeta = running
    ? turn.steps.length > 0
      ? `step ${Math.min(doneCount + 1, turn.steps.length)} of ${turn.steps.length}`
      : "thinking…"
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

export function selectView(state, chatId) {
  const isNew = isNewChat(chatId);
  const chat = isNew ? { id: NEW_CHAT_ID, title: "New chat" } : state.chats[chatId] ?? null;
  const artifacts = artifactsForChat(state, chatId);
  const selectedArtifactId =
    state.artifactId && artifacts.some((a) => a.id === state.artifactId)
      ? state.artifactId
      : artifacts[0]?.id ?? null;
  const turns = isNew ? [] : (state.threads[chatId] || []).map((t) => selectTurn(state, t, chatId));
  const suggestions = isNew ? NEW_CHAT_SUGGESTIONS : state.followupsByChat[chatId] || [];
  const activeModel = state.models.find((m) => m.id === state.selectedModelId);

  return {
    session: isNew ? "new" : "standalone",
    conversation: {
      id: chatId,
      title: chat?.title ?? "Conversation",
      heroTitle: "What do you want to know about retention?",
      subtitle: isNew ? "Retail AI · Customer retention" : undefined,
      turns,
      artifacts,
      pendingInterrupt: state.pendingInterrupt,
    },
    sidebar: selectSidebar(state, chatId),
    composer: {
      suggestions,
      projectChoices: [],
      projectLabel: "",
      menuOpen: false,
      models: state.models,
      selectedModelId: state.selectedModelId,
      selectedModelLabel: activeModel?.label || "Live agent",
      modelMenuOpen: state.modelMenuOpen,
      streaming: Boolean(state.running) || Boolean(state.resumeBusy),
      scope: COMPOSER_DEFAULTS.scope,
      placeholder: COMPOSER_DEFAULTS.placeholder,
      disclaimer: COMPOSER_DEFAULTS.disclaimer,
      pageId: "assistant",
      pageLabel: "Assistant",
      plant: null,
    },
    sidePref: state.sidePref,
    selectedArtifactId,
    artifactsOpen: state.artifactsOpen,
    artifactView: state.artifactView,
    artifactCopied: state.artifactCopied,
    artifactLinkCopied: state.artifactLinkCopied,
    demoLabel: activeModel?.label || "Live agent",
  };
}
