# Form workspace

The full-page form workspace (`/?form=<doc_id>`) shows a checklist next to the form's fields. A user fills in fields, saves a draft, and finds the values still there after a reload. A guest's draft lives in localStorage for 7 days. A signed-in user's draft syncs to `/api/user/sync`.

## Sub-features

- `form-open` opens from the catalog `Fill form` button, from a direct `/?form=<doc_id>` URL, or from a form chip under an answer.
- `form-fill` lets the user edit fields with ids `#bf_<DOC_ID>_<field_key>`.
- `form-save-guest` saves with `#btnFormStudioSave` (or Ctrl+S) to `localStorage.uum_form_drafts`. Each draft is `drafts[<doc_id>] = {updatedAt, data: {values, ...}}`. Private fields (any key matching IC/NRIC, MyKad, passport, phone, email, address, staff id, matric, account, plus the Malay variants, and the pasted context note) go to `sessionStorage.uum_form_drafts_private` only.
- `form-save-account` syncs a signed-in user's draft to the server (`PUT /api/user/sync`).
- `form-restore` refills saved values after a reload.
- `form-language` re-renders the header, progress and buttons in the other language when the EN/BM switch is clicked with a form open, and keeps every typed value, private ones included.

## How to get to it (user POV)

- Documents & Forms: click a row's `Fill form` button (`.btn-cat-fill`).
- Go straight to `http://127.0.0.1:18000/?form=CFORM-COB-029`.
- Click a linked-form chip under an answer turn.

## Driving it with drive.mjs

Preconditions:

- Baseline from README. Form `CFORM-COB-029` ("1 - Intent To Submit Thesis") exists in the catalog.

- **Open.** `node $D goto 'http://127.0.0.1:18000/?form=CFORM-COB-029' && node $D wait '#viewFormStudio'`. `node $D text '#formStudioTitle'` reads `1 - Intent To Submit Thesis (SBM-STD-1-INTENT-T)`.
- **Fill.** `node $D type '#bf_CFORM-COB-029_f03_thesis_dissertation_title' 'Verify thesis title' && node $D shot $EVIDENCE/20-form.png`.
- **Save.** `node $D click '#btnFormStudioSave'`. A toast appears, and `node $D eval 'Object.keys(JSON.parse(localStorage.uum_form_drafts))'` gives `["v","drafts"]`.
- **Restore.** `node $D goto 'http://127.0.0.1:18000/?form=CFORM-COB-029' && node $D wait '#bf_CFORM-COB-029_f03_thesis_dissertation_title' && node $D eval "document.querySelector('#bf_CFORM-COB-029_f03_thesis_dissertation_title').value"` gives `"Verify thesis title"`. `node $D shot $EVIDENCE/21-form-restored.png`.
- **Account variant.** Register first (account.md), then repeat. After Save, the users DB table `user_form_drafts` (`user_id, doc_id, payload_json, updated_at`) holds the typed value (read `$STATE/users.db`).

## Gotchas

- Field ids embed the doc id and a generated key. If a form's schema changes, list the current ones with `node $D eval '[...document.querySelectorAll("#formStudioBody input[id], #formStudioBody textarea[id]")].map(e=>e.id)'`.
- `#btnFormStudioSave` is hidden until a fillable form has rendered. A download-only form never shows it, and Ctrl+S does nothing there. `click` waits up to 10 s for it to be visible.
- The download buttons call `POST /api/form-fill-official` and `/api/form-preview-filled`. No recipe here covers them yet.
- Guest private fields are not in `uum_form_drafts` on purpose (tests/js/guest-draft-privacy). If one of them is there, that is a bug. Do not "fix" the check. To prove it, type into a private field (e.g. `#bf_FORM-RMC-073_phone`), save, and check the value is in `sessionStorage.uum_form_drafts_private` and not in `localStorage.uum_form_drafts`.
