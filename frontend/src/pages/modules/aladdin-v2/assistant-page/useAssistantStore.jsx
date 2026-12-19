// Live store for the Aladdin V2 full-page Assistant, connected to agent_server via Flask.
import { createContext, useCallback, useContext, useEffect, useMemo, useReducer, useRef } from "react";
import {
  listConversations,
  listModels,
  loadConversation,
  resumeAssistant,
  streamAssistant,
} from "../assistant/chatApi.js";
import { useAladdinV2Assistant } from "../assistant/pageContext.jsx";
import { assistantReducer, createInitialState } from "./assistantReducer.js";

const StoreContext = createContext(null);
const SIDEBAR_KEY = "aladdin-v2.assistant.sidebar";
const MODEL_KEY = "aladdin-v2.assistant.model";
const PROJECTS_KEY = "aladdin-v2.projects.v1";
const CHAT_PROJECTS_KEY = "aladdin-v2.chat-projects.v1";
const PROJECT_FILES_KEY = "aladdin-v2.project-files.v1";
const COPY_RESET_MS = 1800;

function readJsonStorage(key, fallback) {
  try {
    const raw = window.localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch {
    return fallback;
  }
}

function writeJsonStorage(key, value) {
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Ignore storage errors.
  }
}

function readStorage(key, validate) {
  try {
    const v = window.localStorage.getItem(key);
    return validate(v) ? v : null;
  } catch {
    return null;
  }
}

function writeStorage(key, value) {
  try {
    if (value) window.localStorage.setItem(key, value);
    else window.localStorage.removeItem(key);
  } catch {
    // Storage unavailable: keep choice for this session only.
  }
}

