import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { loadAppFunctions } from "./extract-app-functions.mjs";

const { computeProgress, computeSupportingChecklist } = loadAppFunctions(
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
    GRANT_VOTE_KEYS: [
      "vote_11000",
      "vote_21000",
      "vote_24000",
      "vote_27000",
      "vote_28000",
      "vote_29000",
      "vote_35000",
    ],
    PLACEHOLDER_VALUE_RE: /\b(?:xxx+|tbd)\b/i,
    tr: (key, vars) => {
      const v = vars || {};
      if (key === "form.afterDownloadTag") return "After download — signature & stamp";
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

const RMC_SCHEMA = {
  doc_id: "FORM-RMC-073",
  budget_ceiling: {
    max_rm: null,
    min_rm: 5000.0,
    min_ref: { source_code: "CIRC-RMC-165", section: "§5.1", page: 3 },
    vot_caps: {
      "21000": { ratio: 0.40, source_code: "CIRC-RMC-165", section: "§7.2(f)", page: 3 },
      "35000": { ratio: 0.40, source_code: "CIRC-RMC-165", section: "§7.7", page: 4 },
    },
  },
  checklist: [
    "Completed official University Grant Application Form (Sections A–G)",
    "Enclosed Appendix A: Full Research Proposal, Flow Chart & Milestone Gantt Chart",
    "Detailed Budget Breakdown by Vot",
    "3-Year Track Record of Grants & Indexed Publications",
    "Dean / Director of CoE Endorsement & Official Stamp (Section H)",
  ],
  checklist_meta: [
    { index: 0, mode: "computed", rule: "sections_a_to_g" },
    { index: 1, mode: "computed", rule: "appendix_a" },
    { index: 2, mode: "computed", rule: "budget_rules" },
    { index: 3, mode: "computed", rule: "section_d" },
    { index: 4, mode: "manual", after_download: true, tag: "After download — signature & stamp" },
  ],
  sections: [
    {
      title: "Section A & B",
      fields: [
        { key: "project_title", label: "Title", required: true },
        { key: "leader_name", label: "Leader", required: true },
        { key: "staff_id", label: "Staff ID", required: true },
        { key: "school", label: "School", required: true },
        { key: "ic_no", label: "IC", required: true },
        { key: "employment_status", label: "Status", required: true },
        {
          key: "retirement_date",
          label: "Expected Retirement Date",
          required_if: { key: "employment_status", in: ["Permanent / Tetap"] },
          conditional_group: { id: "employment_date", label: "Retirement / contract date", jump_key: "employment_status" },
        },
        {
          key: "contract_expiry_date",
          label: "Contract Expiry Date",
          required_if: { key: "employment_status", in: ["Contract / Kontrak"] },
          conditional_group: { id: "employment_date", label: "Retirement / contract date", jump_key: "employment_status" },
        },
        { key: "position", label: "Position", required: true },
        { key: "phone", label: "Phone", required: true },
        { key: "office_phone", label: "Office No." },
        { key: "fax", label: "Fax", optional_tag: true },
        { key: "email", label: "Email", required: true },
      ],
    },
    {
      title: "Section C",
      fields: [
        { key: "research_category", label: "Category", required: true },
        { key: "niche_area", label: "Niche", required: true },
        { key: "for_code", label: "FOR", required: true },
        { key: "soe_code", label: "SOE", required: true },
        { key: "duration_months", label: "Duration", required: true },
        { key: "duration_from", label: "From", required: true },
        { key: "duration_to", label: "To", required: true },
        { key: "target_journal", label: "Journal" },
        { key: "co_researchers_rows", label: "Co-Researchers" },
      ],
    },
    {
      title: "Section D",
      fields: [
        { key: "grant_track_rows", label: "D(i) Research Projects", required: true },
        { key: "publication_rows", label: "D(ii) Academic Publications", required: true },
      ],
    },
    {
      title: "Section E",
      fields: [
        { key: "proposal_executive_summary", label: "Executive Summary" },
        { key: "research_background", label: "E(a) Background", required: true },
        { key: "research_objectives", label: "E(b) Objectives", required: true },
        { key: "research_methodology", label: "E(c) Methodology", required: true },
        { key: "proposal_flowchart", label: "E(c) Flow Chart", required: true },
        { key: "gantt_milestones_rows", label: "E(c) Gantt Chart", required: true },
        { key: "expected_results", label: "E(d) Expected Results", required: true },
        { key: "proposal_references", label: "References" },
      ],
    },
    {
      title: "Section F",
      fields: [
        { key: "vote_11000", label: "Vote 11000" },
        { key: "vote_21000", label: "Vote 21000" },
        { key: "vote_24000", label: "Vote 24000" },
        { key: "vote_27000", label: "Vote 27000" },
        { key: "vote_28000", label: "Vote 28000" },
        { key: "vote_29000", label: "Vote 29000" },
        { key: "vote_35000", label: "Vote 35000" },
        { key: "requested_budget", label: "TOTAL", readonly: true, auto_sum_votes: true, required: true },
      ],
    },
    {
      title: "Section G",
      fields: [
        { key: "declaration_accurate", label: "Declaration", required: true },
        { key: "other_grants_details", label: "Other Grants" },
        { key: "declaration_date", label: "Date", required: true },
        { key: "include_full_appendix", label: "Output Mode" },
      ],
    },
  ],
};

const FULL_VALUES = {
  project_title: "Bilingual Circular Search",
  leader_name: "Dr. Ahmad Faiz",
  staff_id: "4821",
  school: "SOC",
  ic_no: "900101-02-5678",
  employment_status: "Permanent / Tetap",
  retirement_date: "01/01/2045",
  position: "Senior Lecturer",
  phone: "012-3456789",
  email: "faiz@uum.edu.my",
  research_category: "Science and Technology",
  niche_area: "Smart Digital Opportunities",
  for_code: "F1020104",
  soe_code: "S2010200",
  duration_months: "12 Months",
  duration_from: "01/01/2027",
  duration_to: "31/12/2027",
  grant_track_rows: "Tiada",
  publication_rows: "None",
  research_background: "Research gap and literature review.",
  research_objectives: "i) Design and evaluate RAG.",
  research_methodology: "Empirical evaluation.",
  proposal_flowchart: "Stage 1 -> Stage 2",
  gantt_milestones_rows: "Literature Review | Matrix | Q1",
  expected_results: "2 Scopus papers.",
  vote_11000: "1 GRA x RM 1,800 x 10 months = RM 18,000.00",
  vote_29000: "Proofreading & APC = RM 4,500.00",
  declaration_accurate: "Yes",
  declaration_date: "14/12/2026",
};

test("overall required total equals sum of section rows (28) and stays identical across employment status states", () => {
  const before = computeProgress({}, RMC_SCHEMA, "FORM-RMC-073");
  assert.equal(before.requiredTotal, 28);
  assert.equal(before.visibleByKey.retirement_date, false);
  assert.equal(before.visibleByKey.contract_expiry_date, false);
  assert.equal(
    before.sections.reduce((acc, s) => acc + s.requiredTotal, 0),
    before.requiredTotal
  );

  const perm = computeProgress({ employment_status: "Permanent / Tetap" }, RMC_SCHEMA, "FORM-RMC-073");
  assert.equal(perm.requiredTotal, 28);
  assert.equal(perm.visibleByKey.retirement_date, true);
  assert.equal(perm.visibleByKey.contract_expiry_date, false);

  const contract = computeProgress({ employment_status: "Contract / Kontrak" }, RMC_SCHEMA, "FORM-RMC-073");
  assert.equal(contract.requiredTotal, 28);
  assert.equal(contract.visibleByKey.retirement_date, false);
  assert.equal(contract.visibleByKey.contract_expiry_date, true);
});

test("invariant: checklist items 2, 3, and 4 ticked iff sections E, F, and D are complete", () => {
  const states = [
    {},
    FULL_VALUES,
    { ...FULL_VALUES, proposal_flowchart: "" },
    { ...FULL_VALUES, gantt_milestones_rows: "" },
    { ...FULL_VALUES, grant_track_rows: "" },
    { ...FULL_VALUES, publication_rows: "" },
    { ...FULL_VALUES, vote_11000: "", vote_29000: "", requested_budget: "RM 22,500.00" },
    { ...FULL_VALUES, vote_11000: "1 GRA x RM 1,000 x 4 months = RM 4,000.00", vote_29000: "" },
    { ...FULL_VALUES, vote_11000: "1 GRA x RM 1,000 x 10 months = RM 10,000.00", vote_21000: "Travel = RM 10,000.00", vote_29000: "" },
  ];

  for (const vals of states) {
    const progress = computeProgress(vals, RMC_SCHEMA, "FORM-RMC-073");
    const cl = computeSupportingChecklist(progress, RMC_SCHEMA, {});
    const secD = progress.sections[2];
    const secE = progress.sections[3];
    const secF = progress.sections[4];

    assert.equal(cl.totalCount, 5);
    assert.equal(cl.items[0].checked, progress.ready);
    assert.equal(cl.items[1].checked, secE.isComplete);
    assert.equal(cl.items[2].checked, secF.isComplete);
    assert.equal(cl.items[3].checked, secD.isComplete);
    assert.equal(cl.items[4].afterDownload, true);
    assert.equal(cl.items[4].blocking, false);
    assert.equal(cl.items[4].tag, "After download — signature & stamp");
  }
});

test("clearing one Section D field unticks checklist item 4", () => {
  const full = computeProgress(FULL_VALUES, RMC_SCHEMA, "FORM-RMC-073");
  const clFull = computeSupportingChecklist(full, RMC_SCHEMA, {});
  assert.equal(clFull.items[3].checked, true);

  const partialD = computeProgress({ ...FULL_VALUES, publication_rows: "" }, RMC_SCHEMA, "FORM-RMC-073");
  const clPartialD = computeSupportingChecklist(partialD, RMC_SCHEMA, {});
  assert.equal(partialD.sections[2].requiredFilled, 1);
  assert.equal(partialD.sections[2].requiredTotal, 2);
  assert.equal(partialD.sections[2].isComplete, false);
  assert.equal(clPartialD.items[3].checked, false);
});

test("i18n defines BM form.optionalLeft as '{n} pilihan belum diisi'", () => {
  const i18nPath = fileURLToPath(new URL("../../static/i18n.js", import.meta.url));
  const src = readFileSync(i18nPath, "utf8");
  assert.match(src, /"form\.optionalLeft": "\{n\} pilihan belum diisi"/);
});

test("checklist: 'section' rule follows a fully filled section; an attached file counts as ready", () => {
  const schema = {
    doc_id: "FORM-RMC-069",
    checklist: ["Certified IC copy", "Bank Account Form"],
    checklist_meta: [{ index: 1, mode: "computed", rule: "section", section_title: "Bank Details" }],
    sections: [
      { title: "Core", fields: [{ key: "candidate_name", label: "Name", required: true }] },
      {
        title: "Bank Details",
        fields: [
          { key: "bank_account_no", label: "Account" },
          { key: "bank_name_branch", label: "Bank" },
        ],
      },
    ],
  };
  const partial = computeProgress({ bank_account_no: "1234567890" }, schema, schema.doc_id);
  const clPartial = computeSupportingChecklist(partial, schema, {});
  assert.equal(clPartial.items[1].checked, false);
  assert.equal(clPartial.items[1].jumpSectionIndex, 1);

  const full = computeProgress({ bank_account_no: "1234567890", bank_name_branch: "Bank Islam" }, schema, schema.doc_id);
  const attached = { "Certified IC copy": { name: "ic.pdf", size: 120000, at: 1 } };
  const clFull = computeSupportingChecklist(full, schema, attached);
  assert.equal(clFull.items[1].checked, true);
  assert.equal(clFull.items[0].checked, true);
  assert.equal(clFull.readyCount, 2);
});

test("checklist: an attachment never ticks a computed item; it only ticks paper documents", () => {
  const empty = computeProgress({}, RMC_SCHEMA, "FORM-RMC-073");
  const file = { name: "proposal.pdf", size: 2048, at: 1 };
  const attachedEverywhere = Object.fromEntries(RMC_SCHEMA.checklist.map((text) => [text, file]));
  const cl = computeSupportingChecklist(empty, RMC_SCHEMA, attachedEverywhere);
  for (const item of cl.items.filter((it) => it.mode === "computed")) {
    assert.equal(item.checked, false, `computed item ticked by attachment: ${item.text}`);
    assert.equal(item.attachment, null);
  }
  // Item 5 (Dean endorsement) is signed after download, so it takes no attachment either.
  assert.equal(cl.items[4].attachment, null);

  const paperSchema = { ...RMC_SCHEMA, checklist: [...RMC_SCHEMA.checklist, "Certified IC copy"] };
  const clPaper = computeSupportingChecklist(empty, paperSchema, { "Certified IC copy": file });
  assert.equal(clPaper.items[5].checked, true);
  assert.deepEqual(clPaper.items[5].attachment, file);
});

test("progress: an all-optional form is not complete until every field is filled", () => {
  const schema = {
    doc_id: "CFORM-TEST-OPT",
    sections: [{ title: "Part I", fields: [{ key: "a", label: "A" }, { key: "b", label: "B" }] }],
  };
  const partial = computeProgress({ a: "x" }, schema, schema.doc_id);
  assert.equal(partial.ready, true, "nothing required, so download is not blocked");
  assert.equal(partial.complete, false);
  assert.equal(partial.completionPct, 50);
  assert.equal(computeProgress({ a: "x", b: "y" }, schema, schema.doc_id).complete, true);
  const signed = { ...schema, sections: [{ ...schema.sections[0], fields: [...schema.sections[0].fields, { key: "sig", label: "Signature", signature: true }] }] };
  const allTyped = computeProgress({ a: "x", b: "y" }, signed, schema.doc_id);
  assert.equal(allTyped.complete, true, "an uploaded signature is not a typed field");
  assert.equal(allTyped.totalFields, 2);
  assert.equal(allTyped.sections[0].optionalLeft, 0);
  const required = computeProgress(FULL_VALUES, RMC_SCHEMA, "FORM-RMC-073");
  assert.equal(required.complete, required.ready);
});
