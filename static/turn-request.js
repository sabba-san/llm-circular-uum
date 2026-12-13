// One /api/ask request per conversation turn: owns cancellation, the timeout and the
// thread it belongs to, and always resolves (never rejects) to a status the UI can render.
(function (root) {
  "use strict";

  const DEFAULT_TIMEOUT_MS = 60000;

  function readJsonOrNull(res) {
    return res.json().then(
      (body) => body,
      () => null,
    );
  }

  // request: { query, scope, filterActive, previousQuery, previousAnswer, threadId, formContext? }
  // options: { fetchImpl, timeoutMs }
  // Resolves to { status: "ok", data } | { status: "http_error", httpStatus, error }
  //   | { status: "network_error", error } | { status: "timeout" } | { status: "cancelled" }
  function startTurn(request, options) {
    const fetchImpl = options.fetchImpl;
    const timeoutMs = options.timeoutMs || DEFAULT_TIMEOUT_MS;
    const controller = new AbortController();
    let stopReason = "";

    const timer = setTimeout(() => {
      if (!stopReason) {
        stopReason = "timeout";
        controller.abort();
      }
    }, timeoutMs);

    // Start the request synchronously so a cancel() in the same tick aborts a live request.
    let response;
    try {
      response = Promise.resolve(
        fetchImpl("/api/ask", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            query: request.query,
            scope: request.scope,
            filter_active: request.filterActive,
            previous_query: request.previousQuery || "",
            previous_answer: request.previousAnswer || "",
            form_context: request.formContext || undefined,
          }),
          signal: controller.signal,
        }),
      );
    } catch (err) {
      response = Promise.reject(err);
    }

    const promise = response
      .then((res) =>
        readJsonOrNull(res).then((body) => {
          if (!res.ok) {
            return { status: "http_error", httpStatus: res.status, error: (body && body.error) || "" };
          }
          return { status: "ok", data: body || {} };
        }),
      )
      .catch((err) => {
        if (stopReason) return { status: stopReason };
        return { status: "network_error", error: String((err && err.message) || err) };
      })
      .then((result) => {
        clearTimeout(timer);
        // A cancel that lands after the network finished still wins: the caller has moved on.
        return stopReason === "cancelled" ? { status: "cancelled" } : result;
      });

    return {
      threadId: request.threadId,
      promise,
      cancel() {
        if (!stopReason) {
          stopReason = "cancelled";
          controller.abort();
        }
      },
    };
  }

  // A result may touch thread history and conversation state only if it succeeded
  // and the user is still in the thread the question was asked from.
  function isCommittable(turn, result, activeThreadId) {
    return result.status === "ok" && Boolean(activeThreadId) && turn.threadId === activeThreadId;
  }

  root.UUMTurnRequest = { startTurn, isCommittable, DEFAULT_TIMEOUT_MS };
})(globalThis);
