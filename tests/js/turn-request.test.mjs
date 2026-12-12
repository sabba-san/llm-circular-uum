import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

// Load the browser script exactly as the page does: a classic script that sets a global.
const SCRIPT = fileURLToPath(new URL("../../static/turn-request.js", import.meta.url));

function loadTurnRequest() {
  const sandbox = { AbortController, setTimeout, clearTimeout, JSON, Promise, Error, String };
  sandbox.globalThis = sandbox;
  vm.runInNewContext(readFileSync(SCRIPT, "utf8"), sandbox);
  return sandbox.UUMTurnRequest;
}

const REQUEST = { query: "What is RMC 008?", scope: "All", filterActive: true, previousQuery: "", threadId: "th_1" };

// A fetch that never answers on its own and rejects only when its signal aborts.
function hangingFetch(seen) {
  return (url, init) => {
    seen.push({ url, init });
    return new Promise((_resolve, reject) => {
      init.signal.addEventListener("abort", () => reject(new Error("aborted")));
    });
  };
}

function jsonResponse(status, body) {
  return { ok: status >= 200 && status < 300, status, json: () => Promise.resolve(body) };
}

test("posts the question to /api/ask with the previous query", async () => {
  const { startTurn } = loadTurnRequest();
  const seen = [];
  const turn = startTurn({ ...REQUEST, previousQuery: "earlier", previousAnswer: "earlier answer" }, {
    fetchImpl: (url, init) => {
      seen.push({ url, init });
      return Promise.resolve(jsonResponse(200, { answer: "ok" }));
    },
  });
  const result = await turn.promise;
  assert.equal(result.status, "ok");
  assert.equal(result.data.answer, "ok");
  assert.equal(seen[0].url, "/api/ask");
  assert.deepEqual(JSON.parse(seen[0].init.body), {
    query: "What is RMC 008?",
    scope: "All",
    filter_active: true,
    previous_query: "earlier",
    previous_answer: "earlier answer",
  });
  assert.equal(turn.threadId, "th_1");
});

test("cancel aborts the request and resolves as cancelled", async () => {
  const { startTurn } = loadTurnRequest();
  const seen = [];
  const turn = startTurn(REQUEST, { fetchImpl: hangingFetch(seen) });
  turn.cancel();
  const result = await turn.promise;
  assert.equal(result.status, "cancelled");
  assert.equal(seen[0].init.signal.aborted, true);
});

test("a hung request times out instead of blocking forever", async () => {
  const { startTurn } = loadTurnRequest();
  const turn = startTurn(REQUEST, { fetchImpl: hangingFetch([]), timeoutMs: 20 });
  const result = await turn.promise;
  assert.equal(result.status, "timeout");
});

test("cancel after the response arrived but before it was handled still reports cancelled", async () => {
  const { startTurn } = loadTurnRequest();
  const turn = startTurn(REQUEST, { fetchImpl: () => Promise.resolve(jsonResponse(200, { answer: "late" })) });
  turn.cancel();
  const result = await turn.promise;
  assert.equal(result.status, "cancelled");
});

test("an HTTP error keeps the server's error message", async () => {
  const { startTurn } = loadTurnRequest();
  const turn = startTurn(REQUEST, { fetchImpl: () => Promise.resolve(jsonResponse(500, { error: "Search index unavailable" })) });
  const result = await turn.promise;
  assert.equal(result.status, "http_error");
  assert.equal(result.httpStatus, 500);
  assert.equal(result.error, "Search index unavailable");
});

test("an HTTP error with a non-JSON body still resolves", async () => {
  const { startTurn } = loadTurnRequest();
  const badBody = { ok: false, status: 502, json: () => Promise.reject(new Error("not json")) };
  const result = await startTurn(REQUEST, { fetchImpl: () => Promise.resolve(badBody) }).promise;
  assert.equal(result.status, "http_error");
  assert.equal(result.httpStatus, 502);
  assert.equal(result.error, "");
});

test("a network failure resolves as network_error", async () => {
  const { startTurn } = loadTurnRequest();
  const result = await startTurn(REQUEST, { fetchImpl: () => Promise.reject(new Error("Failed to fetch")) }).promise;
  assert.equal(result.status, "network_error");
});

test("only an ok result for the still-active thread may be committed", () => {
  const { isCommittable } = loadTurnRequest();
  const turn = { threadId: "th_1" };
  assert.equal(isCommittable(turn, { status: "ok" }, "th_1"), true);
  assert.equal(isCommittable(turn, { status: "ok" }, null), false);
  assert.equal(isCommittable(turn, { status: "ok" }, "th_2"), false);
  assert.equal(isCommittable(turn, { status: "cancelled" }, "th_1"), false);
  assert.equal(isCommittable(turn, { status: "timeout" }, "th_1"), false);
});

test("a question asked from a form carries the form context", async () => {
  const { startTurn } = loadTurnRequest();
  const seen = [];
  const formContext = { doc_id: "FORM-RMC-073", section_title: "Section F", field_labels: ["Vote 35000"] };
  const turn = startTurn({ ...REQUEST, formContext }, {
    fetchImpl: (url, init) => {
      seen.push(init);
      return Promise.resolve(jsonResponse(200, { answer: "ok" }));
    },
  });
  await turn.promise;
  assert.deepEqual(JSON.parse(seen[0].body).form_context, formContext);
});
