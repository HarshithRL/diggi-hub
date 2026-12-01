// Route owner for Aladdin V2 Assistant. It parses the URL, maps user actions onto the mock store,
// and passes props to the design-only <AssistantChat>. No layout or styling lives here.
import { useEffect, useMemo } from "react";
import { Navigate, useNavigate, useParams } from "react-router-dom";
import { AssistantChat } from "../../../../components/assistant-chat/index.js";
import { usePlantQuery } from "../plant.jsx";
import { DEFAULT_CHAT_ID, NEW_CHAT_ID } from "./dummyData.js";
import { chatExists, resolveChat, selectView } from "./assistantSelectors.js";
import { findTurn } from "./assistantReducer.js";
import { useAssistantStore } from "./useDummyAssistant.jsx";

const BASE = "/aladdin-v2";
export const ASSISTANT = `${BASE}/assistant`;
export const chatPath = (id) => `${ASSISTANT}/c/${id}`;

function copyText(text) {
  try {
    navigator.clipboard?.writeText(text)?.catch?.(() => {});
  } catch {
    // Clipboard blocked: the copy state still shows, which is fine for a mock.
  }
}

// URL shapes: /assistant (goes to the default chat), /assistant/new, /assistant/c/:id.
function parseSplat(splat) {
  if (splat === "") return { redirect: chatPath(DEFAULT_CHAT_ID) };
  if (splat === NEW_CHAT_ID) return { chatId: NEW_CHAT_ID };
  const match = /^c\/([^/]+)$/.exec(splat);
  if (match) return { chatId: match[1] };
  return { redirect: ASSISTANT };
}

export default function AssistantPage() {
  const params = useParams();
  const navigate = useNavigate();
  const plantQuery = usePlantQuery();
  const { state, dispatch } = useAssistantStore();

  const route = parseSplat((params["*"] || "").replace(/\/+$/, ""));
  const chatId = route.chatId ?? null;
  const known = chatId !== null && chatExists(state, chatId);

  // A chat change ends the transient UI (menus, selected artifact) and stops a run that belongs to another chat.
  useEffect(() => {
    if (known) dispatch({ type: "reset-transient", chatId });
  }, [chatId, known, dispatch]);

  const view = useMemo(() => (known ? selectView(state, chatId) : null), [state, chatId, known]);

  const handlers = useMemo(() => {
    if (!known) return null;
    const chat = resolveChat(state, chatId);
    const selected = view.conversation.artifacts.find((a) => a.id === view.selectedArtifactId);

    const sendMessage = (text) => {
      const turnId = `t${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
      if (chatId === NEW_CHAT_ID) {
        const newId = `c${Date.now().toString(36)}`;
        dispatch({ type: "send", text, turnId, chatId: newId, isNew: true, projectId: state.newProjectId });
        navigate(chatPath(newId));
      } else {
        dispatch({ type: "send", text, turnId, chatId, isNew: false });
      }
    };

    return {
      onNewChat: () => {
        dispatch({ type: "new-chat" });
        navigate(`${ASSISTANT}/${NEW_CHAT_ID}`);
      },
      onSearch: (query) => dispatch({ type: "search", query }),
      onSidebarPref: (value) => dispatch({ type: "sidebar-pref", value }),
      onToggleProject: (projectId) => dispatch({ type: "toggle-project", projectId }),
      onSelectChat: (id) => navigate(chatPath(id)),
      onRevealProject: () => dispatch({ type: "reveal-project", projectId: chat?.projectId }),
      onBackToCockpit: () => navigate(BASE + plantQuery),
      onToggleThought: (turnId) => dispatch({ type: "toggle-thought", turnId }),
      onCopyTurn: (turnId) => {
        const turn = findTurn(state, turnId);
        if (turn) copyText(turn.paragraphs.join("\n\n"));
        dispatch({ type: "copy-turn", turnId });
      },
      onFeedback: (turnId, value) => dispatch({ type: "feedback", turnId, value }),
      onReason: (turnId, reason) => dispatch({ type: "reason", turnId, reason }),
      onRetry: (turnId) => dispatch({ type: "retry", turnId, chatId }),
      onVersion: (turnId, delta) => dispatch({ type: "version", turnId, delta }),
      onSelectArtifact: (artifactId) => dispatch({ type: "select-artifact", artifactId }),
      onToggleArtifacts: () => dispatch({ type: "toggle-artifacts" }),
      onCopyArtifact: () => {
        if (selected) copyText(selected.data.text);
        dispatch({ type: "copy-artifact" });
      },
      onArtifactView: (artifactView) => dispatch({ type: "artifact-view", view: artifactView }),
      onToggleProjectMenu: () => dispatch({ type: "toggle-menu" }),
      onPickProject: (projectId) => dispatch({ type: "pick-project", projectId }),
      onSend: sendMessage,
      onSuggestion: sendMessage,
    };
  }, [known, state, chatId, view, dispatch, navigate, plantQuery]);

  if (route.redirect) return <Navigate to={route.redirect} replace />;
  if (!known) return <Navigate to={ASSISTANT} replace />;
  return <AssistantChat {...view} handlers={handlers} />;
}
