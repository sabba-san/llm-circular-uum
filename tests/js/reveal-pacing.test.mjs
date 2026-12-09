import { test } from "node:test";
import assert from "node:assert/strict";
import { loadAppFunctions } from "./extract-app-functions.mjs";

const { revealCharsPerSecond } = loadAppFunctions(["revealCharsPerSecond"], { REVEAL_MAX_SECONDS: 1.2 });

test("a long answer finishes revealing within 1.2 seconds", () => {
  for (const totalChars of [500, 3000, 12000]) {
    assert.ok(totalChars / revealCharsPerSecond(totalChars) <= 1.2 + 1e-9, `${totalChars} chars`);
  }
});

test("a short answer still reveals at a readable pace instead of instantly", () => {
  assert.equal(revealCharsPerSecond(40), 85);
});
