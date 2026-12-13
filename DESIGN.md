# Design system and screen specification: UUM Guide and Official Forms (LLM UUM)

Using this file with Google Stitch (`labs.google/stitch`): upload or paste this document as your project `DESIGN.md` reference, then run the screen prompts in Section 10 to redesign each view with consistent tokens, layout rules, and UUM domain data.


> **Superseded tokens (2026-12 redesign):** colours, type and radius are now defined in [`static/tokens.css`](static/tokens.css) and follow the redesign canvas: primary `#223F99` (dark `#B6C4FF`), UUM Crest Gold container `#FFDFA0`, surfaces `#FAF8FF` / `#121319`, headlines in **Plus Jakarta Sans 600** (`-0.015em`), UI text in **IBM Plex Sans**, codes / page refs / staff IDs / RM figures in **IBM Plex Mono 500** with tabular numbers. Where Sections 3–4 below disagree with `tokens.css`, `tokens.css` wins. Hairlines only: no shadows, blur or glassmorphism.

---

## 1. Product overview

**UUM Guide and Official Forms (`LLM UUM`)** is a bilingual (English and Bahasa Melayu) web workspace for Universiti Utara Malaysia students, lecturers, and administrative staff. Users ask procedural questions grounded in official university circulars and handbooks, verify exact PDF page citations side by side, browse the master document catalog across Colleges and PTJs, and fill official `.docx` forms (such as `FORM-RMC-073` grant applications) while preserving university formatting.

### Taste calibration
- **Density:** 6/10 (Daily app balanced in chat, 8/10 cockpit dense in the catalog and Form Studio tables).
- **Variance:** 6/10 (Offset asymmetric welcome layout, structured multi-pane workspace grid).
- **Motion:** 5/10 (Restrained spring physics, subtle active indicators, zero decorative bounce).

---

## 2. Visual theme and atmosphere

The interface reads like a quiet, well-lit university reference room paired with a modern precision research tool. Surfaces rely on crisp 1px structural hairlines, generous reading margins, and clear typographic contrast rather than heavy drop shadows or glassmorphism. Light mode uses cool architectural paper tones (`#F8FAFC` and `#FFFFFF`) anchored by deep Zinc ink (`#18181B`). Dark mode shifts to low-glare Zinc charcoal surfaces (`#121316` and `#181A1F`) for late-night grant writing and handbook reading.

---

## 3. Color palette and roles

Stick to one neutral Zinc scale and one desaturated institutional accent across all screens. Saturation stays below 80%. Pure black (`#000000`), purple gradients, and neon button glows are forbidden.

### Light theme (default academic daylight)
- **Canvas Slate (`#F8FAFC`):** Primary app background behind the center workspace.
- **Rail Mist (`#F1F5F9`):** Left navigation sidebar and subtle table header fills.
- **Pure Sheet (`#FFFFFF`):** Elevated composer dock, Form Studio input surfaces, PDF sheet frame, and active source cards.
- **Zinc Ink (`#18181B`):** Primary headings, body copy, and active navigation labels.
- **Muted Slate (`#52525B`):** Secondary descriptions, source excerpts, and form helper text.
- **Ash Metadata (`#71717A`):** Timestamps, keyboard hints, inactive tab labels, and empty-state captions.
- **Hairline Border (`#E2E8F0`):** 1px structural dividers between panes, table rows, and cards.
- **Strong Border (`#CBD5E1`):** Input outlines and inactive filter pills.
- **UUM Maritime Blue (`#1B3B6F`):** Single primary accent (saturation 61%) used for primary buttons, active citation pills, focus rings, and selected scope states.
- **Maritime Tint (`#EFF4FB`):** Subtle fill behind inline citation pills and active navigation rows.
- **Status Emerald (`#15803D` text on `#DCFCE7` fill):** Semantic status indicator strictly for "Active circular" badges and completed checklist pills.
- **Status Amber (`#B45309` text on `#FEF3C7` fill):** Semantic warning indicator strictly for "Historical/Superseded" document tags and missing required form fields.

