# LLM UUM user journeys

Visual reference screens live in [stitch_v2/](stitch_v2/) and are named by journey step (e.g. `J2.5-answer.html`). They are a visual reference only: never copy their Tailwind, inline scripts or inline styles. Colours come from `static/tokens.css`.

## Screen index

| Step | Screen file |
|---|---|
| J1.1 | [`J1.1-landing.html`](stitch_v2/J1.1-landing.html) |
| J1.1 | [`J1.1-mobile-landing.html`](stitch_v2/J1.1-mobile-landing.html) |
| J1.2 | [`J1.2-mobile-register.html`](stitch_v2/J1.2-mobile-register.html) |
| J1.2 | [`J1.2-register.html`](stitch_v2/J1.2-register.html) |
| J1.3 | [`J1.3-mobile-sign-in.html`](stitch_v2/J1.3-mobile-sign-in.html) |
| J1.3 | [`J1.3-sign-in.html`](stitch_v2/J1.3-sign-in.html) |
| J1.4 | [`J1.4-welcome-guest-banner.html`](stitch_v2/J1.4-welcome-guest-banner.html) |
| J2 | [`J2-outcomes-clarify-question.html`](stitch_v2/J2-outcomes-clarify-question.html) |
| J2 | [`J2-outcomes-error-retry.html`](stitch_v2/J2-outcomes-error-retry.html) |
| J2 | [`J2-outcomes-limited-mode.html`](stitch_v2/J2-outcomes-limited-mode.html) |
| J2 | [`J2-outcomes-not-covered.html`](stitch_v2/J2-outcomes-not-covered.html) |
| J2.1 | [`J2.1-mobile-welcome.html`](stitch_v2/J2.1-mobile-welcome.html) |
| J2.1 | [`J2.1-welcome.html`](stitch_v2/J2.1-welcome.html) |
| J2.2 | [`J2.2-typing-suggestions.html`](stitch_v2/J2.2-typing-suggestions.html) |
| J2.3 | [`J2.3-mobile-drawer-account-scope.html`](stitch_v2/J2.3-mobile-drawer-account-scope.html) |
| J2.3 | [`J2.3-scope-filter.html`](stitch_v2/J2.3-scope-filter.html) |
| J2.4 | [`J2.4-checking-documents-cancel.html`](stitch_v2/J2.4-checking-documents-cancel.html) |
| J2.5 | [`J2.5-answer.html`](stitch_v2/J2.5-answer.html) |
| J3.1 | [`J3.1-answer-with-viewer-open.html`](stitch_v2/J3.1-answer-with-viewer-open.html) |
| J3.2 | [`J3.2-mobile-inspector-sheet-back-to-answer.html`](stitch_v2/J3.2-mobile-inspector-sheet-back-to-answer.html) |
| J4.1 | [`J4.1-copy-toast.html`](stitch_v2/J4.1-copy-toast.html) |
| J4.2 | [`J4.2-edit-re-ask.html`](stitch_v2/J4.2-edit-re-ask.html) |
| J4.3 | [`J4.3-more-menu-open.html`](stitch_v2/J4.3-more-menu-open.html) |
| J4.4 | [`J4.4-report-wrong-citation-picker.html`](stitch_v2/J4.4-report-wrong-citation-picker.html) |
| J5.1 | [`J5.1-form-studio.html`](stitch_v2/J5.1-form-studio.html) |
| J5.2 | [`J5.2-preview-complete-proposal-a4.html`](stitch_v2/J5.2-preview-complete-proposal-a4.html) |
| J5.3 | [`J5.3-saved-draft-listed.html`](stitch_v2/J5.3-saved-draft-listed.html) |
| J6.1 | [`J6.1-documents-forms-catalog-type-ptj-filters.html`](stitch_v2/J6.1-documents-forms-catalog-type-ptj-filters.html) |
| J6.2 | [`J6.2-preview-in-viewer.html`](stitch_v2/J6.2-preview-in-viewer.html) |
| J7.1 | [`J7.1-rail-with-pinned-recents-undo-toast.html`](stitch_v2/J7.1-rail-with-pinned-recents-undo-toast.html) |
| J7.2 | [`J7.2-saved.html`](stitch_v2/J7.2-saved.html) |
| J7.3 | [`J7.3-clear-drafts-confirm.html`](stitch_v2/J7.3-clear-drafts-confirm.html) |

## Journeys

Each journey lists the screen, what the user does, and what the app does. Canvas board numbers are in brackets.

### J1. First visit
1. **Landing `/welcome` [8]:** the user reads what the app does (cited answers from official UUM documents, plus fillable forms) and chooses **Start asking** (as a guest), **Sign in** or **Register**.
2. **Register `/register` [10]:** name, any email (no domain check), password → account created → goes to the app.
3. **Sign in `/login` [9]:** email + password → app `/`. Threads, bookmarks and form drafts kept on this device are synced to the account (`/api/user/sync`) and restored on other devices (`/api/user/state`).
4. **Guest:** everything works, but data stays in `localStorage` on this device only. Form drafts expire after 7 days.
5. **Preferences, at any time** (rail account block): EN/BM switch, Light/Dark switch, Sign out.

