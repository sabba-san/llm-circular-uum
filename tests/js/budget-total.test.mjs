import { test } from "node:test";
import assert from "node:assert/strict";
import { loadAppFunctions } from "./extract-app-functions.mjs";

const { evaluateFormState } = loadAppFunctions(
  ["evaluateFormState", "extractVoteSubtotalJs", "findPlaceholderMatch", "isFormFieldRequired", "isPlainRecord"],
  {
    GRANT_VOTE_KEYS: ["vote_11000", "vote_21000"],
    PLACEHOLDER_VALUE_RE: /\b(?:xxx+|tbd)\b/i,
    tr: (key, vars) => `${key} ${JSON.stringify(vars || {})}`,
  }
);

const SCHEMA = {
  sections: [
    {
      title: "Section F",
      fields: [
        { key: "vote_11000", label: "Vote 11000" },
        { key: "vote_21000", label: "Vote 21000" },
        { key: "requested_budget", label: "TOTAL", required: true },
      ],
    },
  ],
};
const budgetOk = (values) => {
  const report = evaluateFormState("FORM-RMC-073", SCHEMA, values);
  return report.sections[0].status === "complete" && !report.warningByKey.requested_budget;
};

test("a typed total with no vote breakdown is not complete", () => {
  assert.equal(budgetOk({ requested_budget: "1" }), false);
  const report = evaluateFormState("FORM-RMC-073", SCHEMA, { requested_budget: "RM 1" });
  assert.match(report.warningByKey.requested_budget, /budget\.mismatch/);
});

test("a typed total that differs from the votes is not complete", () => {
  assert.equal(budgetOk({ vote_11000: "RM 1,000", vote_21000: "RM 500", requested_budget: "RM 1,000" }), false);
});

test("a matching total, or a blank total with votes, is complete", () => {
  assert.equal(budgetOk({ vote_11000: "RM 1,000", vote_21000: "travel = RM 500.50", requested_budget: "RM 1,500.50" }), true);
  assert.equal(budgetOk({ vote_11000: "RM 1,000", vote_21000: "RM 500" }), true);
});