### Dark theme (low-glare research mode)
- **Obsidian Zinc (`#121316`):** Left navigation rail background.
- **Charcoal Canvas (`#181A1F`):** Center workspace and right inspector background.
- **Elevated Slate (`#20232A`):** Composer dock, source cards, and form inputs.
- **Crisp Alabaster (`#F4F4F5`):** Primary text and headings.
- **Secondary Pewter (`#A1A1AA`):** Body metadata and excerpts.
- **Dark Hairline (`#2C303A`):** 1px pane dividers and row borders.
- **Muted Maritime Accent (`#5B85B8`):** Single primary accent (saturation 40%) for dark mode buttons, focus rings, and citation pills, paired with `#1E293B` subtle pill fills.

---

## 4. Typography rules

- **Display and UI Sans (`Geist`):** Used for workspace headers, prose answers, navigation items, and form labels. Headings use tight letter-spacing (`-0.02em`), semi-bold weight (`600`), and controlled scale (`1.5rem` to `2rem` for hero titles, `1.05rem` for pane headers, `0.9375rem` for body text).
- **Body reading measure:** Answer prose uses `1.6` line-height and a maximum width of `65ch` (`680px` container) so multi-step procedures remain scannable.
- **Technical Monospace (`Geist Mono`):** Mandatory for all document codes (`CIRC-RMC-008`, `FORM-RMC-073`, `CDOC-COB-002`), PDF page citations (`p. 14`), UUM Staff IDs (`No.Per. 4821`), RM budget figures (`RM 48,500.00`), and badge counts. Enable `font-variant-numeric: tabular-nums` on all tables and counters.
- **Banned fonts:** `Inter`, `Roboto`, `Arial`, and all serif fonts (`Times New Roman`, `Georgia`, `Garamond`) are banned across the application interface.

---

## 5. Layout principles and 3-pane shell

The desktop viewport (`>= 1024px`) uses a strict CSS Grid 3-pane shell locked to `min-h-[100dvh]` with independent internal scrolling per pane and zero overlapping elements.

1. **Left Navigation Rail (`248px` fixed width, collapsible to `0px`):**
   - Top brand block: `UUM Guide & Forms` title, `Universiti Utara Malaysia` subtitle, and sidebar collapse icon button (`36px` square).
   - Primary action button: full-width `New Question` button with subtle border and `+` icon.
   - Workspace navigation list (3 views):
     - `Ask UUM` (search and procedural Q&A)
     - `Documents & Forms` (with right-aligned monospace document count pill, e.g., `142`)
     - `Saved` (with right-aligned count pill, e.g., `4`)
   - `Recents` scrollable thread list: shows pinned threads at top with a pin indicator, recent questions truncated to 1 line, and a quiet `Clear unpinned` text action.
   - Collapsible `Demo Questions` accordion above the footer with 4 curated English and Bahasa Melayu starter queries.
   - Sticky bottom footer: live index status line (`142 official docs indexed`) and a segmented 2-option `Light / Dark` theme switcher.

2. **Center Workspace (`1fr` fluid width):**
   - Sticky `48px` top header bar separated by a 1px bottom hairline. Left side holds mobile menu button (hidden on desktop), active view or thread title, and active scope badge (e.g., `Scope: RMC`). Right side holds contextual actions (`Bookmark cited docs`, `Sources [5]` toggle pill, and `Copy Answer` button).
   - Switches cleanly between four mutually exclusive views: `Ask UUM` (`#viewSearch`), `Documents & Forms` (`#viewCatalog`), `Saved` (`#viewSaved`), and `Official Form Workspace` (`#viewFormStudio`).

3. **Right Inspector Pane (`440px` default width, resizable `360px` to `680px` via left drag handle, collapsible):**
   - Top `48px` tab bar with 3 segmented tabs (`Sources` with count badge, `Viewer`, `Checklist`) and a close `X` button.
   - Never floats over center text on desktop; opening the pane narrows the center `1fr` track cleanly.

