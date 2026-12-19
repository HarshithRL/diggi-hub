import { createContext, useCallback, useContext, useEffect, useMemo, useReducer, useRef } from "react";
import {
  buildDemoReply,
  buildDemoResumePlan,
  buildDemoStreamPlan,
  demoListConversations,
  demoListModels,
  demoLoadConversation,
  runDemoStream,
} from "../demoAssistantEngine.js";
import { DEMO_FAST_MODE } from "../../../../api/retail-ai.js";
import {
  buildSnapshot,
  listConversations,
  listModels,
  loadConversation,
  resumeAssistant,
  streamAssistant,
} from "../assistant/chatApi.js";
import { buildAssistantBrief } from "../assistant/pageBrief.js";
import { useRetailAI } from "../store.jsx";
import {
  NEW_CHAT_ID,
  createInitialState,
  findTurn,
  retailAssistantReducer,
} from "./retailAssistantReducer.js";

const RetailAssistantStoreContext = createContext(null);
const USE_MOCK = DEMO_FAST_MODE || import.meta.env.VITE_RETAIL_ASSISTANT_MOCK === "1";
const MODEL_KEY = "diggi.retail-ai.assistant.model";

function readStoredModel() {
  try {
    return window.localStorage.getItem(MODEL_KEY) || "default";
  } catch {
    return "default";
  }
}

function writeStoredModel(value) {
  try {
    if (value) window.localStorage.setItem(MODEL_KEY, value);
  } catch {
    // Ignore storage errors.
  }
}

function retailPageSnapshot(retailCtx) {
  // Full Assistant always sends a scope-only brief (never the page the user left).
  const brief = buildAssistantBrief(retailCtx);
  return buildSnapshot({
    path: "/retail-ai/assistant",
    title: "Assistant",
    fallbackId: "assistant",
    page: brief,
  });
}

