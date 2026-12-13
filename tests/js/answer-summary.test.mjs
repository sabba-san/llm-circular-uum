import { test } from "node:test";
import assert from "node:assert/strict";
import { loadAppFunctions } from "./extract-app-functions.mjs";

function isPlainRecord(value) {
  return Boolean(value) && Object.prototype.toString.call(value) === "[object Object]";
}

const { summarizeAnswer, compactAnswerContract, describeTurnError, answerSourcesLabel } = loadAppFunctions(
  ["compactCitation", "compactAnswerContract", "summarizeAnswer", "answerSourcesLabel", "describeTurnError"],
  { isPlainRecord, ANSWER_STATUSES: ["answered", "abstained", "clarify", "offline", "system"] },
);

const SIX_SOURCES = [{}, {}, {}, {}, {}, {}];

test("an abstained answer has no cited sources even though six were checked", () => {
  const summary = summarizeAnswer({ status: "abstained", citations: [], checked_count: 6, sources: SIX_SOURCES });
  assert.deepEqual(summary, { status: "abstained", citedIndexes: [], citedCount: 0, checkedCount: 6, degraded: false });
});

test("a grounded answer lists each cited source once, in citation order", () => {
  const summary = summarizeAnswer({
    status: "answered",
    citations: [
      { n: 3, source_index: 2, page: 4 },
      { n: 1, source_index: 0, page: null },
      { n: 3, source_index: 2, page: 5 },
      { n: 9, source_index: 8, page: null },
    ],
    checked_count: 6,
    sources: SIX_SOURCES,
  });
  assert.deepEqual(summary.citedIndexes, [2, 0]);
  assert.equal(summary.citedCount, 2);
  assert.equal(summary.checkedCount, 6);
});

test("offline answers are flagged degraded", () => {
  const summary = summarizeAnswer({ status: "offline", degraded: true, citations: [{ n: 1, source_index: 0, page: 1 }], sources: [{}] });
  assert.equal(summary.status, "offline");
  assert.equal(summary.degraded, true);
});

test("system answers have nothing to cite", () => {
  const summary = summarizeAnswer({ provider: "System Guide", is_system_info: true, sources: [] });
  assert.equal(summary.status, "system");
  assert.equal(summary.checkedCount, 0);
});

test("turns saved before the answer contract keep the old behaviour: every source counts as cited", () => {
  const legacy = summarizeAnswer({ answer: "x", provider: "Google Gemini", sources: [{}, {}] });
  assert.deepEqual(legacy, { status: "answered", citedIndexes: [0, 1], citedCount: 2, checkedCount: 2, degraded: false });
  assert.equal(summarizeAnswer({ answer: "x", provider: "None", sources: [] }).status, "abstained");
});

test("compactAnswerContract keeps only well-formed contract fields", () => {
  assert.deepEqual(compactAnswerContract({ answer: "legacy" }), {});
  assert.deepEqual(compactAnswerContract({ status: "bogus", citations: [] }), {});
  assert.deepEqual(
    compactAnswerContract({
      status: "answered",
      citations: [{ n: 2, source_index: 1, page: 3, extra: "x" }, { n: "1", source_index: "0" }, null],
      cited_count: 1,
      checked_count: 6,
      degraded: 0,
    }),
    { status: "answered", citations: [{ n: 2, source_index: 1, page: 3 }], cited_count: 1, checked_count: 6, degraded: false },
  );
});

test("turn errors say what went wrong, in the question's language", () => {
  assert.match(describeTurnError({ status: "timeout" }, false).message, /taking too long/);
  assert.match(describeTurnError({ status: "timeout" }, true).message, /terlalu lama/);
  const server = describeTurnError({ status: "http_error", httpStatus: 500, error: "Search index unavailable" }, false);
  assert.match(server.message, /Search index unavailable/);
  assert.match(describeTurnError({ status: "http_error", httpStatus: 502, error: "" }, false).message, /502/);
  assert.match(describeTurnError({ status: "network_error" }, false).message, /Unable to reach/);
  assert.notEqual(describeTurnError({ status: "network_error" }, true).title, describeTurnError({ status: "network_error" }, false).title);
});

test("the answer header says how many sources were cited versus checked", () => {
  const cited = { status: "answered", citedCount: 2, checkedCount: 6 };
  assert.equal(answerSourcesLabel(cited, false), "2 cited · 6 checked");
  assert.equal(answerSourcesLabel(cited, true), "2 dipetik · 6 disemak");
  assert.equal(answerSourcesLabel({ status: "abstained", citedCount: 0, checkedCount: 6 }, false), "6 checked · none cover this");
  assert.equal(answerSourcesLabel({ status: "clarify", citedCount: 0, checkedCount: 6 }, false), "6 official documents checked");
});