### Responsive rules (`< 768px`)
- Collapse the 3-pane grid into a single full-width column with zero horizontal overflow.
- Left sidebar becomes an off-canvas slide-over drawer with a dimmed backdrop.
- Right Inspector opens as a full-height sheet (`100dvh`) with a clear `Back to Answer` top button.
- Form Studio 2-column grid stacks vertically (compact collapsible checklist summary bar at top, form editor fields below).
- Every interactive button, pill, checkbox, and citation chip maintains a minimum `44px` tap target height on touch viewports.

---

## 6. Component stylings

- **Buttons:** Crisp `8px` border radius (`6px` for compact toolbar buttons). Primary buttons use solid `UUM Maritime Blue` (`#1B3B6F`) fill with white text and a `-1px` vertical press translation on active state. Secondary buttons use `Pure Sheet` fill with `1px` `Strong Border` (`#CBD5E1`). Zero outer glow shadows.
- **Inline citation pills:** Compact rounded pills (`6px` radius, `Geist Mono` `12px`, `Maritime Tint` `#EFF4FB` fill, `#1B3B6F` text) embedded directly at the end of cited sentences, such as `[CIRC-BEN-012 · p. 3]`. Clicking opens the exact document page in the Right Inspector `Viewer` tab.
- **Linked form action cards:** Displayed beneath answers when an official form applies. Horizontal split row showing the monospace form code (`FORM-RMC-073`), official title, file format tag (`DOCX` or `PDF`), a secondary `Preview` button, and a primary `Fill & Checklist` button.
- **Composer dock:** Anchored at the bottom of `Ask UUM` with `16px` bottom clearance and `max-width: 740px`. Contains an auto-expanding textarea, an upward-opening `autoPredictMenu` query suggestion list, and a bottom utility bar with:
  - `Scope` filter popover pill (`All UUM`, `CAS`, `COB`, `COLGIS`, `HEA / CUIC`, `Bendahari`, `RMC`, `ICC`, `JUU`, `CoPED`) + removable `Clear filter` chip when scoped.
  - `Active Docs Only` toggle pill with a `6px` emerald status dot.
  - Right-aligned `Press Enter` hint and solid `36px` square submit button.
- **High-density catalog and saved rows:** Replace boxed card grids with clean `1px` border-top list rows. Each row aligns: monospace code badge on the left, document title + department subtitle in the middle, and quick icon/text actions (`Bookmark`, `Checklist`, `Preview`, `Download`) on the right.
- **Form inputs and academic tables:** Labels always sit above inputs (`13px`, medium weight `500`), never floating inside. Helper hints sit below in `12px` `Muted Slate`; validation warnings appear inline below in `Status Amber`. Multi-row tables (Co-Researchers, 4-quarter `Q1-Q4` Gantt chart, and RM Budget Votes) use `1px` cell borders, monospace numeric inputs, and sticky column headers.
- **Loading states:** Skeleton shimmer blocks matching exact answer paragraph widths or PDF viewer dimensions. Never use generic circular spinners for page or answer loading.
- **Empty states:** Structured editorial notice blocks with a monochrome line icon, specific heading, and 1-sentence instruction explaining how to populate the pane.

---

## 7. Screen-by-screen redesign inventory

### Screen A: Ask UUM welcome state (`#viewSearch` empty)
- **Asymmetric hero block:** Left-aligned editorial header (`max-width: 740px`), never centered. Small top metadata tag (`Universiti Utara Malaysia · Official Procedural Index`), controlled headline (`Find UUM procedures, circulars, and official forms`) with small rounded inline document page thumbnails (`28px` height, `6px` radius) acting as visual punctuation, and a concise bilingual subtext (`Ask in English or Bahasa Melayu for cited step-by-step procedures and fillable forms across 142 official UUM documents`).
- **Curated starter list:** Asymmetric 2-column staggered list (never 3 equal cards) of 4 real UUM queries, each tagged with its target PTJ/College code (`RMC`, `COB`, `Bendahari`, `HEA`) and language tag (`EN` / `BM`).
- **Bottom composer dock:** Focused and ready for input.

