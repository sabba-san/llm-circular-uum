
## What you are working on
**LLM UUM / "UUM Guide & Forms"**: a bilingual (English + Bahasa Melayu) web workspace for Universiti Utara Malaysia staff and students. Users ask questions answered from official circulars with page citations, browse the document catalog, and fill official `.docx` forms.
- Repo: `/home/abbas/llm_uum`, branch `redesign/guide-forms`. Make one commit per step.
- Stack: Starlette `web_app.py`, `templates/index.html`, plain JS `static/app.js` (about 6.4k lines), `static/i18n.js`, `static/styles.css`, `static/tokens.css`. Backend in `src/`.
- **Read `AGENTS.md` and `FEATURE_MAP.md` first.** The rules:
  - No SQL in `web_app.py`.
  - No UI imports in `src/`.
  - No `except Exception: pass`.
  - Run `./scripts/verify` after every change, plus `--eval` when you touch search or ingestion.

## Sources of truth, in priority order
1. **`static/tokens.css`**: colours, type, radius and motion. It wins over everything else.
2. **Claude Design canvas "LLM UUM Redesign"**: https://claude.ai/artifact/Xc6ZjqWCHhpTFspZtS67mv. There are 10 boards (files `project/*.dc.html`):
   - **Ask flow:** 1 Welcome → 2 Answer (Copy + Undo) → 3 Copy/Undo states spec → 4 Scope filter + Auto-Predict
   - **Forms flow:** 5 Documents & Forms catalog → 6 Form Studio (FORM-RMC-073) → 7 Saved (drafts, chats, bookmarks)
   - **Public pages:** 8 Landing → 9 Sign In → 10 Register
3. **`DESIGN.md`**: layout, components, screen inventory and anti-patterns. Its §3–4 colours and fonts (Maritime `#1B3B6F`, Geist) are **out of date**; use tokens.css instead.
4. `design/stitch_uum_guide_forms_workspace/*/code.html`: older Stitch mockups, for layout reference only.

## Design tokens (from tokens.css)
| Role | Light | Dark |
|---|---|---|
| primary / on-primary | `#223F99` / `#FFFFFF` | `#B6C4FF` / `#002780` |
| primary-container (active nav, citation pills, user bubble) | `#DCE1FF` on `#002780` | `#223F99` on `#E3E1EA` |
| secondary-container: UUM Crest Gold (scope badge, highlight, avatar) | `#FFDFA0` on `#402D00` | `#5C4300` on `#FFDFA0` |
| surface / surface-low (rail) / container (cards, inputs) | `#FAF8FF` / `#F4F2FB` / `#FFFFFF` | `#121319` / `#1A1B21` / `#1E1F25` |
| text / muted text | `#1A1B21` / `#444652` | `#E3E1EA` / `#C5C5D4` |
| outline / hairline | `#757683` / `#C5C5D4` | `#8E909D` / `#444652` |
| success | `#15803D` on `#DCFCE7` | `#4ADE80` on `#14532D` |
| warning | `#B45309` on `#FEF3C7` | `#FBBF24` on `#451A03` |
| danger | `#B3261E` on `#FCE8E6` | `#F2B8B5` on `#601410` |
| toast bg / text / action | `#1A1B21` / `#E3E1EA` / `#B6C4FF` | inverted |

- **Type:**
  - Headlines: Plus Jakarta Sans 600, `-0.015em`.
  - UI and body: IBM Plex Sans, 15px/24px, answers max `65ch`.
  - Codes, page refs (`p. 4`, `M/S 18`), staff IDs and RM amounts: IBM Plex Mono 500 with `tabular-nums`.
  - All fonts are vendored in `static/fonts/`, so no Google Fonts CDN (the CSP blocks it).
- **Radius:** 4 / 6 / 8 / 12px. **Motion:** 120ms ease-out for state changes; 220ms `cubic-bezier(.2,0,0,1)` for panes. Respect `prefers-reduced-motion`.
- **Focus:** a 2px primary outline with 2px offset. Hit targets are at least 36px (44px on touch).
- **Hairlines only:** no shadows, blur, glassmorphism or gradients.

## Layout (desktop ≥1024px)
- **Left rail, 248px, `surface-low`:**
  - Brand block, then a solid primary **New Question** button.
  - Nav: Ask UUM / Documents & Forms (mono count) / Saved (mono count).
  - Recents.
  - Account block at the bottom: gold avatar, name, "142 docs · synced" in mono. The EN/BM switch and Light/Dark switch also sit here.
- **Center:**
  - A 48px header with the thread title, a gold mono `Scope: …` badge and an "Active circular" success badge.
  - Content at max 760px.
  - User bubble right-aligned (`primary-container`, radius `12 12 4 12`), with Copy and Edit icons under it. Edit opens an inline textarea with Cancel and **Update & re-ask**.
  - Answer header: "Ask UUM · verified against N sources". Mono citation pills sit inline.
  - Answer action bar: 👍 👎 Regenerate Share Copy ⋯. The ⋯ menu holds Branch in new chat, Listen, Export to .docx, Draft email, **Report wrong citation**, then a divider and Show retrieval trace.
  - Composer dock floats at the bottom (max 712px, white, 12px radius) with a 40px primary send button.