export function AssistantStoreProvider({ children }) {
  const assistantContext = useAladdinV2Assistant();
  const [state, dispatch] = useReducer(assistantReducer, undefined, () =>
    createInitialState({
      sidePref: readStorage(SIDEBAR_KEY, (v) => v === "open" || v === "closed"),
      selectedModelId: readStorage(MODEL_KEY, (v) => Boolean(v)) || "default",
      projects: readJsonStorage(PROJECTS_KEY, []),
      chatProjects: readJsonStorage(CHAT_PROJECTS_KEY, {}),
      projectFiles: readJsonStorage(PROJECT_FILES_KEY, {}),
    }),
  );

  const stateRef = useRef(state);
  stateRef.current = state;
  const cancelsRef = useRef(new Map());
  const loadingRef = useRef(new Set());

  // Load models and conversations once for the Aladdin V2 module.
  useEffect(() => {
    let active = true;
    listModels()
      .then((payload) => {
        if (active) dispatch({ type: "models-loaded", payload });
      })
      .catch((err) => {
        if (active) dispatch({ type: "models-error", error: err.message });
      });

    listConversations()
      .then((payload) => {
        if (active) dispatch({ type: "conversations-loaded", conversations: payload?.conversations || [] });
      })
      .catch((err) => {
        if (active) dispatch({ type: "conversations-error", error: err.message });
      });

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    writeStorage(SIDEBAR_KEY, state.sidePref);
  }, [state.sidePref]);

  useEffect(() => {
    if (state.selectedModelId) writeStorage(MODEL_KEY, state.selectedModelId);
  }, [state.selectedModelId]);

  useEffect(() => {
    writeJsonStorage(PROJECTS_KEY, state.projects);
  }, [state.projects]);

  useEffect(() => {
    writeJsonStorage(CHAT_PROJECTS_KEY, state.chatProjects);
  }, [state.chatProjects]);

  useEffect(() => {
    writeJsonStorage(PROJECT_FILES_KEY, state.projectFiles);
  }, [state.projectFiles]);

  useEffect(() => {
    if (!state.copiedTurnId) return undefined;
    const id = setTimeout(() => dispatch({ type: "copy-turn-clear" }), COPY_RESET_MS);
    return () => clearTimeout(id);
  }, [state.copiedTurnId]);

  useEffect(() => {
    if (!state.artifactCopied) return undefined;
    const id = setTimeout(() => dispatch({ type: "copy-artifact-clear" }), COPY_RESET_MS);
    return () => clearTimeout(id);
  }, [state.artifactCopied]);

  useEffect(() => {
    const live = cancelsRef.current;
    return () => {
      live.forEach((cancel) => cancel());
      live.clear();
    };
  }, []);

  const ensureConversationLoaded = useCallback((chatId) => {
    if (!chatId || chatId === "new" || chatId.startsWith("pending_")) return;
    if (stateRef.current.loadedChats[chatId] || loadingRef.current.has(chatId)) return;
    loadingRef.current.add(chatId);
    loadConversation(chatId)
      .then((conversation) => {
        dispatch({ type: "conversation-loaded", conversation });
      })
      .catch(() => {
        // Leave unloaded; AssistantPage / UI handles missing conversations cleanly.
      })
      .finally(() => {
        loadingRef.current.delete(chatId);
      });
  }, []);

  const runTurnStream = useCallback(
    ({ chatId, serverConversationId, turnId, text, projectId, mentions, onConversationCreated }) => {
      cancelsRef.current.get(turnId)?.();
      let activeChatId = chatId;
      const modelAlias = stateRef.current.selectedModelId;
      const baseSnap = assistantContext.getSnapshot();
      const project = projectId ? stateRef.current.projects.find((p) => p.id === projectId) : null;
      let page = project
        ? {
            ...baseSnap,
            page_id: "project",
            title: project.name,
            ui: {
              ...(baseSnap.ui || {}),
              project_id: project.id,
              project_name: project.name,
              project_instructions: project.instructions || "",
            },
          }
        : baseSnap;
      if (mentions?.length) {
        page = { ...page, ui: { ...(page.ui || {}), mentions } };
      }

      const cancel = streamAssistant(
        {
          message: text,
          conversationId: serverConversationId || undefined,
          modelAlias: modelAlias || undefined,
          page,
        },
        (event) => {
          if (event.type === "start") {
            const realId = event.conversation_id;
            if (realId && realId !== activeChatId) {
              dispatch({ type: "stream-started", tempChatId: activeChatId, conversationId: realId, turnId });
              activeChatId = realId;
              onConversationCreated?.(realId);
            }
            return;
          }
          dispatch({ type: "stream-event", chatId: activeChatId, turnId, event });
          if (event.type === "done" || event.type === "error" || event.type === "interrupt") {
            cancelsRef.current.delete(turnId);
          }
        },
      );
      cancelsRef.current.set(turnId, cancel);
    },
    [assistantContext],
  );

  const resumeTurn = useCallback(({ decisions }) => {
    const pending = stateRef.current.pendingInterrupt;
    if (!pending || stateRef.current.resumeBusy || stateRef.current.running) return;
    const { chatId, turnId, conversation_id: conversationId, id: replyId } = pending;
    if (!conversationId) return;
    dispatch({ type: "resume-start", chatId, turnId });
    const cancel = resumeAssistant({ conversationId, decisions, replyId }, (event) => {
      if (event.type === "start") return;
      dispatch({ type: "stream-event", chatId, turnId, event });
      if (event.type === "done" || event.type === "error" || event.type === "interrupt") {
        dispatch({ type: "resume-done" });
        cancelsRef.current.delete(turnId);
      }
    });
    cancelsRef.current.set(turnId, cancel);
  }, []);

  const sendMessage = useCallback(
    ({ chatId, text, projectId = null, mentions = [], onConversationCreated }) => {
      const trimmed = String(text || "").trim();
      if (!trimmed || stateRef.current.running) return;
      const turnId = `t_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`;
      const isNew = chatId === "new";
      const localChatId = isNew ? `pending_${turnId}` : chatId;
      const serverConversationId = /^cv_[0-9a-f]{32}$/.test(chatId || "") ? chatId : null;
      const resolvedProjectId = projectId || stateRef.current.chatProjects[chatId] || null;

      dispatch({
        type: "send-start",
        chatId: localChatId,
        turnId,
        text: trimmed,
        projectId: resolvedProjectId,
        modelId: stateRef.current.selectedModelId,
      });
      runTurnStream({
        chatId: localChatId,
        serverConversationId,
        turnId,
        text: trimmed,
        projectId: resolvedProjectId,
        mentions,
        onConversationCreated,
      });
    },
    [runTurnStream],
  );

  const retryTurn = useCallback(
    ({ chatId, turnId }) => {
      if (stateRef.current.running) return;
      const turn = (stateRef.current.threads[chatId] || []).find((t) => t.id === turnId);
      if (!turn?.ask) return;
      const serverConversationId = /^cv_[0-9a-f]{32}$/.test(chatId || "") ? chatId : null;
      const resolvedProjectId = stateRef.current.chatProjects[chatId] || null;
      dispatch({ type: "retry-start", chatId, turnId, modelId: stateRef.current.selectedModelId });
      runTurnStream({ chatId, serverConversationId, turnId, text: turn.ask, projectId: resolvedProjectId });
    },
    [runTurnStream],
  );

  const stopTurn = useCallback(() => {
    const running = stateRef.current.running;
    if (!running) return;
    cancelsRef.current.get(running.turnId)?.();
    cancelsRef.current.delete(running.turnId);
    dispatch({ type: "stream-stop", chatId: running.chatId, turnId: running.turnId });
  }, []);

  const value = useMemo(
    () => ({ state, dispatch, ensureConversationLoaded, sendMessage, retryTurn, resumeTurn, stopTurn }),
    [state, ensureConversationLoaded, sendMessage, retryTurn, resumeTurn, stopTurn],
  );
  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>;
}

export function useAssistantStore() {
  const value = useContext(StoreContext);
  if (!value) throw new Error("useAssistantStore must be used inside AssistantStoreProvider");
  return value;
}