### Screen B: Ask UUM active conversation + Right Inspector (`#viewSearch` + `#rightPane`)
- **User turn:** Right-aligned or clean top-bordered user query block in `15px` `Zinc Ink`.
- **Verification trace bar:** Collapsed `<details>` summary pill above the answer reading `5 official documents checked · Scope: RMC · Active Docs Only` in `12.5px` text. No raw JSON or developer logs exposed.
- **Assistant answer:** Numbered procedural steps in `Geist` with bold lead-ins, inline `[FORM-RMC-073 · p. 2]` citation pills, a `Linked Official Forms` action strip below the prose, and 3 clickable follow-up question pills at the bottom of the turn.
- **Right Inspector (`Sources` and `Viewer` tabs):**
  - `Sources` tab lists ranked citation cards showing citation index `[1]`, monospace doc ID, title, department badge, page number badge, highlighted supporting excerpt, and `Open PDF at p. 2` + `Download` actions.
  - `Viewer` tab displays a compact document toolbar (back to sources button, title, page indicator, download button) above an embedded PDF/document canvas framed against a neutral gray mat.

### Screen C: Full-page Official Form Workspace (`#viewFormStudio`)
- **Top workspace bar:** `Back to Chat (Esc)` button on the left, form title + monospace code (`Research Grant Application · FORM-RMC-073`), and 3 right-aligned utility actions: `View Original`, `Open in New Tab`, and `Blank Template`.
- **Related forms quick-switcher strip:** Horizontal pill bar for multi-form grant packages (`RMC-073 · Main Grant Form` [active], `RMC-001 · Research Concept`, `RMC-008 · Guidelines`, `BEN-036 · Vot Breakdown`).
- **2-column workspace body (`320px` sticky left column + `1fr` scrollable right editor):**
  - **Left column:** Collapsible `Steps to Submit` numbered list (`5 steps`) + collapsible `Supporting Documents Checklist` with interactive checkboxes and a live monospace completion pill (`3/6 ready`).
  - **Right column:**
    1. Collapsible `Quick Auto-Fill` bar (`Official .docx` badge, `Upload PDF/CV` button, notes textarea, `Auto-Fill` button, `Clear` action, and privacy notice stating official formatting is preserved and IDs are never guessed).
    2. `UUM Experts Lookup` row inside Section A: numeric `Staff ID (No.Per.)` input with inline `Lookup` trigger that auto-populates researcher name, school (`SOC / CAS`), position, email, and 3-year grants/publications from `experts.uum.edu.my`.
    3. Collapsible multi-section form accordions (`Section A: Researcher Particulars` through `Section G: Declaration` + `Appendix A: Full Proposal`), each displaying a live field completion counter (`6/6 filled`).
    4. Structured interactive widgets: Co-Researcher roster table with `ID ->` row lookup and single `Next Leader` radio-checkbox, `Q1-Q4` clickable milestone Gantt matrix, and auto-summed `RM` Budget Vote breakdown table.
    5. Sticky bottom action bar: `Preview Complete Proposal` (renders a clean A4 multi-section summary sheet + optional raw Word XML table check) and primary `Download Filled Official .docx` button.

### Screen D: Documents and Forms library (`#viewCatalog`) & Saved (`#viewSaved`)
- **Filter toolbar:** Search input (`Search title, code, school, or keyword, e.g., RMC 008, PG001, Minor...`) paired with `Document Type` select (`All Types`, `Academic Handbooks`, `Student Forms`, `Circulars`, `PTJ & Staff Forms`) and `College / PTJ` select (`All`, `CAS`, `COB`, `COLGIS`, `HEA`, `Bendahari`, `RMC`, `ICC`, `JUU`, `CoPED`).
- **Count bar + ledger list:** Monospace result count (`Showing 50 of 142 official documents`) above `1px` hairline-separated document rows with status pills, format tags, bookmark stars, `Checklist` triggers, and `Preview` actions.
- **Saved view (`#viewSaved`):** Header with `Clear drafts` button, divided into 3 clean vertical subsections: `Saved Chats`, `In-Progress Form Drafts` (showing completion status and 7-day local storage expiry badge), and `Saved Documents & Forms`.

