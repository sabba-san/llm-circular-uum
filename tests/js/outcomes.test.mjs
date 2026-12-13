import { test } from "node:test";
import assert from "node:assert/strict";
import { loadAppFunctions } from "./extract-app-functions.mjs";

function loadNotCovered(state) {
  return loadAppFunctions(["outcomeCardHtml", "recoveryButtonHtml", "renderNotCoveredCard"], {
    state,
    tr: (key, vars) => (vars ? `${key}:${vars.n}` : key),
    escapeHtml: (s) => String(s),
  }).renderNotCoveredCard;
}
const modes = (html) => [...html.matchAll(/data-recover="(\w+)"/g)].map((m) => m[1]);

test("not covered always offers browsing the catalog, even with no filters on", () => {
  const render = loadNotCovered({ filterActive: false, catalogStats: { total_documents: 736 }, catalogItems: [] });
  const html = render("<p>Not in the index.</p>", "All");
  assert.deepEqual(modes(html), ["browse"]);
  assert.match(html, /outcome\.browse:736/);
  assert.match(html, /<p>Not in the index\.<\/p>/);
});

test("not covered widens scope first, then historical, then browse", () => {
  const render = loadNotCovered({ filterActive: true, catalogStats: {}, catalogItems: [{}, {}] });
  const html = render("", "RMC");
  assert.deepEqual(modes(html), ["all", "historical", "browse"]);
  assert.equal((html.match(/is-primary/g) || []).length, 1);
});