### J2. Ask a question (main path)
1. **Welcome state [1]:** a left-aligned headline, 4 starter questions tagged by PTJ and language (EN/BM), and Demo Questions in the rail. The composer is focused.
2. **Type:** auto-predict suggestions appear from 3 characters. Arrow keys move through them, Enter picks one, and Tab is not captured.
3. **Optional, narrow the search [4]:** the **Scope** pill (All UUM, CAS, COB, COLGIS, HEA/CUIC, Bendahari, RMC, ICC, JUU, CoPED) and the **Active docs only** toggle. When a scope is set, the header shows a gold `Scope: …` badge.
4. **Send** (Enter or the send button) → the user bubble appears, then "Checking UUM documents…" with a pulsing dot. The request can be cancelled and times out after 60s.
5. **Answer [2]**, shown in about 1.2s (any key or click skips the reveal):
   - "Ask UUM · verified against N sources" and "N cited · M checked".
   - Numbered steps with inline mono citation pills (`PB 10/2026 · M/S 18`).
   - A **Linked Official Forms** strip (Preview / Fill & Checklist).
   - 3 follow-up question pills.
   - The inspector opens on Sources, listing cited cards first. The rest sit under an "Also checked" disclosure.
6. **Other outcomes:**
   - **Not covered:** a "Not covered by official documents" state. No source opens. Actions: **Search all UUM** and **Include historical**.
   - **Clarify:** the answer asks one short question (e.g. which programme, which staff grade) and the user replies in the composer.
   - **Limited mode:** if the AI provider is down, a badge reads "Limited mode: excerpts only".
   - **Error:** a card with the server's message (timeout, network or server) and a **Retry question** button.

### J3. Check the source
1. Click a citation pill or **Inspect page** → the inspector's **Viewer** tab opens the PDF at that page, with the cited passage highlighted in gold and "Page X of Y".
2. Download the document, or go back to Sources.
3. **Mobile:** the inspector is a full-height sheet. **Back to Answer** or Escape closes it, and focus returns to the pill that opened it.

### J4. Act on the answer
1. **Copy answer** (citations included) or **Copy question** → toast "Answer copied with citations", **Undo** (Ctrl Z), 6s drain bar [3].
2. **Edit question** → inline textarea → **Update & re-ask** (check).
3. **Follow-up:** tap a follow-up pill or type → the previous question and answer are carried into the new question. In a new topic they are dropped (Step 9, planned).
4. **Rate:** good / bad answer icons. **⋯ → Report wrong citation** → pick the source → saved to the local feedback log, toast "Thanks, reported" (Step 18, planned).
5. **⋯ menu, other items (canvas only, planned):** Regenerate, Share, Branch in new chat, Listen, Export to .docx, Draft email, Show retrieval trace.
6. **Bookmark cited docs** from the header → they appear in Saved.

### J5. Fill an official form
1. **Enter** from an answer's **Fill & Checklist**, from the catalog, or from Saved drafts → Form Studio opens at `/?form=<doc_id>` [6].
2. **Left column:** **Steps to Submit** (numbered) and a **Supporting Documents** checklist with a live `3/6 ready` count.
3. **Quick Auto-Fill (optional):** upload a CV or proposal (PDF/DOCX/TXT) or paste notes → **Auto-Fill**. Fields fill where the text supports it. Staff IDs and IC numbers are never guessed.
4. **Section A:** type the **Staff ID (No.Per.)** → **Lookup** → name, school, position, email and 3 years of grants/publications fill from experts.uum.edu.my.
5. **Sections A–G + Appendix A:** each section shows `x/y filled`. The co-researcher table has ID lookup per row and one "Next leader" choice. The Q1–Q4 Gantt grid is click-to-set. The RM budget table sums itself; there is no ceiling warning unless a ceiling exists in circular data.
6. **Related forms strip:** switch between forms in the same package (RMC-073, RMC-001, RMC-008, BEN-036).
7. **Preview Complete Proposal** → an A4 summary of every section.
8. **Download Filled Official .docx** → university formatting is kept.
9. **Leave** with Back to Chat or Esc → the draft is saved automatically and listed in Saved.

### J6. Browse documents
1. **Documents & Forms [5]:** search by title, code, school or keyword. Filter by type (Handbooks, Student Forms, Circulars, PTJ & Staff Forms) and by College/PTJ.
2. "Showing 50 of 142 official documents" → hairline rows: code, title, department, Active/Historical badge, DOCX/PDF tag.
3. **Row actions:** **Preview** (opens in the inspector Viewer), **Download**, **Bookmark**, **Checklist** (opens in the inspector Checklist tab), **Fill & Checklist** (J5).

### J7. Come back later
1. On return, the last session is restored.
2. **Rail Recents:** pinned threads on top. Open one to continue it. **Clear unpinned** removes the rest (Undo toast).
3. **Saved [7]:** Saved chats, In-progress form drafts (completion and 7-day expiry for guests), and Saved documents & forms. **Clear drafts** asks for confirmation.
4. **New Question** → back to the Welcome state (J2). A late answer from the old thread is dropped, not saved into the new one.