---

## 8. Motion and interaction

- **Spring transitions:** Sidebar collapse, right-pane open/close, and popover menus use damped spring motion (`stiffness: 100, damping: 20`, approx `220ms`) via `transform` and `opacity` only. Never animate `width` or `left` on content blocks without GPU compositing; resize panes cleanly on pointer drag without transition lag.
- **Cascade list reveal:** Source cards and catalog search results stagger in subtle `25ms` increments (capped at first 8 items) when a new query finishes.
- **Active status micro-motion:** When a search query or MS Word `.docx` fill runs, show a calm subtle opacity pulse (`0.45` to `1.0`, `1.4s` ease-in-out loop) on the active status dot alongside concrete step text (`Checking UUM circulars...` or `Filling official OpenXML tables...`).

---

## 9. Anti-patterns (strictly banned)

- **No emojis anywhere** in navigation, headings, badges, starter cards, buttons, or empty states. Use crisp `1.75px`-stroke monochrome SVG icons only.
- **No generic AI chat clones:** Do not center a lone chat box on a blank screen, do not use glowing purple/cyan gradients, and do not add "AI Sparkle" wallpapers.
- **No 3-column equal feature cards** on the welcome screen.
- **No `Inter` font** and **no serif fonts** anywhere in the UI.
- **No pure black (`#000000`)** backgrounds or text.
- **No overlapping text or floating glass cards** that obscure PDF previews or form fields.
- **No fake placeholder data:** Never use "John Doe", "Acme Corp", "Lorem ipsum", or `99.99%`. Always populate mockups with authentic UUM context (`Universiti Utara Malaysia`, `UUM COB`, `UUM CAS`, `Research Management Centre (RMC)`, `Jabatan Bendahari`, `FORM-RMC-073`, `CIRC-BEN-004`, `Assoc. Prof. Dr. Ahmad Faiz bin Hassan`, `No.Per. 4821`, `RM 35,000.00`).
- **No AI copywriting cliches:** Ban words like "Unleash", "Elevate", "Next-Gen", "Supercharge", "Seamless", and "Magic". Label buttons by what they do (`Ask UUM`, `Fill & Checklist`, `Upload PDF/CV`, `Download Filled .docx`).

---

## 10. Ready-to-use Google Stitch screen prompts

Copy and run these prompts in Google Stitch alongside this `DESIGN.md` file:

### Prompt 1: Ask UUM welcome + active citation inspector (Desktop)
> Redesign the desktop 3-pane workspace for "UUM Guide & Forms" following DESIGN.md in Light Academic mode (`#F8FAFC` canvas, `#F1F5F9` left rail, `#FFFFFF` sheets, `#18181B` Zinc ink, `#1B3B6F` UUM Maritime Blue accent, `Geist` + `Geist Mono` fonts, zero emojis). Left rail (`248px`): brand header, `New Question` button, 3 nav items (`Ask UUM` active, `Documents & Forms` badge `142`, `Saved` badge `4`), `Recents` with 2 pinned UUM queries, open `Demo Questions` list in English and Bahasa Melayu, and bottom `Light / Dark` switch. Center pane: sticky `48px` header (`Scope: RMC`, `Sources [4]` active pill, `Copy Answer`), a real multi-turn grant application Q&A with collapsed verification bar (`4 official documents checked · Scope: RMC`), numbered procedural steps with clickable monospace inline citation pills (`[CIRC-RMC-008 · p. 4]`), a linked official form strip for `FORM-RMC-073` (`Preview` and `Fill & Checklist` buttons), follow-up query pills, and the bottom floating composer dock with `RMC` scope pill and `Active Docs Only` emerald-dot toggle. Right Inspector (`440px` open): segmented tabs (`Sources 4`, `Viewer` active, `Checklist`), compact PDF toolbar for `CIRC-RMC-008`, and a clean page 4 circular preview.

