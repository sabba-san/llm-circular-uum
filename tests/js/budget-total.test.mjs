import { test } from "node:test";
import assert from "node:assert/strict";
import { loadAppFunctions } from "./extract-app-functions.mjs";

const { computeProgress, computeSupportingChecklist, voteBreakdownIssue } = loadAppFunctions(
  [
    "computeProgress",
    "computeSupportingChecklist",
    "extractVoteSubtotalJs",
    "voteBreakdownIssue",
    "evaluateVoteExpression",
    "findPlaceholderMatch",
    "isFormFieldRequired",
    "isConditionalFieldVisible",
    "isPlainRecord",
  ],
  {
    GRANT_VOTE_KEYS: ["vote_11000", "vote_21000", "vote_29000", "vote_35000"],
    PLACEHOLDER_VALUE_RE: /\b(?:xxx+|tbd)\b/i,
    tr: (key, vars) => {
      const v = vars || {};
      if (key === "budget.belowMin") {
        return `Budget total RM ${v.total} is below the RM ${v.min} minimum (${v.source} ${v.section}, PDF p. ${v.page}).`;
      }
      if (key === "budget.votCapExceeded") {
        return `Vot ${v.vot} is ${v.pct}% of the total; ${v.source} ${v.section}, PDF p. ${v.page} caps it at ${v.cap}%.`;
      }
      return `${key} ${JSON.stringify(v)}`;
    },
  }
);

const BUDGET_CFG = {
  max_rm: null,
  min_rm: 5000.0,
  min_ref: { source_code: "CIRC-RMC-165", section: "§5.1", page: 3 },
  vot_caps: {
    "21000": { ratio: 0.40, source_code: "CIRC-RMC-165", section: "§7.2(f)", page: 3 },
    "35000": { ratio: 0.40, source_code: "CIRC-RMC-165", section: "§7.7", page: 4 },
  },
};

const SCHEMA = {
  doc_id: "FORM-RMC-073",
  budget_ceiling: BUDGET_CFG,
  checklist: ["Item 1", "Item 2", "Item 3 Budget", "Item 4", "Item 5"],
  checklist_meta: [
    { index: 0, mode: "computed", rule: "sections_a_to_g" },
    { index: 1, mode: "computed", rule: "appendix_a" },
    { index: 2, mode: "computed", rule: "budget_rules" },
    { index: 3, mode: "computed", rule: "section_d" },
    { index: 4, mode: "manual", after_download: true, tag: "After download — signature & stamp" },
  ],
  sections: [
    {
      title: "Section F",
      fields: [
        { key: "vote_11000", label: "Vote 11000" },
        { key: "vote_21000", label: "Vote 21000" },
        { key: "vote_29000", label: "Vote 29000" },
        { key: "vote_35000", label: "Vote 35000" },
        { key: "requested_budget", label: "TOTAL", readonly: true, auto_sum_votes: true, required: true },
      ],
    },
  ],
};

const evalBudget = (values) => {
  const report = computeProgress(values, SCHEMA, "FORM-RMC-073");
  const cl = computeSupportingChecklist(report, SCHEMA, {});
  return { report, secF: report.sections[0], item3: cl.items[2] };
};

test("typed or supplied total with zero vot lines leaves Section F incomplete and item 3 unticked", () => {
  const { secF, item3 } = evalBudget({ requested_budget: "RM 22,500.00" });
  assert.equal(secF.isComplete, false);
  assert.equal(secF.requiredFilled, 0);
  assert.equal(secF.requiredTotal, 1);
  assert.equal(item3.checked, false);
});

test("RM 22,500 with valid vot split completes Section F and ticks checklist item 3", () => {
  const { secF, item3, report } = evalBudget({
    vote_11000: "1 GRA x RM 1,800 x 10 months = RM 18,000.00",
    vote_29000: "Scopus APC & proofreading = RM 4,500.00",
  });
  assert.equal(report.voteSum, 22500);
  assert.equal(secF.isComplete, true);
  assert.equal(secF.requiredFilled, 1);
  assert.equal(item3.checked, true);
});

test("RM 4,000 is below minimum, unticks item 3, and cites CIRC-RMC-165 §5.1, PDF p. 3", () => {
  const { report, secF, item3 } = evalBudget({
    vote_11000: "1 GRA x RM 1,000 x 4 months = RM 4,000.00",
  });
  assert.equal(secF.isComplete, false);
  assert.equal(secF.requiredFilled, 0);
  assert.equal(item3.checked, false);
  assert.match(report.warningByKey.requested_budget, /RM 4,000\.00.*RM 5,000\.00.*CIRC-RMC-165 §5\.1, PDF p\. 3/);
});

test("Vot 21000 at 50% unticks item 3 and cites CIRC-RMC-165 §7.2(f), PDF p. 3", () => {
  const { report, secF, item3 } = evalBudget({
    vote_11000: "1 GRA x RM 1,000 x 10 months = RM 10,000.00",
    vote_21000: "Fieldwork & conference travel = RM 10,000.00",
  });
  assert.equal(secF.isComplete, false);
  assert.equal(secF.requiredFilled, 0);
  assert.equal(item3.checked, false);
  assert.match(report.warningByKey.vote_21000, /Vot 21000 is 50% of the total; CIRC-RMC-165 §7\.2\(f\), PDF p\. 3 caps it at 40%/);
});

test("Vot 35000 above 40% unticks item 3 and cites CIRC-RMC-165 §7.7, PDF p. 4", () => {
  const { report, secF, item3 } = evalBudget({
    vote_11000: "1 GRA x RM 1,000 x 5 months = RM 5,000.00",
    vote_35000: "GPU server hardware = RM 5,000.00",
  });
  assert.equal(secF.isComplete, false);
  assert.equal(item3.checked, false);
  assert.match(report.warningByKey.vote_35000, /Vot 35000 is 50% of the total; CIRC-RMC-165 §7\.7, PDF p\. 4 caps it at 40%/);
});

test("no maximum ceiling check blocks large budgets with valid vot split", () => {
  const { secF, item3 } = evalBudget({
    vote_11000: "2 GRA x RM 2,000 x 12 months = RM 48,000.00",
    vote_29000: "Publication & editing = RM 12,000.00",
  });
  assert.equal(secF.isComplete, true);
  assert.equal(item3.checked, true);
});

test("a vote needs a calculation, and multiplied parts must add up", () => {
  assert.equal(voteBreakdownIssue("RM 1").key, "budget.voteNoCalc");
  assert.equal(voteBreakdownIssue("= RM 500").key, "budget.voteNoCalc");
  assert.equal(voteBreakdownIssue("1 GRA x RM 1,500 x 10 months = RM 15,000.00"), "");
  assert.equal(voteBreakdownIssue("Fieldwork travel & accommodation = RM 1,500.00"), "");
  assert.equal(voteBreakdownIssue("2 RA x RM 1,800 x 12 = RM 40,000").key, "budget.voteWrongCalc");
  assert.equal(evalBudget({ vote_11000: "RM 6,000" }).secF.isComplete, false);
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
