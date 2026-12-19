import { test } from "node:test";
import assert from "node:assert/strict";
import { assistantReducer, createInitialState } from "./assistantReducer.js";
import { chatExists, selectView, selectedArtifactIdFor } from "./assistantSelectors.js";

const init = () => createInitialState();

const MODELS_PAYLOAD = {
  default: "default",
  models: [
    { id: "claude-haiku-4-5", label: "Claude Haiku 4.5", family: "anthropic", description: "Fast", is_default: true },
    { id: "claude-sonnet-4-6", label: "Claude Sonnet 4.6", family: "anthropic", description: "Strong", is_default: false },
  ],
  aliases: [
    { id: "default", target: "claude-haiku-4-5", label: "Default · Claude Haiku 4.5", family: "anthropic", description: "Fast" },
  ],
};

test("new chat is session 'new', exposes model picker props and no startup suggestions", () => {
  let s = assistantReducer(init(), { type: "models-loaded", payload: MODELS_PAYLOAD });
  s = assistantReducer(s, { type: "pick-model", modelId: "claude-sonnet-4-6" });
  const v = selectView(s, "new");
  assert.equal(v.session, "new");
  assert.equal(v.conversation.turns.length, 0);
  assert.equal(v.composer.suggestions.length, 0);
  assert.equal(v.composer.selectedModelId, "claude-sonnet-4-6");
  assert.equal(v.composer.selectedModelLabel, "Claude Sonnet 4.6");
  assert.equal(v.composer.models.length, 3);
  assert.equal(v.demoLabel, "Claude Sonnet 4.6");
});

test("valid cv_ conversation ids are recognized even before fetch completes", () => {
  const cv = "cv_" + "a".repeat(32);
  assert.equal(chatExists(init(), cv), true);
  assert.equal(chatExists(init(), "not-a-chat"), false);
});

test("conversations-loaded groups chats by date and supports sidebar search", () => {
  const now = Date.parse("2026-12-04T12:00:00Z");
  const cv1 = "cv_" + "1".repeat(32);
  const cv2 = "cv_" + "2".repeat(32);
  let s = assistantReducer(init(), {
    type: "conversations-loaded",
    nowMs: now,
    conversations: [
      { id: cv1, title: "Scrap losses", updated_at: "2026-12-04T10:00:00Z" },
      { id: cv2, title: "Downtime check", updated_at: "2026-12-03T10:00:00Z" },
    ],
  });
  let side = selectView(s, cv1).sidebar;
  assert.equal(side.recents[0].when, "Today");
  assert.equal(side.recents[0].chats[0].current, true);
  assert.equal(side.recents[1].when, "Yesterday");

  s = assistantReducer(s, { type: "search", query: "scrap" });
  side = selectView(s, cv1).sidebar;
  assert.equal(side.recents.length, 1);
  assert.equal(side.recents[0].chats[0].id, cv1);

  s = assistantReducer(s, { type: "search", query: "zzz-none" });
  assert.equal(selectView(s, cv1).sidebar.noMatch, true);
});

test("loaded conversation turns and artifacts populate selectView and selectedArtifactIdFor", () => {
  const cv = "cv_" + "3".repeat(32);
  const s = assistantReducer(init(), {
    type: "conversation-loaded",
    conversation: {
      id: cv,
      title: "Scrap Q",
      updated_at: "2026-12-04T10:00:00Z",
      messages: [
        { id: "u1", role: "user", text: "Top scrap?" },
        {
          id: "a1",
          role: "assistant",
          text: "Edge trim.",
          steps: [{ id: "s1", label: "Ranking scrap", done: true }],
          table: { head: ["Cause", "EUR"], rows: [["Edge", "€50k"]] },
          sources: [{ label: "Scrap", to: "/aladdin-v2/scrap" }],
        },
      ],
    },
  });
  const v = selectView(s, cv);
  assert.equal(v.session, "standalone");
  assert.equal(v.conversation.turns.length, 1);
  assert.equal(v.conversation.artifacts.length, 2);
  assert.equal(selectedArtifactIdFor(s, cv), "a1-table");
});

test("projects scope sidebar chats and migrate chatProjects on stream-started", () => {
  const cv = "cv_" + "4".repeat(32);
  let s = assistantReducer(init(), {
    type: "create-project",
    id: "prj_1",
    name: "Scrap Audit",
    description: "Delfzijl Q4",
    instructions: "Focus on trim",
  });
  s = assistantReducer(s, {
    type: "send-start",
    chatId: "pending_t1",
    turnId: "t1",
    text: "Check trim",
    projectId: "prj_1",
  });
  assert.equal(s.chatProjects.pending_t1, "prj_1");

  s = assistantReducer(s, {
    type: "stream-started",
    tempChatId: "pending_t1",
    conversationId: cv,
    turnId: "t1",
  });
  assert.equal(s.chatProjects[cv], "prj_1");
  assert.equal(s.chatProjects.pending_t1, undefined);

  const v = selectView(s, cv, { projectId: "prj_1" });
  assert.equal(v.session, "project");
  assert.equal(v.conversation.projectName, "Scrap Audit");
  assert.equal(v.sidebar.recents.length, 1);
  assert.equal(v.sidebar.recents[0].chats[0].id, cv);
});

test("upload-project-files, remove-project-file, and delete-project manage projectFiles", () => {
  let s = assistantReducer(init(), { type: "create-project", id: "prj_2", name: "Cost Docs" });
  s = assistantReducer(s, {
    type: "upload-project-files",
    projectId: "prj_2",
    files: [{ id: "pf_1", name: "report.pdf", size: 2048, type: "application/pdf", uploadedAt: "2026-12-19T00:00:00Z" }],
  });
  assert.equal(s.projectFiles.prj_2.length, 1);
  assert.equal(s.projectFiles.prj_2[0].name, "report.pdf");

  s = assistantReducer(s, { type: "remove-project-file", projectId: "prj_2", fileId: "pf_1" });
  assert.equal(s.projectFiles.prj_2.length, 0);

  s = assistantReducer(s, {
    type: "upload-project-files",
    projectId: "prj_2",
    files: [{ id: "pf_2", name: "notes.txt", size: 128, type: "text/plain", uploadedAt: "2026-12-19T00:00:00Z" }],
  });
  s = assistantReducer(s, { type: "delete-project", projectId: "prj_2" });
  assert.equal(s.projectFiles.prj_2, undefined);
});
