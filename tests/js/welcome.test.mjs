import { test } from "node:test";
import assert from "node:assert/strict";
import { loadAppFunctions } from "./extract-app-functions.mjs";

// Minimal DOM stand-ins: enough for appendTypedPrefix to build its nodes.
const fakeDocument = {
  createElement: (tag) => ({ tag, textContent: "" }),
  createTextNode: (text) => ({ tag: "#text", textContent: text }),
};
function fakeContainer() {
  return { children: [], textContent: "", append(...nodes) { this.children.push(...nodes); } };
}

test("suggestions bold the typed prefix, case-insensitively", () => {
  const { appendTypedPrefix } = loadAppFunctions(["appendTypedPrefix"], { document: fakeDocument });
  const el = fakeContainer();
  appendTypedPrefix(el, "How do I apply for a grant?", "how do i ");
  assert.deepEqual(
    el.children.map((n) => [n.tag, n.textContent]),
    [["strong", "How do I"], ["#text", " apply for a grant?"]],
  );
});

test("suggestions that do not start with the typed text stay plain", () => {
  const { appendTypedPrefix } = loadAppFunctions(["appendTypedPrefix"], { document: fakeDocument });
  const el = fakeContainer();
  appendTypedPrefix(el, "Borang tuntutan perjalanan", "grant");
  assert.equal(el.children.length, 0);
  assert.equal(el.textContent, "Borang tuntutan perjalanan");
});

test("typing suggestions start at 3 characters", () => {
  const starter = { title: "Research grant", query: "How do I apply for a research grant?", scope: "RMC" };
  const { buildAutoPredictSuggestions } = loadAppFunctions(["buildAutoPredictSuggestions"], {
    state: { activeScope: "All", catalogItems: [] },
    STARTERS: [starter],
    isMalayText: () => false,
    inferScopeBadge: () => "All",
  });
  assert.deepEqual(buildAutoPredictSuggestions("gr"), []);
  assert.equal(buildAutoPredictSuggestions("gra")[0].query, starter.query);
});

test("Share builds a public /?q= link and keeps a real scope only", () => {
  const { buildShareLink } = loadAppFunctions(["buildShareLink"], {
    window: { location: { origin: "https://uum.example" } },
  });
  assert.equal(buildShareLink("Syarat cuti & elaun?", "All"), "https://uum.example/?q=Syarat+cuti+%26+elaun%3F");
  assert.equal(buildShareLink("Grant", "RMC"), "https://uum.example/?q=Grant&scope=RMC");
});
