import { test } from "node:test";
import assert from "node:assert/strict";
import { loadAppFunctions } from "./extract-app-functions.mjs";

function loadNewConversation(state) {
  const noop = () => {};
  const dom = {
    btnSubmitQuery: { disabled: true },
    turnsContainer: { replaceChildren: noop },
    welcomeHero: { classList: { remove: noop } },
    queryInput: { value: "draft" },
    rightPane: { classList: { add: noop } },
  };
  const fns = loadAppFunctions(["cancelPendingTurn", "startNewConversation"], {
    state,
    dom,
    resetViewerPlaceholder: noop,
    renderReferenceCards: noop,
    switchRightTab: noop,
    syncScopeControls: noop,
    renderThreadHistory: noop,
    switchView: noop,
  });
  return { dom, ...fns };
}

test("New Question cancels the pending request and unblocks the composer", () => {
  let cancelled = 0;
  const state = {
    activeThreadId: "th_old",
    lastQuery: "old question",
    isSubmitting: true,
    pendingTurn: { threadId: "th_old", cancel: () => { cancelled += 1; } },
  };
  const { dom, startNewConversation } = loadNewConversation(state);

  startNewConversation();

  assert.equal(cancelled, 1);
  assert.equal(state.pendingTurn, null);
  assert.equal(state.isSubmitting, false);
  assert.equal(dom.btnSubmitQuery.disabled, false);
  assert.equal(state.activeThreadId, null);
  assert.equal(state.lastQuery, "");
});

test("New Question with nothing pending still resets the conversation", () => {
  const state = { activeThreadId: "th_old", lastQuery: "old", isSubmitting: false, pendingTurn: null };
  const { startNewConversation } = loadNewConversation(state);
  startNewConversation();
  assert.equal(state.activeThreadId, null);
  assert.equal(state.lastQuery, "");
});
