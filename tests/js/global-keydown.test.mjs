import { test } from "node:test";
import assert from "node:assert/strict";
import { loadAppFunctions } from "./extract-app-functions.mjs";

function setup({ modalOpen }) {
  const calls = [];
  const deps = {
    document: { querySelector: (sel) => (modalOpen && sel === '[aria-modal="true"]' ? {} : null) },
    dom: { sidebar: null, rightPane: null, queryInput: null },
    state: { activeView: "form" },
    isDesktopViewport: () => true,
    closeMobileSidebar: () => calls.push("closeMobileSidebar"),
    closeInspectorPane: () => calls.push("closeInspectorPane"),
    closeFormWorkspace: () => calls.push("closeFormWorkspace"),
    switchView: () => calls.push("switchView"),
  };
  const { handleGlobalKeydown } = loadAppFunctions(["handleGlobalKeydown"], deps);
  const event = { key: "Escape", target: { tagName: "BUTTON" }, preventDefault() {} };
  return { calls, press: () => handleGlobalKeydown(event) };
}

test("Escape with the pre-export dialog open leaves the Form Workspace open", () => {
  const { calls, press } = setup({ modalOpen: true });
  press();
  assert.deepEqual(calls, []);
});

test("Escape with no dialog open still closes the Form Workspace", () => {
  const { calls, press } = setup({ modalOpen: false });
  press();
  assert.deepEqual(calls, ["closeFormWorkspace"]);
});
