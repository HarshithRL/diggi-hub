import assert from "node:assert/strict";
import { describe, it } from "node:test";
import {
  activeCommandToken,
  extractMentions,
  filterCommandItems,
  parseSlashCommand,
} from "./composerCommands.js";

describe("composerCommands", () => {
  it("detects slash token at caret", () => {
    const text = "hello /mod";
    const tok = activeCommandToken(text, text.length);
    assert.equal(tok?.kind, "slash");
    assert.equal(tok?.query, "mod");
  });

  it("detects mention token", () => {
    const text = "use @pag";
    const tok = activeCommandToken(text, text.length);
    assert.equal(tok?.kind, "mention");
    assert.equal(tok?.query, "pag");
  });

  it("filters slash commands by query", () => {
    const tok = { kind: "slash", query: "hel", start: 0, end: 4 };
    const items = filterCommandItems(tok, {});
    assert.ok(items.some((i) => i.id === "help"));
    assert.equal(items.some((i) => i.id === "stop"), false);
  });

  it("extracts mentions and normalizes message text", () => {
    const { text, mentions } = extractMentions("Check @page:scrap for @scope:foo");
    assert.equal(text, "Check @page for @scope");
    assert.deepEqual(mentions, [
      { type: "page", value: "scrap" },
      { type: "scope", value: "foo" },
    ]);
  });

  it("parses slash-only commands", () => {
    assert.deepEqual(parseSlashCommand("/clear"), { id: "clear", arg: "" });
    assert.deepEqual(parseSlashCommand("/model pick"), { id: "model", arg: "pick" });
    assert.equal(parseSlashCommand("not a slash"), null);
  });
});