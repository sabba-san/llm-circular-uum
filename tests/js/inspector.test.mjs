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
