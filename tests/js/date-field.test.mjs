import { test } from "node:test";
import assert from "node:assert/strict";
import { loadAppFunctions } from "./extract-app-functions.mjs";

const { dmyToIso, isoToDmy } = loadAppFunctions(["dmyToIso", "isoToDmy"], {});

test("DD/MM/YYYY round-trips through the date picker format", () => {
  assert.equal(dmyToIso("24/11/2026"), "2026-11-24");
  assert.equal(isoToDmy("2026-11-24"), "24/11/2026");
  assert.equal(isoToDmy(dmyToIso("01/03/2027")), "01/03/2027");
});

test("short and loosely typed dates still open in the picker", () => {
  assert.equal(dmyToIso("12/12/26"), "2026-12-12");
  assert.equal(dmyToIso("5.6.2001"), "2001-06-05");
  assert.equal(dmyToIso("2027-02-01"), "2027-02-01");
});

test("empty or impossible dates leave the picker empty", () => {
  assert.equal(dmyToIso(""), "");
  assert.equal(dmyToIso("31/02/2027"), "");
  assert.equal(dmyToIso("next week"), "");
  assert.equal(isoToDmy(""), "");
});