### Prompt 2: Official Form Studio workspace (`FORM-RMC-073`)
> Generate the full-pane "Official Form Workspace" (`#viewFormStudio`) inside the center pane of "UUM Guide & Forms" following DESIGN.md (left navigation rail collapsed or compact, right inspector closed so Form Studio has maximum width). Top bar: `Back to Chat (Esc)`, title `Research Grant Application (FORM-RMC-073)` with subtitle `Research Management Centre (RMC) · Official .docx Workspace`, and right buttons `View Original`, `Open in New Tab`, and `Blank Template`. Below top bar: horizontal `Related Forms` pill switcher (`RMC-073 · Main Form` active, `RMC-001 · Concept`, `RMC-008 · Circular`, `BEN-036 · Vot`). Two-column body: sticky `320px` left column with collapsible `Steps to Submit (5 steps)` and `Supporting Documents Checklist` showing checkboxes and a `4/6 ready` monospace badge; scrollable right editor column with collapsed `Quick Auto-Fill (Upload PDF/CV or Paste Notes)`, open `Section A: Researcher Particulars` featuring a `Staff ID (No.Per.)` input (`4821`) auto-filled from UUM Experts for `Assoc. Prof. Dr. Ahmad Faiz bin Hassan (School of Computing, UUM CAS)`, an interactive Co-Researcher table, a 4-quarter `Q1-Q4` Milestone Gantt grid, an auto-summed `RM 35,000.00` Budget Vote table, and a sticky bottom bar with `Preview Complete Proposal` and solid `#1B3B6F` `Download Filled Official .docx`.

### Prompt 3: Documents & Forms master library + Dark mode
> Generate the "Documents & Forms" catalog view (`#viewCatalog`) of "UUM Guide & Forms" in Dark Research mode (`#121316` rail, `#181A1F` canvas, `#20232A` inputs, `#F4F4F5` text, `#5B85B8` muted maritime accent, `Geist` + `Geist Mono`, zero emojis) following DESIGN.md. Show the `248px` left rail with `Documents & Forms` active, and the center catalog container with search bar (`RMC`), `PTJ & Staff Forms` dropdown, and `Research Management Centre (RMC)` dropdown. Render a high-density 1px hairline-divided document ledger (`Showing 8 of 142 official documents`) with monospace reference codes (`FORM-RMC-073`, `FORM-RMC-060`, `CIRC-RMC-008`, `FORM-BEN-036`), green `Active` status badges, `DOCX`/`PDF` format tags, and right-aligned `Bookmark`, `Fill & Checklist`, and `Preview` actions. Keep the Right Inspector open (`440px`) on the `Checklist` tab showing the submission checklist for `FORM-RMC-060`.

### Prompt 4: Mobile responsive Ask UUM + Welcome state (`390x844`)
> Generate two side-by-side `390x844` mobile screens for "UUM Guide & Forms" following DESIGN.md (Light Academic mode, zero horizontal scroll, `44px` minimum tap targets, `Geist` + `Geist Mono`, zero emojis). Screen 1: Asymmetric left-aligned `Ask UUM` welcome state with compact `48px` mobile header (hamburger menu icon, `UUM Guide & Forms` title), institutional tag, left-aligned headline with small inline rounded document thumbnails, 4 vertical full-width bilingual EN/BM starter rows tagged `RMC`, `COB`, `Bendahari`, and `HEA`, and sticky bottom composer dock (`All UUM` filter pill, `Active Docs` dot pill, input row, send button). Screen 2: Mobile `Right Inspector` full-screen sheet opened from a citation tap, showing `Back to Answer`, `CIRC-BEN-004 · p. 2` monospace header, `Download PDF` button, highlighted cited excerpt banner, and crisp mobile document preview.
