import { test } from "node:test";
import assert from "node:assert/strict";
import { loadAppFunctions } from "./extract-app-functions.mjs";

const { evaluateFormState, voteBreakdownIssue } = loadAppFunctions(
  ["evaluateFormState", "extractVoteSubtotalJs", "voteBreakdownIssue", "evaluateVoteExpression", "findPlaceholderMatch", "isFormFieldRequired", "isPlainRecord"],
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
  assert.equal(budgetOk({ vote_11000: "GRA = RM 1,000", vote_21000: "Travel = RM 500", requested_budget: "RM 1,000" }), false);
});

test("a matching total, or a blank total with votes, is complete", () => {
  assert.equal(budgetOk({ vote_11000: "1 GRA x RM 100 x 10 months = RM 1,000", vote_21000: "travel = RM 500.50", requested_budget: "RM 1,500.50" }), true);
  assert.equal(budgetOk({ vote_11000: "1 GRA x RM 100 x 10 months = RM 1,000", vote_21000: "Travel = RM 500" }), true);
});

test("a vote needs a calculation, and multiplied parts must add up", () => {
  assert.equal(voteBreakdownIssue("RM 1").key, "budget.voteNoCalc");
  assert.equal(voteBreakdownIssue("= RM 500").key, "budget.voteNoCalc");
  assert.equal(voteBreakdownIssue("1 GRA x RM 1,500 x 10 months = RM 15,000.00"), "");
  assert.equal(voteBreakdownIssue("Fieldwork travel & accommodation = RM 1,500.00"), "");
  assert.equal(voteBreakdownIssue("2 RA x RM 1,800 x 12 = RM 40,000").key, "budget.voteWrongCalc");
  // A vote with a bare amount keeps the section incomplete even when the total matches it.
  assert.equal(budgetOk({ vote_11000: "RM 1", requested_budget: "RM 1" }), false);
});

test("plus sums in a vote must add up too", () => {
  assert.equal(voteBreakdownIssue("Flights RM 800 + hotel RM 700 = RM 1,500"), "");
  assert.equal(voteBreakdownIssue("2 x RM 400 + 3 nights x RM 200 = RM 1,400"), "");
  assert.equal(voteBreakdownIssue("RM 500 + RM 300 = RM 900").key, "budget.voteWrongCalc");
  assert.equal(voteBreakdownIssue("Flights + RM 300 = RM 800").key, "budget.voteNoCalc");
});

test("minus sums in a vote must add up, and hyphens in descriptions are not minus", () => {
  assert.equal(voteBreakdownIssue("Laptop RM 3,000 - discount RM 200 = RM 2,800"), "");
  assert.equal(voteBreakdownIssue("2 x RM 1,500 - RM 500 + RM 100 = RM 2,600"), "");
  assert.equal(voteBreakdownIssue("RM 1,000 - RM 200 = RM 900").key, "budget.voteWrongCalc");
  assert.equal(voteBreakdownIssue("KL - Penang return flight = RM 450"), "");
  assert.equal(voteBreakdownIssue("e-Pay fee = RM 10"), "");
});

test("division in a vote must work out, and rates or dates with / are not division", () => {
  assert.equal(voteBreakdownIssue("Shared server RM 3,000 / 2 universities = RM 1,500"), "");
  assert.equal(voteBreakdownIssue("RM 12,000 ÷ 12 months x 6 = RM 6,000"), "");
  assert.equal(voteBreakdownIssue("RM 3,000 / 3 = RM 1,500").key, "budget.voteWrongCalc");
  assert.equal(voteBreakdownIssue("RM 1,500 / 0 = RM 1,500").key, "budget.voteNoCalc");
  assert.equal(voteBreakdownIssue("1 GRA x RM 1,500/month x 10 months = RM 15,000"), "");
  assert.equal(voteBreakdownIssue("Rental 12/2025 to 06/2026 = RM 600"), "");
});

test("brackets in a vote are worked out first", () => {
  assert.equal(voteBreakdownIssue("(RM 100 + RM 50) x 2 = RM 300"), "");
  assert.equal(voteBreakdownIssue("Hotel (2 nights x RM 200 + RM 50 tax) x 3 trips = RM 1,350"), "");
  assert.equal(voteBreakdownIssue("RM 1,000 - (RM 200 + RM 100) = RM 700"), "");
  assert.equal(voteBreakdownIssue("(RM 3,000 - RM 600) / 2 = RM 1,200"), "");
  assert.equal(voteBreakdownIssue("(RM 100 + RM 50) x 2 = RM 250").key, "budget.voteWrongCalc");
  assert.equal(voteBreakdownIssue("(RM 100 + RM 50 x 2 = RM 300").key, "budget.voteNoCalc");
  assert.equal(voteBreakdownIssue("Laptop (Dell) RM 3,000 - discount RM 200 = RM 2,800"), "");
  assert.equal(voteBreakdownIssue("Laptop (Dell Latitude) = RM 3,000"), "");
});
