import assert from "node:assert/strict";
import test from "node:test";
import { PrimitiveStore, webURL } from "../../src/zen/primitive/PrimitiveBrowserData.mjs";

test("saved records require an absolute web address", () => {
  assert.equal(webURL("https://example.org/a?b=1#c"), "https://example.org/a?b=1#c");
  for (const value of [null, {}, "", "example.org", "about:preferences", "file:///", "mailto:a@example.org", "//example.org", "https://user:pass@example.org/"]) {
    assert.equal(webURL(value), null);
  }
});

test("typed addresses accept hosts and ports", () => {
  assert.equal(webURL("example.org/a", true), "https://example.org/a");
  assert.equal(webURL("localhost:8123/a", true), "https://localhost:8123/a");
  assert.equal(webURL("about:preferences", true), null);
});

test("private windows have disjoint data and layout settings", () => {
  const a = new PrimitiveStore();
  const b = new PrimitiveStore();
  a.write("notes", [{ text: "only here" }]);
  a.panelOpen = true;
  a.setSetting("panelWidth", 720);
  assert.deepEqual(b.read("notes", []), []);
  assert.equal(b.panelOpen, false);
  assert.equal(b.getSetting("panelWidth", 430), 430);
  const notes = a.read("notes", []);
  notes.length = 0;
  assert.equal(a.read("notes", []).length, 1);
});

test("normal windows preserve the existing pref representation", () => {
  const entries = new Map([["notes", '[{"text":"existing"}]'], ["mode", "notes"]]);
  const prefs = {};
  for (const type of ["Bool", "Int", "String"]) {
    prefs[`get${type}Pref`] = (key, fallback) => entries.get(key) ?? fallback;
    prefs[`set${type}Pref`] = (key, value) => entries.set(key, value);
  }
  const a = new PrimitiveStore(prefs);
  const b = new PrimitiveStore(prefs);
  assert.equal(a.temporary, false);
  assert.deepEqual(a.read("notes", []), [{ text: "existing" }]);
  a.panelOpen = true;
  a.setSetting("panelWidth", 600);
  a.write("notes", []);
  assert.equal(b.mode, "notes");
  assert.equal(b.panelOpen, true);
  assert.equal(b.getSetting("panelWidth", 430), 600);
  assert.equal(entries.get("notes"), "[]");
});
