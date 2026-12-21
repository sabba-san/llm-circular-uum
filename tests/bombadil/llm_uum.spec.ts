import { always, eventually, next } from "@antithesishq/bombadil";
import {
  actions,
  extract,
  registerCustomAction,
} from "@antithesishq/bombadil/browser";
export {
  defaultActions,
  noUncaughtExceptions,
  noUnhandledPromiseRejections,
  noConsoleErrors,
} from "@antithesishq/bombadil/browser/defaults";

// ---------------------------------------------------------------------------
// Custom Domain Query Generator (alongside defaultActions)
// ---------------------------------------------------------------------------

const canSubmitDomainQuery = extract((state) => {
  const doc = state.document;
  if (doc.readyState !== "complete" && doc.readyState !== "interactive") {
    return false;
  }
  const hasSpinner = doc.querySelector(".spinner-inline") !== null;
  const submitBtn = doc.getElementById("btnSubmitQuery");
  const queryInput = doc.getElementById("queryInput");
  const isBtnReady = submitBtn instanceof HTMLButtonElement && !submitBtn.disabled;
  return !hasSpinner && Boolean(queryInput) && isBtnReady;
});

const runDomainQuery = registerCustomAction(
  "submitDomainQuery",
  async (document: Document, _window: Window, query: string) => {
    const viewSearch = document.getElementById("viewSearch");
    const navSearch = document.getElementById("navSearch");
    if (viewSearch?.classList.contains("hidden") && navSearch) {
      navSearch.click();
    }
    const input = document.getElementById("queryInput");
    const submitBtn = document.getElementById("btnSubmitQuery");
    if (
      input instanceof HTMLTextAreaElement &&
      submitBtn instanceof HTMLButtonElement &&
      !submitBtn.disabled
    ) {
      input.value = query;
      input.dispatchEvent(new Event("input", { bubbles: true }));
      submitBtn.click();
    }
  }
);

export const domainQueryActions = actions(() => {
  if (!canSubmitDomainQuery.current) return [];
  return [
    runDomainQuery("RMC 008"),
    runDomainQuery("cuti"),
    runDomainQuery("yuran"),
  ];
});

// ---------------------------------------------------------------------------
// State Extractors (mapped from FEATURE_MAP.md & static/app.js)
// ---------------------------------------------------------------------------

// Invariant 1 extractor: HTTP 5xx server errors across navigation & fetch resources
const httpServerErrorsCount = extract((state) => {
  const perf = state.window.performance;
  if (!perf || !("getEntriesByType" in perf)) return 0;

  let count5xx = 0;
  // SAFETY: getEntriesByType("navigation") returns PerformanceNavigationTiming entries per W3C Navigation Timing L2.
  const navEntries = perf.getEntriesByType("navigation") as PerformanceNavigationTiming[];
  for (const entry of navEntries) {
    if (entry.responseStatus !== undefined && entry.responseStatus >= 500) {
      count5xx += 1;
    }
  }
  // SAFETY: getEntriesByType("resource") returns PerformanceResourceTiming entries per W3C Resource Timing L2.
  const resEntries = perf.getEntriesByType("resource") as PerformanceResourceTiming[];
  for (const entry of resEntries) {
    // SAFETY: Chromium PerformanceResourceTiming entries expose an optional numeric responseStatus field.
    const status = (entry as PerformanceResourceTiming & { responseStatus?: number }).responseStatus;
    if (status !== undefined && status >= 500) {
      count5xx += 1;
    }
  }
  return count5xx;
});

// Invariant 2 extractor: true while search / follow-up pill request is in flight
const isSearchInFlight = extract((state) => {
  const doc = state.document;
  const hasSpinner = doc.querySelector(".spinner-inline") !== null;
  const submitBtn = doc.getElementById("btnSubmitQuery");
  const isBtnDisabled = submitBtn instanceof HTMLButtonElement && submitBtn.disabled;
  return hasSpinner || isBtnDisabled;
});

