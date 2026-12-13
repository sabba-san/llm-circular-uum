import { test } from "node:test";
import assert from "node:assert/strict";
import { loadAppFunctions } from "./extract-app-functions.mjs";

const { mergeAutofillValues } = loadAppFunctions(["mergeAutofillValues"], {});

test("Auto-Fill keeps what the user typed and fills empty fields", () => {
  const result = mergeAutofillValues(
    { leader_name: "Dr. Aina", school: "" },
    { leader_name: "Nurul Aina", school: "School of Computing", email: "a@uum.edu.my" },
    {}
  );
  assert.deepEqual(result.applied.sort(), ["email", "school"]);
  assert.deepEqual(result.kept, ["leader_name"]);
});

test("Auto-Fill may replace its own earlier, unedited value", () => {
  const result = mergeAutofillValues({ school: "SOC" }, { school: "School of Computing" }, { school: true });
  assert.deepEqual(result.applied, ["school"]);
  assert.deepEqual(result.kept, []);
});

test("Same or empty suggestions change nothing", () => {
  const result = mergeAutofillValues({ school: "SOC" }, { school: "SOC", email: "  " }, {});
  assert.deepEqual(result, { applied: [], kept: [] });
});
