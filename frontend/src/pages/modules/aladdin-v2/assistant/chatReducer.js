// Conversation state for the cost assistant. Pure: no timers, no network.

export const initialChat = { messages: [], streamingId: null, conversationId: null };

const EMPTY_ANSWER = {
  text: "",
  status: "thinking",
  steps: [],
  thoughtSeconds: null,
  sources: [],
  table: null,
  followUps: [],
  error: null,
};

function patchAssistant(state, id, patch) {
  return {
    ...state,
    messages: state.messages.map((m) => (m.id === id && m.role === "assistant" ? { ...m, ...patch(m) } : m)),
  };
}

// Stored turns arrive finished. Each answer gets the empty fields the thread expects and the
// question before it as its prompt, so Retry works on a reloaded conversation too.
function loadedMessages(messages) {
  let lastQuestion = "";
  return (messages || []).map((m) => {
    if (m.role !== "assistant") {
      lastQuestion = m.text || "";
      return m;
    }
    return { ...EMPTY_ANSWER, status: "done", prompt: lastQuestion, ...m, steps: finishedSteps(m.steps || []) };
  });
}

const finishedSteps = (steps) => steps.map((s) => ({ ...s, done: true }));

export function chatReducer(state, action) {
  switch (action.type) {
    case "send":
      return {
        ...state,
        messages: [
          ...state.messages,
          { id: action.userId, role: "user", text: action.text, createdAt: action.now },
          {
            id: action.assistantId,
            role: "assistant",
            prompt: action.text,
            createdAt: action.now,
            ...EMPTY_ANSWER,
          },
        ],
        streamingId: action.assistantId,
      };

    case "event": {
      const target = state.messages.find((m) => m.id === action.id);
      // Late events from a stopped or finished reply are ignored.
      if (!target || (target.status !== "thinking" && target.status !== "streaming")) return state;
      const e = action.event;
      switch (e.type) {
        case "step":
          return patchAssistant(state, action.id, (m) => ({
            steps: [...m.steps, { id: e.id, label: e.label, done: false }],
          }));
        case "step-done":
          return patchAssistant(state, action.id, (m) => ({
            steps: m.steps.map((s) => (s.id === e.id ? { ...s, done: true } : s)),
          }));
        case "thought-done":
          return patchAssistant(state, action.id, () => ({ thoughtSeconds: e.seconds, status: "streaming" }));
        case "token":
          return patchAssistant(state, action.id, (m) => ({ text: m.text + e.text, status: "streaming" }));
        case "table":
          return patchAssistant(state, action.id, () => ({ table: e.table }));
        case "sources":
          return patchAssistant(state, action.id, () => ({ sources: e.items }));
        case "followups":
          return patchAssistant(state, action.id, () => ({ followUps: e.items }));
        case "interrupt":
          return {
            ...patchAssistant(state, action.id, (m) => ({
              status: "done",
              steps: finishedSteps(m.steps),
              interrupt: e,
            })),
            streamingId: null,
          };
        case "done":
          return {
            ...patchAssistant(state, action.id, (m) => ({ status: "done", steps: finishedSteps(m.steps), interrupt: null })),
            streamingId: null,
          };
        case "error":
          return {
            ...patchAssistant(state, action.id, (m) => ({
              status: "error",
              error: e.message,
              steps: finishedSteps(m.steps),
            })),
            streamingId: null,
          };
        default:
          return state;
      }
    }

    case "stop": {
      const target = state.messages.find((m) => m.id === action.id);
      if (!target || (target.status !== "thinking" && target.status !== "streaming")) return state;
      return {
        ...patchAssistant(state, action.id, (m) => ({ status: "stopped", steps: finishedSteps(m.steps) })),
        streamingId: null,
      };
    }

    case "restart":
      return {
        ...patchAssistant(state, action.id, () => ({ ...EMPTY_ANSWER })),
        streamingId: action.id,
      };

    case "started":
      // The server opened (or continued) a stored conversation; later sends carry its id.
      return { ...state, conversationId: action.conversationId || state.conversationId };

    case "load":
      return {
        messages: loadedMessages(action.messages),
        streamingId: null,
        conversationId: action.conversationId || null,
      };

    case "clear":
      return initialChat;

    case "local-note":
      return {
        ...state,
        messages: [
          ...state.messages,
          {
            id: action.id,
            role: "assistant",
            text: action.text,
            createdAt: action.now,
            status: "done",
            steps: [],
            thoughtSeconds: null,
            sources: [],
            table: null,
            followUps: [],
            error: null,
            local: true,
          },
        ],
      };

    default:
      return state;
  }
}
