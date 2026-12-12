import { test } from "node:test";
import assert from "node:assert/strict";
import { loadAppFunctions } from "./extract-app-functions.mjs";

const { packageStepStatus, carryPackageValues, nextPackageStep } = loadAppFunctions(
  ["packageStepStatus", "carryPackageValues", "nextPackageStep"],
  {}
);

const PACKAGE = [
  { step: 1, doc_id: "A", current: false, carry: {} },
  { step: 2, doc_id: "B", current: true, carry: { A: { pi_name: "leader_name", email: "email" } } },
  { step: 3, doc_id: "C", current: false, carry: {} },
];

test("each step reads done, a percent, or not started from the drafts", () => {
  const drafts = {
    A: { values: { leader_name: "Aina" }, completion: 100 },
    B: { values: { pi_name: "Aina" }, completion: 40 },
    C: { values: {} },
  };
  const status = packageStepStatus(PACKAGE, drafts).map((s) => [s.doc_id, s.state, s.percent]);
  assert.deepEqual(status, [
    ["A", "done", 100],
    ["B", "partial", 40],
    ["C", "none", 0],
  ]);
});

test("carry fills only empty fields from the mapped source form", () => {
  const drafts = { A: { values: { leader_name: "Dr. Aina", email: "aina@uum.edu.my" } } };
  const result = carryPackageValues({ email: "typed@uum.edu.my" }, PACKAGE[1].carry, drafts);
  assert.deepEqual(result.values, { pi_name: "Dr. Aina" });
  assert.deepEqual(result.sources, ["A"]);
});

test("carry does nothing without a source draft", () => {
  assert.deepEqual(carryPackageValues({}, PACKAGE[1].carry, {}), { values: {}, sources: [] });
});

test("next step follows the current form and stops at the last one", () => {
  assert.equal(nextPackageStep(PACKAGE).doc_id, "C");
  assert.equal(nextPackageStep([{ step: 1, doc_id: "A", current: true }]), null);
});