export function RetailAssistantStoreProvider({ children }) {
  const retailCtx = useRetailAI();
  const [state, dispatch] = useReducer(retailAssistantReducer, undefined, () =>
    createInitialState({ mock: false, selectedModelId: readStoredModel() }),
  );

  const stateRef = useRef(state);
  stateRef.current = state;
  const retailRef = useRef(retailCtx);
  retailRef.current = retailCtx;
  const cancelRef = useRef(null);
  const cancelsRef = useRef(new Map());
  const loadingRef = useRef(new Set());
  const pendingMetaRef = useRef(null);
  const seqRef = useRef(0);

  useEffect(() => {
    return () => {
      cancelRef.current?.();
      cancelRef.current = null;
      cancelsRef.current.forEach((cancel) => cancel());
      cancelsRef.current.clear();
    };
  }, []);

  useEffect(() => {
    let active = true;
    const modelsFn = USE_MOCK ? demoListModels : listModels;
    const convsFn = USE_MOCK ? demoListConversations : listConversations;
    modelsFn()
      .then((payload) => {
        if (active) dispatch({ type: "models-loaded", payload });
      })
      .catch((err) => {
        if (active) dispatch({ type: "models-error", error: err.message });
      });
    convsFn()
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
    if (state.selectedModelId) writeStoredModel(state.selectedModelId);
  }, [state.selectedModelId]);

  useEffect(() => {
    if (!state.copiedTurnId) return undefined;
    const t = setTimeout(() => dispatch({ type: "copy-turn-clear" }), 1400);
    return () => clearTimeout(t);
  }, [state.copiedTurnId]);

  useEffect(() => {
    if (!state.artifactCopied) return undefined;
    const t = setTimeout(() => dispatch({ type: "copy-artifact-clear" }), 1400);
    return () => clearTimeout(t);
  }, [state.artifactCopied]);

  useEffect(() => {
    if (!state.artifactLinkCopied) return undefined;
    const t = setTimeout(() => dispatch({ type: "copy-artifact-link-clear" }), 1400);
    return () => clearTimeout(t);
  }, [state.artifactLinkCopied]);

  const ensureConversationLoaded = useCallback((chatId) => {
    if (!chatId || chatId === NEW_CHAT_ID || chatId.startsWith("pending_")) return;
    if (stateRef.current.loadedChats[chatId] || loadingRef.current.has(chatId)) return;
    loadingRef.current.add(chatId);
    const loadFn = USE_MOCK ? demoLoadConversation : loadConversation;
    loadFn(chatId)
      .then((conversation) => {
        dispatch({ type: "conversation-loaded", conversation });
      })
      .catch(() => {
        // Leave unloaded; page handles missing conversations.
      })
      .finally(() => {
        loadingRef.current.delete(chatId);
      });
  }, []);

  const stopTurn = useCallback(() => {
    const run = stateRef.current.running;
    cancelRef.current?.();
    cancelRef.current = null;
    if (run) {
      cancelsRef.current.get(run.turnId)?.();
      cancelsRef.current.delete(run.turnId);
      dispatch({ type: "stream-stop", chatId: run.chatId, turnId: run.turnId });
    }
  }, []);

  const streamMockAnswer = useCallback((chatId, turnId, prompt) => {
    cancelRef.current?.();
    const ctx = retailRef.current || {};
    const reply = buildDemoReply(prompt, {
      role: ctx.role || "exec",
      selectedId: ctx.selectedId || "",
      pageId: "assistant",
    });
    const plan = buildDemoStreamPlan(reply);
    cancelRef.current = runDemoStream(plan, (event) => {
      if (event.type === "interrupt") {
        pendingMetaRef.current = {
          pendingArtifact: event.pendingArtifact,
          resumeText: event.resumeText,
        };
        dispatch({
          type: "stream-event",
          chatId,
          turnId,
          event: { ...event, conversation_id: chatId },
        });
        cancelRef.current = null;
        return;
      }
      dispatch({ type: "stream-event", chatId, turnId, event });
      if (event.type === "done" || event.type === "error") cancelRef.current = null;
    });
  }, []);

  const runTurnStream = useCallback(({ chatId, serverConversationId, turnId, text, mentions, onConversationCreated }) => {
    cancelsRef.current.get(turnId)?.();
    let activeChatId = chatId;
    const modelAlias = stateRef.current.selectedModelId;
    let page = retailPageSnapshot(retailRef.current);
    if (mentions?.length) {
      page = { ...page, ui: { ...(page.ui || {}), mentions } };
    }

    const cancel = streamAssistant(
      {
        message: text,
        conversationId: serverConversationId || undefined,
        modelAlias: modelAlias || undefined,
        page,
        trigger: "retail_agent",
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
  }, []);

  const resumeTurn = useCallback(({ decisions }) => {
    const pending = stateRef.current.pendingInterrupt;
    if (!pending || stateRef.current.resumeBusy || stateRef.current.running) return;
    const { chatId, turnId, conversation_id: conversationId, id: replyId } = pending;
    if (USE_MOCK) {
      dispatch({ type: "resume-start", chatId, turnId });
      const meta = pendingMetaRef.current || {};
      pendingMetaRef.current = null;
      const plan = buildDemoResumePlan(decisions, meta.pendingArtifact, meta.resumeText);
      cancelRef.current?.();
      cancelRef.current = runDemoStream(plan, (event) => {
        dispatch({ type: "stream-event", chatId, turnId, event });
        if (event.type === "done" || event.type === "error") {
          dispatch({ type: "resume-done" });
          cancelRef.current = null;
        }
      });
      return;
    }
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
    ({ chatId, text, mentions = [], onConversationCreated }) => {
      const trimmed = String(text || "").trim();
      if (!trimmed || stateRef.current.running) return;
      seqRef.current += 1;
      const turnId = `t-${Date.now().toString(36)}-${seqRef.current}`;

      if (USE_MOCK) {
        let targetId = chatId;
        if (chatId === NEW_CHAT_ID) {
          targetId = `rt-${Date.now().toString(36)}-${seqRef.current}`;
          onConversationCreated?.(targetId);
        }
        dispatch({ type: "send-start", chatId: targetId, turnId, text: trimmed });
        streamMockAnswer(targetId, turnId, trimmed);
        return;
      }

      const isNew = chatId === NEW_CHAT_ID;
      const localChatId = isNew ? `pending_${turnId}` : chatId;
      const serverConversationId = /^cv_[0-9a-f]{32}$/.test(chatId || "") ? chatId : null;
      dispatch({
        type: "send-start",
        chatId: localChatId,
        turnId,
        text: trimmed,
        modelId: stateRef.current.selectedModelId,
      });
      runTurnStream({
        chatId: localChatId,
        serverConversationId,
        turnId,
        text: trimmed,
        mentions,
        onConversationCreated,
      });
    },
    [runTurnStream, streamMockAnswer],
  );

  const retryTurn = useCallback(
    ({ chatId, turnId }) => {
      const turn = findTurn(stateRef.current, turnId);
      if (!turn?.ask || stateRef.current.running) return;
      if (USE_MOCK) {
        dispatch({ type: "retry-start", chatId, turnId });
        streamMockAnswer(chatId, turnId, turn.ask);
        return;
      }
      const serverConversationId = /^cv_[0-9a-f]{32}$/.test(chatId || "") ? chatId : null;
      dispatch({ type: "retry-start", chatId, turnId, modelId: stateRef.current.selectedModelId });
      runTurnStream({ chatId, serverConversationId, turnId, text: turn.ask });
    },
    [runTurnStream, streamMockAnswer],
  );

  const importFromDock = useCallback((messages) => {
    const completed = (messages || []).filter((m) => m.role === "user" || (m.role === "assistant" && m.text));
    if (!completed.some((m) => m.role === "assistant")) return null;
    seqRef.current += 1;
    const chatId = `dock-${Date.now().toString(36)}-${seqRef.current}`;
    const lastAssistant = [...completed].reverse().find((m) => m.role === "assistant");
    dispatch({
      type: "import-dock",
      chatId,
      messages: completed,
      followUps: lastAssistant?.followUps || [],
    });
    return chatId;
  }, []);

  const value = useMemo(
    () => ({
      state,
      dispatch,
      sendMessage,
      retryTurn,
      resumeTurn,
      stopTurn,
      importFromDock,
      ensureConversationLoaded,
    }),
    [state, sendMessage, retryTurn, resumeTurn, stopTurn, importFromDock, ensureConversationLoaded],
  );

  return (
    <RetailAssistantStoreContext.Provider value={value}>
      {children}
    </RetailAssistantStoreContext.Provider>
  );
}

export function useRetailAssistantStore() {
  const ctx = useContext(RetailAssistantStoreContext);
  if (!ctx) throw new Error("useRetailAssistantStore must be used inside <RetailAssistantStoreProvider>");
  return ctx;
}
