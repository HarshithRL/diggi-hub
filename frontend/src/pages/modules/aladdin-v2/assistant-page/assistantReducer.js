// Pure state for the Assistant mock page. No React, no DOM, no timers: the hook drives `tick`.
import {
  CHAT_META,
  INITIAL_THREADS,
  SENT_REPLY,
  SENT_STEPS,
} from "./dummyData.js";

export const DEFAULT_VERSION = { cur: 1, total: 1 };

export function createInitialState(sidePref = null) {
  return {
    sidePref, // "open" | "closed" | null (null follows the layout breakpoints)
    chats: structuredClone(CHAT_META),
    threads: structuredClone(INITIAL_THREADS),
    ui: {}, // per turn id: { thoughtOpen, feedback, reason, version }
    running: null, // { turnId, chatId, step, total, kind: "retry" | "send" }
    copiedTurnId: null,
    artifactCopied: false,
    query: "",
    openProjects: { p1: true },
    artifactId: null,
    artifactsOpen: true,
    artifactView: "chart",
    menuOpen: false,
    newProjectId: null,
    seq: 0,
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

// Actions: see the switch below. Each returns a new state object and never mutates the input.
export function assistantReducer(state, action) {
  switch (action.type) {
    case "search":
      return { ...state, query: action.query };

    case "sidebar-pref":
      return state.sidePref === action.value ? state : { ...state, sidePref: action.value };

    case "toggle-project":
      return { ...state, openProjects: { ...state.openProjects, [action.projectId]: !state.openProjects[action.projectId] } };

    case "reveal-project":
      if (!action.projectId) return state;
      return { ...state, query: "", openProjects: { ...state.openProjects, [action.projectId]: true } };

    case "new-chat":
      return { ...state, newProjectId: null, menuOpen: false, running: null, artifactId: null, artifactCopied: false };

    case "reset-transient": {
      // Called when the route's chat changes. A run started for that same chat keeps going.
      const keepRun = state.running && state.running.chatId === action.chatId;
      return {
        ...state,
        running: keepRun ? state.running : null,
        menuOpen: false,
        artifactId: null,
        artifactCopied: false,
        copiedTurnId: null,
      };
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

    case "retry": {
      const turn = findTurn(state, action.turnId);
      if (!turn) return state;
      const next = setUi(state, action.turnId, { feedback: null, thoughtOpen: true });
      return {
        ...next,
        running: { turnId: action.turnId, chatId: action.chatId, step: 1, total: turn.steps.length, kind: "retry" },
      };
    }

    case "tick": {
      const run = state.running;
      if (!run) return state;
      if (run.step < run.total) return { ...state, running: { ...run, step: run.step + 1 } };
      let next = { ...state, running: null };
      if (run.kind === "retry") {
        const v = state.ui[run.turnId]?.version ?? DEFAULT_VERSION;
        next = setUi(next, run.turnId, { version: { cur: v.total + 1, total: v.total + 1 } });
      }
      return next;
    }

    case "version": {
      const v = state.ui[action.turnId]?.version ?? DEFAULT_VERSION;
      const cur = Math.min(Math.max(v.cur + action.delta, 1), v.total);
      return setUi(state, action.turnId, { version: { cur, total: v.total } });
    }

    case "send": {
      // action: { text, chatId, isNew, projectId, turnId }
      const text = (action.text || "").trim();
      if (!text) return state;
      const turn = {
        id: action.turnId,
        ask: text,
        secs: "2 s",
        openByDefault: true,
        artifactIds: [],
        steps: SENT_STEPS,
        paragraphs: [SENT_REPLY],
      };
      let next = { ...state, seq: state.seq + 1 };
      if (action.isNew) {
        next = {
          ...next,
          chats: {
            ...next.chats,
            [action.chatId]: {
              id: action.chatId,
              title: text.length > 48 ? text.slice(0, 48) + "…" : text,
              projectId: action.projectId ?? undefined,
              group: "Today",
            },
          },
          threads: { ...next.threads, [action.chatId]: [turn] },
          newProjectId: null,
          menuOpen: false,
        };
        if (action.projectId) next.openProjects = { ...next.openProjects, [action.projectId]: true };
      } else {
        next = {
          ...next,
          threads: { ...next.threads, [action.chatId]: [...(next.threads[action.chatId] || []), turn] },
        };
      }
      next.ui = { ...next.ui, [turn.id]: {} };
      next.running = { turnId: turn.id, chatId: action.chatId, step: 1, total: turn.steps.length, kind: "send" };
      return next;
    }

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

    case "toggle-menu":
      return { ...state, menuOpen: !state.menuOpen };

    case "pick-project":
      return { ...state, newProjectId: action.projectId, menuOpen: false };

    default:
      return state;
  }
}