- **Right inspector, 380–440px:** tabs Sources / Viewer / Checklist.
  - Source cards show a mono code, score, title, excerpt and an **Inspect page** button.
  - Viewer shows "Page X of Y" and highlights the cited passage in gold.
- **Copy/Undo toast:** dark, bottom centre, "Answer copied with citations", **Undo** plus a `Ctrl Z` hint and a 6s gold drain bar. After Undo it reads "Copy undone · clipboard restored".
- **Mobile <768px:** single column. The rail becomes a 296px drawer. The inspector becomes a full-height sheet with **Back to Answer**, closed with Escape, and focus returns to the control that opened it.

## Decisions already made (do not re-ask)
- **Language:** fully bilingual EN + BM; write both strings for every UI text, in `static/i18n.js`. Text inside an answer follows the answer's language.
- **Report wrong citation:** goes to a local DB table (`answer_feedback` in `data/uum_users.db`), not email.
- **Register:** accept any email; no student-domain check.
- **FORM-RMC-073 budget:** show the live RM total only. Show the over-ceiling warning only once a ceiling is stored in circular data. **Never hard-code a ceiling.**
- **Fonts:** Plus Jakarta Sans + IBM Plex (approved; Geist is dropped).
- **Banned:**
  - Emojis in UI chrome. The 👍/👎 above stand for the 1.75px-stroke SVG icons; there are no emoji anywhere.
  - Inter, serif fonts and pure black.
  - A centred lone chat box, 3 equal feature cards, and fake data (John Doe, Lorem). Use real UUM data: FORM-RMC-073, CIRC-BEN-004, PB 10/2026, No.Per. 4821, RM 35,000.00.
  - Words like "Unleash", "Seamless" and "Magic".

## Already done on this branch (do not redo)
- `5865896` tokens + local fonts · `77e33fa` shared Copy/Undo toast · `d0edbed` rail account block, EN/BM switch, 296px mobile drawer
- `a3cc528`–`f57b631` bug fixes (sqlite_con, docId, OpenRouter label)
- `e686bd5` `static/turn-request.js`: a cancellable request with a 60s timeout
- `d158e9d` `ask()` returns `status / citations / cited_count / checked_count / degraded`
- `3c228cc` UI shows "N cited · M checked", an "Also checked" disclosure, a "Not covered by official documents" state and a "Limited mode" badge
- `dc0b0f0` page-check on citations · `3e4e3d7` answer appears within 1.2s; sources, forms and follow-ups are shown straight away

## What to do next (Batch 2, then stop for review)
One commit per step, test first, then `./scripts/verify`:
1. **Step 9:** send `previous_answer` (capped at 600 chars) and add a `=== CONVERSATION SO FAR ===` prompt block, only when `_should_carry_previous_query` is true.
2. **Step 11:** add EN and BM few-shot examples for asking clarifying questions in `src/ai_provider.py`. Target: the clarify slice in `eval/run_gen_eval.py` at 2/3 or better.
3. **Step 16:**
   - `aria-live="polite"` on `#turnsContainer`, and `aria-busy` while a turn is pending.
   - A visually hidden `<h2>` on each answer.
   - Escape and focus return for the mobile sheet.
4. **Step 17:** move answer and source-pane strings into `i18n.js` (EN + BM). Bombadil must match `.btn-inspect-doc`, not the text "Inspect".
5. **Step 18:** 👍/👎 plus "Report wrong citation" in the ⋯ menu, wired to `POST /api/feedback`. The `answer_feedback` table goes in **both** SQLite and Postgres schemas in `src/db.py`.
   - CSRF check and a `AuthRateLimiter` "feedback" rate limit (30 per 15 min, then 429).
   - Guests are allowed.
   - Input caps: query 1000, answer excerpt 2000, comment 500.
6. **Step 19:**
   - Typing suggestions start at 3 or more characters and stop capturing Tab. Add `aria-expanded` and `aria-activedescendant`.
   - Fixture tests for `renderLLMUUMMarkdown`.
7. **Then:** compare each canvas board (1–10) with the running app and list the gaps before building any of them: Edit & re-ask, Regenerate/Share/Branch/Listen/Export/Draft email, retrieval trace, Form Studio, Saved, Landing/Sign In/Register.

**Batch 3, later, needs approval:** real-embedding eval, a relevance gate, a pure `rank()`, and chunk overlap, each with travel regression gates (RM878.00 for 920 km, RM615.00 for Penang 3 days 2 nights).

## Constraints that bite
- **CSP `script-src 'self'`:** new JS goes in plain `<script src="/static/...">` files that expose one `window.*` global. No inline scripts, no modules, no `eval`. Add each new file to both lists in `scripts/check_boundaries.py`.
- **Keep the selectors Bombadil relies on:** `.spinner-inline`, `#refsCardsList .ref-card`, `.btn-inspect-doc`.
- **Verify:** `./scripts/verify` · `./scripts/verify --ui-fuzz-offline` · `node --test 'tests/js/*.test.mjs'`.


## User journeys, start to finish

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
