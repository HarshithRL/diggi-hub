import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { NEW_CHAT_ID, createInitialState, retailAssistantReducer } from "./retailAssistantReducer.js";
import { selectView } from "./retailAssistantSelectors.js";

describe("retail-ai standalone Assistant", () => {
  it("pre-seeds history chats with table and SQL artifacts", () => {
    const state = createInitialState({ mock: true });
    const view = selectView(state, "seed-priority");
    assert.equal(view.session, "standalone");
    assert.equal(view.conversation.heroTitle, "What do you want to know about retention?");
    assert.ok(view.sidebar.recents.length >= 2);
    assert.ok(view.conversation.artifacts.some((a) => a.kind === "table"));
    assert.ok(view.conversation.artifacts.some((a) => a.kind === "query"));
  });

  it("imports a dock conversation preserving messages, table, SQL, and draft artifacts", () => {
    const state = createInitialState({ mock: true });
    const messages = [
      { id: "u1", role: "user", text: "Who should I chase first?" },
      {
        id: "a1",
        role: "assistant",
        prompt: "Who should I chase first?",
        text: "Top **1** account:",
        steps: [{ id: "s1", label: "Ranking accounts", done: true }],
        thoughtSeconds: 0.8,
        table: { head: ["Account", "Risk"], rows: [["Granit Home Centres", "72%"]] },
        sql: "SELECT * FROM northvale_demo.gold.customer_risk_score LIMIT 5;",
        draft: "Open with late deliveries.\nPropose logistics review.",
        sources: [{ label: "Worklist", to: "/retail-ai/worklist" }],
        meta: "gold.customer_risk_score",
        followUps: ["Explain the threshold"],
      },
    ];

    const next = retailAssistantReducer(state, {
      type: "import-dock",
      chatId: "dock-test-1",
      messages,
      followUps: ["Explain the threshold"],
    });
    const view = selectView(next, "dock-test-1");
    assert.equal(view.conversation.title, "Who should I chase first?");
    assert.equal(view.conversation.turns.length, 1);
    const kinds = new Set(view.conversation.artifacts.map((a) => a.kind));
    assert.ok(kinds.has("table"));
    assert.ok(kinds.has("query"));
    assert.ok(kinds.has("doc"));
    assert.deepEqual(view.composer.suggestions, ["Explain the threshold"]);
  });

  it("shows Retail AI hero title on new chat", () => {
    const state = createInitialState({ mock: true });
    const view = selectView(state, NEW_CHAT_ID);
    assert.equal(view.session, "new");
    assert.equal(view.conversation.heroTitle, "What do you want to know about retention?");
    assert.ok(view.composer.suggestions.length >= 3);
  });

  it("maps pending chat to server conversation_id and closes thought on error", () => {
    let state = createInitialState();
    state = retailAssistantReducer(state, {
      type: "send-start",
      chatId: "pending_t1",
      turnId: "t1",
      text: "Hello",
    });
    state = retailAssistantReducer(state, {
      type: "stream-started",
      tempChatId: "pending_t1",
      conversationId: "cv_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
      turnId: "t1",
    });
    assert.ok(state.chats.cv_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa);
    assert.equal(state.chats.pending_t1, undefined);
    assert.equal(state.running.chatId, "cv_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa");

    state = retailAssistantReducer(state, {
      type: "stream-event",
      chatId: "cv_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
      turnId: "t1",
      event: { type: "step", id: "s_retail_ai", label: "Retail" },
    });
    state = retailAssistantReducer(state, {
      type: "stream-event",
      chatId: "cv_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
      turnId: "t1",
      event: { type: "thought-done", seconds: 0.4 },
    });
    state = retailAssistantReducer(state, {
      type: "stream-event",
      chatId: "cv_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
      turnId: "t1",
      event: { type: "error", message: "No generations found in stream." },
    });
    const turn = state.threads.cv_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa[0];
    assert.equal(turn.running, false);
    assert.equal(turn.error, "No generations found in stream.");
    assert.equal(state.ui.t1.thoughtOpen, false);
    assert.equal(state.running, null);
  });
});
