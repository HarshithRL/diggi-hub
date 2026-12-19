// Route owner for Aladdin V2 Assistant. Parses the URL, maps user actions onto the live
// agent_server store, and passes props to the presentational <AssistantChat>.
import { useEffect, useMemo } from "react";
import { Navigate, useNavigate, useParams } from "react-router-dom";
import { AssistantChat } from "../../../../components/assistant-chat/index.js";
import { usePlantQuery } from "../plant.jsx";
import { NEW_CHAT_ID, findTurn } from "./assistantReducer.js";
import { chatExists, selectView } from "./assistantSelectors.js";
import { useAssistantStore } from "./useAssistantStore.jsx";

const BASE = "/aladdin-v2";
export const ASSISTANT = `${BASE}/assistant`;
export const chatPath = (id) => `${ASSISTANT}/c/${id}`;

function copyText(text) {
  try {
    navigator.clipboard?.writeText(text)?.catch?.(() => {});
  } catch {
    // Clipboard unavailable.
  }
}

// URL shapes: /assistant (goes to /assistant/new), /assistant/new, /assistant/c/:id.
function parseSplat(splat) {
  if (splat === "") return { redirect: `${ASSISTANT}/${NEW_CHAT_ID}` };
  if (splat === NEW_CHAT_ID) return { chatId: NEW_CHAT_ID };
  const match = /^c\/([^/]+)$/.exec(splat);
  if (match) return { chatId: match[1] };
  return { redirect: ASSISTANT };
}

export default function AssistantPage() {
  const params = useParams();
  const navigate = useNavigate();
  const plantQuery = usePlantQuery();
  const { state, dispatch, ensureConversationLoaded, sendMessage, retryTurn, resumeTurn, stopTurn } =
    useAssistantStore();

  const route = parseSplat((params["*"] || "").replace(/\/+$/, ""));
  const chatId = route.chatId ?? null;
  const known = chatId !== null && chatExists(state, chatId);

  useEffect(() => {
    if (known) {
      dispatch({ type: "reset-transient", chatId });
      ensureConversationLoaded(chatId);
    }
  }, [chatId, known, dispatch, ensureConversationLoaded]);

  const view = useMemo(() => (known ? selectView(state, chatId) : null), [state, chatId, known]);

  const handlers = useMemo(() => {
    if (!known || !view) return null;
    const selected = view.conversation.artifacts.find((a) => a.id === view.selectedArtifactId);

    const handleSend = (text, meta = {}) => {
      sendMessage({
        chatId,
        text,
        mentions: meta.mentions || [],
        onConversationCreated: (realId) => navigate(chatPath(realId), { replace: true }),
      });
    };

    return {
      onNewChat: () => {
        dispatch({ type: "new-chat" });
        navigate(`${ASSISTANT}/${NEW_CHAT_ID}`);
      },
      onLocalNote: (text) => dispatch({ type: "local-note", chatId, text }),
      onSearch: (query) => dispatch({ type: "search", query }),
      onSidebarPref: (value) => dispatch({ type: "sidebar-pref", value }),
      onToggleProject: (projectId) => dispatch({ type: "toggle-project", projectId }),
      onSelectChat: (id) => navigate(chatPath(id)),
      onRevealProject: () => {
        if (view.project?.id) navigate(`${BASE}/projects/${view.project.id}`);
      },
      onBackToCockpit: () => navigate(`${BASE}/projects`),
      onToggleThought: (turnId) => dispatch({ type: "toggle-thought", turnId }),
      onCopyTurn: (turnId) => {
        const turn = findTurn(state, turnId);
        if (turn) copyText(turn.paragraphs.join("\n\n"));
        dispatch({ type: "copy-turn", turnId });
      },
      onFeedback: (turnId, value) => dispatch({ type: "feedback", turnId, value }),
      onReason: (turnId, reason) => dispatch({ type: "reason", turnId, reason }),
      onRetry: (turnId) => retryTurn({ chatId, turnId }),
      onResumeInterrupt: (decisions) => resumeTurn({ decisions }),
      onVersion: () => {},
      onSelectArtifact: (artifactId) => dispatch({ type: "select-artifact", artifactId }),
      onToggleArtifacts: () => dispatch({ type: "toggle-artifacts" }),
      onCopyArtifact: () => {
        if (selected) copyText(selected.data.text);
        dispatch({ type: "copy-artifact" });
      },
      onArtifactView: (artifactView) => dispatch({ type: "artifact-view", view: artifactView }),
      onToggleProjectMenu: () => {},
      onPickProject: () => {},
      onToggleModelMenu: () => dispatch({ type: "toggle-model-menu" }),
      onPickModel: (modelId) => dispatch({ type: "pick-model", modelId }),
      onSend: handleSend,
      onSuggestion: handleSend,
      onStop: stopTurn,
    };
  }, [known, view, state, chatId, dispatch, navigate, plantQuery, sendMessage, retryTurn, resumeTurn, stopTurn]);

  if (route.redirect) return <Navigate to={route.redirect} replace />;
  if (!known) return <Navigate to={ASSISTANT} replace />;
  return <AssistantChat {...view} handlers={handlers} />;
}
