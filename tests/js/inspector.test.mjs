import { test } from "node:test";
import assert from "node:assert/strict";
import { loadAppFunctions } from "./extract-app-functions.mjs";

function fakeElement() {
  return { textContent: "", classList: { remove() {} } };
}

function loadInspector() {
  const dom = {
    rightPane: fakeElement(),
    viewerDocTitle: fakeElement(),
    viewerDocSub: fakeElement(),
    mobileInspectorCode: fakeElement(),
  };
  const state = {};
  const fns = loadAppFunctions(["renderViewerHeader", "openDocumentInInspector"], {
    dom,
    state,
    highlightReferenceCard: () => {},
    markActiveCitation: () => {},
    syncHeaderUI: () => {},
    switchRightTab: () => {},
  });
  return { dom, state, open: fns.openDocumentInInspector };
}

test("opens a document that has a reference code", () => {
  const { dom, state, open } = loadInspector();
  open({ doc_id: "CIRC-BEN-018", code: "PB 10/2026", title: "Travel", page_number: 4 }, 0);
  assert.equal(dom.mobileInspectorCode.textContent, "PB 10/2026 · p.4");
  assert.equal(state.currentDocInViewer.doc_id, "CIRC-BEN-018");
});

test("opens a document with no code or circular_ref_no, falling back to its doc_id", () => {
  const { dom, open } = loadInspector();
  open({ doc_id: "CDOC-123", title: "Handbook" }, 0);
  assert.equal(dom.mobileInspectorCode.textContent, "CDOC-123 · p.1");
  assert.equal(dom.viewerDocTitle.textContent, "Handbook");
});

// Fake pill: class list plus attributes, enough for markActiveCitation.
function fakePill(srcIdx) {
  const classes = new Set();
  const attrs = {};
  return {
    srcIdx,
    classList: { add: (c) => classes.add(c), remove: (c) => classes.delete(c), has: (c) => classes.has(c) },
    setAttribute: (k, v) => { attrs[k] = v; },
    removeAttribute: (k) => { delete attrs[k]; },
    attrs,
  };
}
function fakeTurn(pills) {
  return { querySelectorAll: (sel) => pills.filter((p) => sel.includes(`"${p.srcIdx}"`)) };
}

test("only the open source's citation pill turns gold", () => {
  const older = [fakePill(0)];
  const latest = [fakePill(0), fakePill(1), fakePill(1)];
  const all = [...older, ...latest];
  const turns = [fakeTurn(older), fakeTurn(latest)];
  const dom = {
    turnsContainer: {
      querySelectorAll: (sel) =>
        sel === ".turn-assistant" ? turns : all.filter((p) => p.classList.has("is-active")),
    },
  };
  const { markActiveCitation } = loadAppFunctions(["markActiveCitation"], { dom });

  markActiveCitation(1);
  assert.deepEqual(all.map((p) => p.classList.has("is-active")), [false, false, true, true]);
  assert.equal(latest[1].attrs["aria-current"], "true");

  markActiveCitation(0, turns[0]);
  assert.deepEqual(all.map((p) => p.classList.has("is-active")), [true, false, false, false]);

  markActiveCitation(null);
  assert.equal(all.some((p) => p.classList.has("is-active")), false);
});
