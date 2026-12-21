import { test } from "node:test";
import assert from "node:assert/strict";
import { loadAppFunctions } from "./extract-app-functions.mjs";

function fakeStorage() {
  const data = new Map();
  return {
    data,
    getItem: (k) => (data.has(k) ? data.get(k) : null),
    setItem: (k, v) => data.set(k, String(v)),
    removeItem: (k) => data.delete(k),
  };
}

function setup() {
  const localStorage = fakeStorage();
  const sessionStorage = fakeStorage();
  const fns = loadAppFunctions(
    ["isGuestPrivateKey", "splitGuestPrivateDraft", "writeGuestDraftStores", "loadStoredFormDrafts", "isPlainRecord"],
    {
      localStorage,
      sessionStorage,
      FORM_DRAFTS_KEY: "uum_form_drafts",
      FORM_DRAFTS_PRIVATE_KEY: "uum_form_drafts_private",
      FORM_DRAFT_MAX_AGE_MS: 7 * 24 * 60 * 60 * 1000,
    }
  );
  return { ...fns, localStorage, sessionStorage };
}

const DRAFT = {
  values: {
    project_title: "AI for UUM",
    ic_no: "900101-02-5678",
    phone: "012-0000000",
    office_phone: "04-0000000",
    email: "pi@uum.edu.my",
    staff_id: "5698",
    bank_account_no: "1234567890",
  },
  contextNote: "IC 900101-02-5678, bank 1234567890",
  expertLeaderStaffId: "5698",
  expertTrackStats: { staffId: "5698", projCount: 2 },
  updatedAt: Date.now(),
};

test("guest drafts: private fields, notes and Staff ID never reach localStorage", () => {
  const { writeGuestDraftStores, localStorage, sessionStorage } = setup();
  assert.equal(writeGuestDraftStores({ "FORM-RMC-073": structuredClone(DRAFT) }), true);
  const local = localStorage.getItem("uum_form_drafts");
  for (const secret of ["900101-02-5678", "012-0000000", "04-0000000", "pi@uum.edu.my", "5698", "1234567890"]) {
    assert.ok(!local.includes(secret), `localStorage leaked ${secret}`);
  }
  assert.ok(local.includes("AI for UUM"));
  const session = sessionStorage.getItem("uum_form_drafts_private");
  assert.ok(session.includes("900101-02-5678") && session.includes("1234567890"));
});

test("guest drafts: reload in the same tab restores private fields; a new tab does not", () => {
  const { writeGuestDraftStores, loadStoredFormDrafts, sessionStorage } = setup();
  writeGuestDraftStores({ "FORM-RMC-073": structuredClone(DRAFT) });
  const sameTab = loadStoredFormDrafts()["FORM-RMC-073"];
  assert.equal(sameTab.values.ic_no, "900101-02-5678");
  assert.equal(sameTab.contextNote, DRAFT.contextNote);
  assert.equal(sameTab.expertLeaderStaffId, "5698");

  sessionStorage.data.clear(); // tab closed
  const newTab = loadStoredFormDrafts()["FORM-RMC-073"];
  assert.equal(newTab.values.project_title, "AI for UUM");
  assert.equal(newTab.values.ic_no, undefined);
  assert.equal(newTab.contextNote, "");
});

test("guest drafts: old drafts with private fields in localStorage are moved out on load", () => {
  const { loadStoredFormDrafts, localStorage, sessionStorage } = setup();
  localStorage.setItem(
    "uum_form_drafts",
    JSON.stringify({ v: 1, drafts: { "FORM-RMC-073": { updatedAt: Date.now(), data: structuredClone(DRAFT) } } })
  );
  const loaded = loadStoredFormDrafts()["FORM-RMC-073"];
  assert.equal(loaded.values.ic_no, "900101-02-5678");
  assert.ok(!localStorage.getItem("uum_form_drafts").includes("900101-02-5678"));
  assert.ok(sessionStorage.getItem("uum_form_drafts_private").includes("900101-02-5678"));
});

test("guest drafts: label-derived keys of converted forms are private too", () => {
  const { isGuestPrivateKey } = setup();
  for (const k of ["f02_phone_no", "f03_matric_no", "f04_email", "f02_no_passport", "f05_kad_pengenalan_passport_no",
    "f09_alamat_rumah_home_address", "f09_nombor_telefon", "f06_emel_email", "ic_no", "bank_account_no", "staff_id"]) {
    assert.ok(isGuestPrivateKey(k), `${k} should be private`);
  }
  for (const k of ["f01_name", "f05_school", "f06_intake_session", "project_title", "f08_date", "f07_signature"]) {
    assert.ok(!isGuestPrivateKey(k), `${k} should be shared`);
  }
});

test("guest drafts: another tab's save does not drop this tab's private-only draft", () => {
  const { writeGuestDraftStores, loadStoredFormDrafts, sessionStorage } = setup();
  writeGuestDraftStores({ X: { values: { f02_phone_no: "012-1111111" }, updatedAt: Date.now() } });
  const tabA = structuredClone(Object.fromEntries(sessionStorage.data));
  sessionStorage.data.clear(); // tab B has its own, empty sessionStorage
  const tabB = loadStoredFormDrafts();
  tabB.Y = { values: { project_title: "Y" }, updatedAt: Date.now() };
  writeGuestDraftStores(tabB);
  for (const [k, v] of Object.entries(tabA)) sessionStorage.data.set(k, v); // back in tab A, storage event reload
  assert.equal(loadStoredFormDrafts().X.values.f02_phone_no, "012-1111111");
});
