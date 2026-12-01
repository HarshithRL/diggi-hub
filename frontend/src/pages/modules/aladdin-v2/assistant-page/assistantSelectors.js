// Pure selectors: turn store state + the route's chat id into the props that <AssistantChat> takes.
import {
  ARTIFACTS,
  CHAT_ARTIFACT_IDS,
  CHAT_SUGGESTIONS,
  COMPOSER,
  DEMO_LABEL,
  NEW_CHAT_ID,
  NEW_CHAT_SUBTITLE,
  NEW_CHAT_SUGGESTIONS,
  PROJECTS,
  RECENT_GROUPS,
} from "./dummyData.js";
import { DEFAULT_VERSION } from "./assistantReducer.js";

export const projectName = (projectId) => PROJECTS.find((p) => p.id === projectId)?.name ?? "";

export function isNewChat(chatId) {
  return chatId === NEW_CHAT_ID;
}

// The chat the route points at. "new" is the empty draft chat, which may carry a chosen project.
export function resolveChat(state, chatId) {
  if (isNewChat(chatId)) return { id: NEW_CHAT_ID, title: "New chat", projectId: state.newProjectId ?? undefined };
  return state.chats[chatId] ?? null;
}

export function chatExists(state, chatId) {
  return isNewChat(chatId) || Boolean(state.chats[chatId]);
}

function matcher(query) {
  const q = query.trim().toLowerCase();
  return (chat) => {
    if (!q) return true;
    if (chat.title.toLowerCase().includes(q)) return true;
    return Boolean(chat.projectId) && projectName(chat.projectId).toLowerCase().includes(q);
  };
}

function sidebarItem(chat, chatId, withProject) {
  return {
    id: chat.id,
    title: chat.title,
    current: chat.id === chatId,
    projectName: withProject && chat.projectId ? projectName(chat.projectId) : undefined,
  };
}

export function selectSidebar(state, chatId) {
  const match = matcher(state.query);
  const chats = Object.values(state.chats);
  const q = state.query.trim();

  const projects = PROJECTS.map((p) => {
    const mine = chats.filter((c) => c.projectId === p.id && match(c));
    const open = q ? mine.length > 0 : Boolean(state.openProjects[p.id]);
    return { id: p.id, name: p.name, open, chats: mine.map((c) => sidebarItem(c, chatId, false)), shown: !q || mine.length > 0 };
  }).filter((p) => p.shown).map(({ shown, ...rest }) => rest);

  const recents = RECENT_GROUPS.map((when) => ({
    when,
    chats: chats.filter((c) => c.group === when && match(c)).map((c) => sidebarItem(c, chatId, true)),
  })).filter((g) => g.chats.length > 0);

  return { projects, recents, query: state.query, noMatch: Boolean(q) && projects.length === 0 && recents.length === 0 };
}

function selectTurn(state, turn, chatId) {
  const ui = state.ui[turn.id] || {};
  const run = state.running && state.running.turnId === turn.id ? state.running : null;
  const running = Boolean(run);
  const shown = running ? turn.steps.slice(0, run.step) : turn.steps;
  const version = ui.version ?? DEFAULT_VERSION;
  return {
    id: turn.id,
    ask: turn.ask,
    running,
    thoughtOpen: ui.thoughtOpen ?? turn.openByDefault,
    thoughtTitle: running ? "Thinking…" : "Thought process",
    thoughtMeta: running ? `step ${run.step} of ${turn.steps.length}` : `${turn.steps.length} steps · ${turn.secs}`,
    steps: shown.map(([title, detail], i) => ({ title, detail, live: running && i === shown.length - 1 })),
    paragraphs: turn.paragraphs,
    artifactIds: turn.artifactIds,
    feedback: ui.feedback ?? null,
    reason: ui.reason ?? null,
    copied: state.copiedTurnId === turn.id,
    version: { current: version.cur, total: version.total },
    chatId,
  };
}

export function artifactIdsFor(state, chatId) {
  if (isNewChat(chatId)) return [];
  const turnArtifacts = (state.threads[chatId] || []).flatMap((t) => t.artifactIds);
  const listed = CHAT_ARTIFACT_IDS[chatId] || [];
  // Listed artifacts first (panel order), then any artifact a new turn produced.
  return [...listed, ...turnArtifacts.filter((id) => !listed.includes(id))];
}

export function selectedArtifactIdFor(state, chatId) {
  const ids = artifactIdsFor(state, chatId);
  if (state.artifactId && ids.includes(state.artifactId)) return state.artifactId;
  if (ids.includes("chart")) return "chart";
  return ids[0] ?? null;
}

export function selectView(state, chatId) {
  const chat = resolveChat(state, chatId);
  const isNew = isNewChat(chatId);
  const session = isNew ? "new" : chat?.projectId ? "project" : "standalone";
  const artifactIds = artifactIdsFor(state, chatId);
  const turns = isNew ? [] : (state.threads[chatId] || []).map((t) => selectTurn(state, t, chatId));

  const suggestions = isNew ? NEW_CHAT_SUGGESTIONS : CHAT_SUGGESTIONS[chatId] || [];
  const newProjectId = state.newProjectId ?? null;

  return {
    session,
    conversation: {
      id: chatId,
      title: chat?.title ?? "",
      projectName: chat?.projectId ? projectName(chat.projectId) : undefined,
      subtitle: isNew ? NEW_CHAT_SUBTITLE : undefined,
      turns,
      artifacts: artifactIds.map((id) => ({ ...ARTIFACTS[id] })),
    },
    sidebar: selectSidebar(state, chatId),
    composer: {
      suggestions,
      projectChoices: [
        { id: null, label: COMPOSER.noProjectLabel, on: newProjectId === null },
        ...PROJECTS.map((p) => ({ id: p.id, label: p.name, on: newProjectId === p.id })),
      ],
      projectLabel: newProjectId ? `Project: ${projectName(newProjectId)}` : COMPOSER.addToProjectLabel,
      menuOpen: isNew && state.menuOpen,
      scope: COMPOSER.scope,
      placeholder: COMPOSER.placeholder,
      disclaimer: COMPOSER.disclaimer,
    },
    sidePref: state.sidePref,
    selectedArtifactId: selectedArtifactIdFor(state, chatId),
    artifactsOpen: state.artifactsOpen,
    artifactView: state.artifactView,
    artifactCopied: state.artifactCopied,
    demoLabel: DEMO_LABEL,
  };
}
