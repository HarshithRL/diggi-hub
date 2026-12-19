// Route owner for Retail AI's standalone Assistant page.
// Mirrors Aladdin V2's AssistantPage by passing props onto the shared <AssistantChat>.
import { useEffect, useMemo } from "react";
import { Navigate, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { AssistantChat } from "../../../../components/assistant-chat/index.js";
import { BASE_PATH } from "../data.js";
import { useRetailAI } from "../store.jsx";
import { NEW_CHAT_ID, findTurn } from "./retailAssistantReducer.js";
import { chatExists, selectView } from "./retailAssistantSelectors.js";
import { useRetailAssistantStore } from "./useRetailAssistantStore.jsx";

export const RETAIL_ASSISTANT = `${BASE_PATH}/assistant`;
export const retailChatPath = (id, artifactId) => {
  const base = `${RETAIL_ASSISTANT}/c/${id}`;
  if (!artifactId) return base;
  return `${base}?artifact=${encodeURIComponent(artifactId)}`;
};

function copyText(text) {
  try {
    navigator.clipboard?.writeText(text)?.catch?.(() => {});
  } catch {
    // Clipboard unavailable.
  }
}

function artifactShareUrl(chatId, artifactId) {
  if (typeof window === "undefined" || !chatId || !artifactId) return "";
  return `${window.location.origin}${retailChatPath(chatId, artifactId)}`;
}

function parseSplat(splat) {
  if (splat === "") return { redirect: `${RETAIL_ASSISTANT}/${NEW_CHAT_ID}` };
  if (splat === NEW_CHAT_ID) return { chatId: NEW_CHAT_ID };
  const match = /^c\/([^/]+)$/.exec(splat);
  if (match) return { chatId: match[1] };
  return { redirect: RETAIL_ASSISTANT };
}

export default function RetailAssistantPage() {
  const params = useParams();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const { role, roles } = useRetailAI();
  const { state, dispatch, sendMessage, retryTurn, resumeTurn, stopTurn, ensureConversationLoaded } =
    useRetailAssistantStore();

  const route = parseSplat((params["*"] || "").replace(/\/+$/, ""));
  const chatId = route.chatId ?? null;
  const known = chatId !== null && chatExists(state, chatId);
  const deepArtifactId = searchParams.get("artifact");

  useEffect(() => {
    if (known) dispatch({ type: "reset-transient", chatId });
  }, [chatId, known, dispatch]);

  useEffect(() => {
    if (known && chatId) ensureConversationLoaded?.(chatId);
  }, [known, chatId, ensureConversationLoaded]);

  useEffect(() => {
    if (!known || !chatId || !deepArtifactId) return;
    const arts = state.artifactsByChat[chatId] || {};
    if (!arts[deepArtifactId]) return;
    if (state.artifactId !== deepArtifactId || !state.artifactsOpen) {
      dispatch({ type: "select-artifact", artifactId: deepArtifactId });
    }
  }, [known, chatId, deepArtifactId, state.artifactsByChat, state.artifactId, state.artifactsOpen, dispatch]);

  const view = useMemo(() => {
    if (!known) return null;
    const raw = selectView(state, chatId);
    if (raw.session !== "new") return raw;
    const persona = roles?.[role];
    const yamlPrompts = persona?.assistant_prompts;
    const labeled = {
      "Who should I chase first?": "Priority accounts",
      "Explain the alert threshold": "Model threshold",
      "Which plant drives service-hit accounts?": "Plant root cause",
      "Summarise pending proposals": "Review queue",
    };
    const nextSuggestions =
      Array.isArray(yamlPrompts) && yamlPrompts.length > 0
        ? yamlPrompts.map((p) =>
            typeof p === "string" ? { label: persona?.short || "Suggested", text: p } : p,
          )
        : raw.composer.suggestions.map((s) =>
            typeof s === "string" && labeled[s] ? { label: labeled[s], text: s } : s,
          );
    return {
      ...raw,
      conversation: {
        ...raw.conversation,
        subtitle: persona?.name ? `Retail AI · ${persona.name}` : raw.conversation.subtitle,
      },
      composer: {
        ...raw.composer,
        suggestions: nextSuggestions,
      },
    };
  }, [state, chatId, known, role, roles]);

  const handlers = useMemo(() => {
    if (!known || !view) return null;
    const selected = view.conversation.artifacts.find((a) => a.id === view.selectedArtifactId);

    const handleSend = (text, meta = {}) => {
      sendMessage({
        chatId,
        text,
        mentions: meta.mentions || [],
        onConversationCreated: (realId) => navigate(retailChatPath(realId), { replace: true }),
      });
    };

    return {
      onNewChat: () => {
        dispatch({ type: "new-chat" });
        navigate(`${RETAIL_ASSISTANT}/${NEW_CHAT_ID}`);
      },
      onLocalNote: (text) => dispatch({ type: "local-note", chatId, text }),
      onSearch: (query) => dispatch({ type: "search", query }),
      onSidebarPref: (value) => dispatch({ type: "sidebar-pref", value }),
      onToggleProject: () => {},
      onSelectChat: (id) => navigate(retailChatPath(id)),
      onRevealProject: () => {},
      onBackToCockpit: () => navigate(`${BASE_PATH}/command`),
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
      onSelectArtifact: (artifactId) => {
        dispatch({ type: "select-artifact", artifactId });
        if (chatId && artifactId && chatId !== NEW_CHAT_ID) {
          setSearchParams({ artifact: artifactId }, { replace: true });
        }
      },
      onToggleArtifacts: () => dispatch({ type: "toggle-artifacts" }),
      onCopyArtifact: () => {
        if (selected) copyText(selected.data?.text || "");
        dispatch({ type: "copy-artifact" });
      },
      getArtifactShareUrl: (artifactId) => artifactShareUrl(chatId, artifactId || selected?.id),
      onCopyArtifactLink: (artifactId) => {
        const id = artifactId || selected?.id;
        const url = artifactShareUrl(chatId, id);
        if (url) copyText(url);
        dispatch({ type: "copy-artifact-link" });
      },
      onOpenArtifactLink: (event, artifactId) => {
        // Same-tab: update query so the URL is the shareable hyperlink.
        if (!event?.metaKey && !event?.ctrlKey && !event?.shiftKey && event?.button !== 1) {
          event?.preventDefault?.();
          const id = artifactId || selected?.id;
          if (id) {
            dispatch({ type: "select-artifact", artifactId: id });
            setSearchParams({ artifact: id }, { replace: true });
          }
        }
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
  }, [
    known,
    view,
    state,
    chatId,
    dispatch,
    navigate,
    setSearchParams,
    sendMessage,
    retryTurn,
    resumeTurn,
    stopTurn,
  ]);

  if (route.redirect) return <Navigate to={route.redirect} replace />;
  if (!known) return <Navigate to={RETAIL_ASSISTANT} replace />;
  return <AssistantChat {...view} handlers={handlers} />;
}
