import { test } from "node:test";
import assert from "node:assert/strict";
import { computeLayout } from "./layout.js";

test("wide screens open the history sidebar and keep artifacts inline", () => {
  const l = computeLayout(1400, null);
  assert.equal(l.sideOpen, true);
  assert.equal(l.artOverlay, false);
  assert.equal(l.stacked, false);
});

test("a 1440 screen (chat about 1090px wide) collapses the sidebar and keeps artifacts inline", () => {
  const l = computeLayout(1090, null);
  assert.equal(l.sideOpen, false);
  assert.equal(l.sideDefaultOpen, false);
  assert.equal(l.artOverlay, false);
});

test("manual open is honoured below the wide breakpoint, but then artifacts overlay", () => {
  const l = computeLayout(1100, "open");
  assert.equal(l.sideOpen, true);
  assert.equal(l.artOverlay, true, "sidebar + artifacts would leave the chat too narrow");
});

test("manual closed is honoured on wide screens", () => {
  const l = computeLayout(1500, "closed");
  assert.equal(l.sideOpen, false);
  assert.equal(l.artOverlay, false);
});

test("below 1000px artifacts always overlay", () => {
  assert.equal(computeLayout(900, null).artOverlay, true);
  assert.equal(computeLayout(900, "closed").artOverlay, true);
});

test("below 760px everything stacks and the sidebar stays visible", () => {
  const l = computeLayout(700, "closed");
  assert.equal(l.stacked, true);
  assert.equal(l.sideOpen, true);
  assert.equal(l.artOverlay, false);
});