// Invariant 3 extractors: clicking .btn-inspect-doc on a reference card populates #rightPane
const inspectClicked = extract((state) => {
  const act = state.lastAction;
  if (!act || !(act instanceof Object) || !("Click" in act)) return false;
  const fp = act.Click.fingerprint;
  const text = (fp.textContent || "").trim();
  const hasRefCards = state.document.querySelectorAll("#refsCardsList .ref-card").length > 0;
  return hasRefCards && fp.tag === "button" && text.startsWith("Inspect");
});

const rightPaneViewerPopulated = extract((state) => {
  const doc = state.document;
  const rightPane = doc.getElementById("rightPane");
  const panelViewer = doc.getElementById("panelViewer");
  const viewerTitle = (doc.getElementById("viewerDocTitle")?.textContent || "").trim();
  const viewerBody = doc.getElementById("viewerBody");

  if (!rightPane || !panelViewer || !viewerBody) return false;
  const isExpanded = !rightPane.classList.contains("collapsed");
  const isViewerVisible = !panelViewer.classList.contains("hidden");
  const hasTitle =
    viewerTitle.length > 0 &&
    viewerTitle !== "Select a Reference Card" &&
    viewerTitle !== "Select a document to inspect";
  const hasBodyContent = viewerBody.childElementCount > 0;

  return isExpanded && isViewerVisible && hasTitle && hasBodyContent;
});

// Invariant 4 extractor: #viewSaved DOM vs localStorage["uum_saved_items"]
const savedStateConsistent = extract((state) => {
  const doc = state.document;
  const win = state.window;
  if (doc.readyState !== "complete" && doc.readyState !== "interactive") {
    return true;
  }

  let savedCount = 0;
  let pinnedCount = 0;
  try {
    const raw = win.localStorage.getItem("uum_saved_items");
    const parsed = raw ? JSON.parse(raw) : [];
    if (!Array.isArray(parsed)) return false;
    savedCount = parsed.length;
    // The Saved badge also counts pinned chats (sidebar bookmark → localStorage["uum_threads"]).
    const threads = JSON.parse(win.localStorage.getItem("uum_threads") || "[]");
    if (!Array.isArray(threads)) return false;
    pinnedCount = threads.filter((t) => t && t.pinned).length;
  } catch {
    return false;
  }

  const badgeEl = doc.getElementById("badgeSavedCount");
  if (!badgeEl) return true;

  const badgeCount = Number((badgeEl.textContent || "0").trim());
  if (badgeCount !== savedCount + pinnedCount) return false;

  const viewSaved = doc.getElementById("viewSaved");
  const savedListEl = doc.getElementById("savedList");
  const isViewSavedVisible = Boolean(viewSaved && !viewSaved.classList.contains("hidden"));

  if (isViewSavedVisible && savedListEl) {
    const domCardsCount = savedListEl.querySelectorAll(".catalog-item-card").length;
    const hasEmptyState = savedListEl.querySelector(".refs-empty-state") !== null;
    if (domCardsCount !== savedCount) return false;
    if (savedCount === 0 && !hasEmptyState) return false;
  }

  return true;
});

// ---------------------------------------------------------------------------
// 4 Core LTL Invariants
// ---------------------------------------------------------------------------

// Invariant 1: Zero uncaught JS console errors or HTTP 500s
// (Combined with re-exported noUncaughtExceptions, noUnhandledPromiseRejections, noConsoleErrors)
export const noHttpServerErrors = always(() => httpServerErrorsCount.current === 0);

// Invariant 2: Search and follow-up pills always settle (no stuck spinner)
export const searchAlwaysSettles = always(() =>
  isSearchInFlight.current
    ? eventually(() => !isSearchInFlight.current).within(20, "seconds")
    : true
);

// Invariant 3: Clicking a reference card (.btn-inspect-doc) populates #rightPane
export const clickingRefPopulatesRightPane = always(() =>
  inspectClicked.current
    ? next(eventually(() => rightPaneViewerPopulated.current).within(3, "seconds"))
    : true
);

// Invariant 4: Toggling Save keeps #viewSaved & localStorage["uum_saved_items"] consistent
export const savedLibraryConsistent = always(() => savedStateConsistent.current);
