# Automated multi-department knowledge sync for LLM UUM

## Purpose

This report explains how new circulars, policy amendments, academic handbooks, and official forms from UUM departments (`Jabatan Bendahari`, `RMC`, `HEA`, `JUU`, `ICC`, `CAS`, `COB`, `COLGIS`, and `CoPED`) can flow into LLM UUM automatically, without manual file copying or server restarts, and without introducing conflicting outdated policies.

## What LLM UUM already has

Four parts of the live stack already support automated updates:

1. **Zero-downtime SQLite hot reload**: [UUMAssistant._ensure_fresh_sqlite()](file:///home/abbas/llm_uum/src/search.py#L504-L510) checks the `mtime` of `data/uum_knowledge.db` before serving queries. When an update finishes writing the database, the running Starlette server (`web_app.py`) reloads `doc_registry`, FTS5 connections, and the in-memory NumPy vector matrix automatically.
2. **Incremental embedding cache**: [ingestion.py](file:///home/abbas/llm_uum/src/ingestion.py#L415-L440) hashes each chunk (`sha256(chunk_text.strip())`) via `load_existing_embeddings()`. Unchanged chunks reuse stored 768-dimension vectors, so ingesting one new 73-page circular calls the Gemini embedding API only for the ~100 new chunks.
3. **Stable document IDs**: [tracker_sorter.py](file:///home/abbas/llm_uum/src/tracker_sorter.py) now preserves existing `CIRC-*` and `FORM-*` IDs from `data/trackers/circular_Forms_tracker.xlsx` by file path and MD5 hash, assigning `max + 1` only to brand-new files. Bookmarks, eval sets, and saved links no longer shift when a department adds a file.
4. **Co-located n8n workflow engine**: [docker-compose.yml](file:///home/abbas/llm_uum/docker-compose.yml) already runs `llm_uum_n8n` alongside `llm_uum_app` on the same Docker network, with `circular_forms` and `data` mounted as host volumes.

## Why naive file-drop ingestion fails (lessons from PB 10/2026)

Simply watching a folder and embedding every new PDF causes four real production failures that we observed directly with `PB 10/2026`:

1. **Conflicting active circulars**: Dropping `PB 10/2026` into `Bedahari/02_Circulars/` left `PB 3/2023`, `PB 8/2024`, `Kadar Elaun.pdf`, and `PANDUAN-TUNTUTAN-PERJALANAN_terkini.pdf` marked `Active`. Hybrid search retrieved both old (`RM0.85/km`, `RM80` lodging) and new (`RM1.00/km`, `RM100` lodging) rates in the same context window.
2. **Hybrid scanned + digital PDFs**: UUM circulars frequently staple a scanned, signed cover letter (pages 1 to 2) onto a digital Treasury or KPT attachment (pages 3 to 73). A document-level text check sees page 3's digital text and skips OCR on the cover letter, losing the UUM circular number, LPU effective date, and summary of changes.
3. **Broken table chunking and page caps**: Standard `pdftotext` splits multi-column rate tables across chunks and drops short numeric cells (`100`, `120`). Fixed 20-page caps omit appendices (`Lampiran A` grade mappings, `Lampiran B` overseas rates, `Lampiran D/E` forms).
4. **Duplicate copies with different filenames**: Staff upload `"PB10-2026 complete set.pdf"` when `"pb10-2026-complete-set.pdf"` already exists, or leave Windows `:Zone.Identifier` stream files behind.

Any automated intake design must solve these four failure modes in the pipeline itself.

## Comparing four department intake channels

UUM departments do not publish documents in one uniform way. The table below compares four realistic intake channels for UUM PTJs.

| Channel | How PTJs trigger it | Effort for PTJ staff | Latency to LLM | Best fit at UUM | Main risk |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. Official email intake (`n8n` + Microsoft 365 / IMAP)** | PTJ sends normal circular blast to `allstaff@uum.edu.my` (with a KB service mailbox subscribed) | Zero extra work | 1 to 5 minutes | `Jabatan Bendahari`, `Pendaftar`, `RMC`, `JUU` | Non-policy announcements or forwarded duplicates must be filtered by sender allowlist and PDF/DOCX classifier |
| **2. Shared PTJ cloud folder (OneDrive / SharePoint / Google Drive / SMB) + sync** | PTJ focal person drops approved file into their department folder (`Bendahari/`, `RMC/`, `HEA/`, `CAS/`) | Very low (drag-and-drop) | 2 to 15 minutes | `HEA`, Colleges (`CAS/COB/COLGIS`), `CoPED`, fillable `.docx` forms | Staff may drop drafts or forget to mark which old file is replaced |
| **3. Scheduled PTJ portal crawler (`n8n` cron + Python scraper)** | No human action; job polls official UUM portals (`bendahari.uum.edu.my`, `rmc.uum.edu.my`, `hea.uum.edu.my`) | Zero | Hourly or daily | Public circulars and downloadable forms on UUM websites | HTML layout changes on Joomla/WordPress portals; login-walled intranet portals require service credentials |
| **4. Authenticated PTJ Admin Upload Portal (`POST /api/admin/documents`)** | PTJ focal person uploads via web form, selects department, effective date, and optional superseded document | Low (1-minute form) | Immediate (~15 to 60 seconds) | High-stakes policy replacements (like `PB 10/2026`) and fillable form templates | Requires PTJ staff adoption and role-based access control |

### Recommended combination for UUM

No single channel covers every UUM office. The cleanest architecture uses **two intake channels feeding one shared ingestion gate**:

- **Primary automatic channel (Zero PTJ friction)**: **Official Email Intake via `n8n`** (Channel 1) paired with a **Scheduled Portal Watcher** (Channel 3) for `bendahari.uum.edu.my`, `rmc.uum.edu.my`, and `hea.uum.edu.my`. Whenever a PTJ emails a circular or posts a new PDF online, `n8n` captures it automatically.
- **Primary managed channel (Structured updates & forms)**: **Shared SharePoint/OneDrive PTJ Folders** (Channel 2) or an **Admin Upload endpoint** (Channel 4) for colleges and `CoPED`, where handbooks and `.docx` form templates are updated per semester rather than emailed campus-wide.

## Target automated pipeline architecture

Every channel should land files in a staging queue rather than writing directly to `data/uum_knowledge.db`.

```mermaid
flowchart TD
    E["Email Blast (allstaff -> llm-kb@uum.edu.my)"] --> N["n8n Intake Router"]
    S["PTJ SharePoint / OneDrive Sync"] --> N
    W["Scheduled PTJ Portal Poller"] --> N
    U["PTJ Admin Upload UI"] --> N

    N --> Q["Staging + SHA-256 Deduplication"]
    Q --> P["Hybrid Parser: Page-1 OCR + Layout Tables + Full Pages"]
    P --> L["Lifecycle & Supersession Classifier"]
    L -->|"No conflict (new topic)"| I["Incremental Embed & Atomic SQLite Update"]
    L -->|"Supersedes existing Active doc"| H["Pending Approval Queue (Telegram / Email / Admin UI)"]
    H -->|"Admin approves supersession"| I
    I --> R["Hot Reload via _ensure_fresh_sqlite()"]
    R --> V["Post-Ingest Smoke Check & Audit Log"]
```

### Five mandatory safeguards in the pipeline

1. **Sender and source allowlisting**: In email intake, `n8n` accepts attachments only from verified `@uum.edu.my` official sender addresses (e.g., `bendahari@uum.edu.my`, `rmc@uum.edu.my`, `hea@uum.edu.my`) and rejects personal forwards or non-document attachments (`.png` banners, email signatures).
2. **Content-hash deduplication and idempotency**: Compute SHA-256 before saving to `circular_forms/<Dept>/`. If the hash already exists in the tracker or staging log, skip silently so repeated portal polls or email forwards never create duplicates or re-run embeddings.
3. **Automated supersession detection (human-in-the-loop)**:
   - Run a two-stage detector on every newly ingested circular:
     1. **Deterministic regex** scanning pages 1 to 3 for Malay/English supersession clauses (`menggantikan`, `membatalkan`, `dibatalkan`, `pindaan kepada`, `supersedes`, `replaces`, `Pekeliling Bendahari Bil. X/YYYY`, `WP1.4`).
     2. **Structured LLM extraction** returning JSON: `{ref_no, effective_date, department, supersedes_refs[], affected_topics[]}`.
   - If the new circular matches an existing `Active` circular or rate schedule, hold the status flip in a **1-click approval notification** (sent via `n8n` to the KB maintainer on Telegram, Microsoft Teams, or email):
     - *"New circular detected: PB 10/2026 (effective 17 Aug 2026). Suggested to supersede: PB 3/2023, PB 8/2024, Kadar Elaun.pdf. [Approve & Publish] [Keep Both Active] [Reject]."*
   - This prevents false supersessions while keeping turnaround under 5 minutes.
4. **Transactional database swap and serialization lock**:
   - Run `scripts/pipeline.py` behind a single file lock (`/tmp/uum_pipeline.lock`) so overlapping webhook or cron triggers queue cleanly instead of hitting SQLite `database is locked` errors.
   - Use SQLite WAL mode (`PRAGMA journal_mode=WAL`) and commit the circular metadata, chunks, and FTS5 rebuild together, or write to a staging copy `uum_knowledge.db.new`, run the health check (`chunks > 0`, zero circular ID collisions), and atomically rename (`os.replace()`) over `uum_knowledge.db`.
5. **Post-ingest audit log and verification**:
   - Record every automated sync in a SQLite table (`ingest_audit_log`: timestamp, source channel, filename, SHA-256, doc_id, chunks added, superseded IDs, status).
   - Run a fast post-ingest check (`GET /health` + targeted search check for the new `ref_no`) and alert the admin if chunk count is 0 or embeddings fell back to offline hash vectors.

## Phased rollout plan for UUM

### Phase 1: Internal sync endpoint + `n8n` folder/portal watcher (1 to 2 days, no IT tickets needed)
- Add a token-protected `POST /api/internal/sync` endpoint in `web_app.py` (authenticated via `SYNC_API_TOKEN` header and guarded by a lock) that runs `run_sorter()` + `run_ingestion()` incrementally in a background worker and returns a JSON summary.
- Add an `n8n` scheduled workflow (every 6 hours) that polls `bendahari.uum.edu.my/pekeliling` and `rmc.uum.edu.my` for new PDF links, compares hashes against `ingest_audit_log`, downloads new files into `circular_forms/<Dept>/`, calls `POST /api/internal/sync`, and notifies the maintainer via email or Telegram.

### Phase 2: UUM official email intake + SharePoint PTJ folders (1 week, requires UUMIT mailbox/SharePoint setup)
- Request a dedicated service mailbox (`llm-kb@uum.edu.my`) subscribed to official PTJ circular distribution lists, connected to `n8n`'s Microsoft 365 / IMAP trigger.
- Sync a shared UUM OneDrive/SharePoint folder tree (one subfolder per PTJ) to `circular_forms/` via `rclone` or Microsoft Graph webhook in `n8n` so college admins and `CoPED` can drop new handbooks and `.docx` forms directly.

### Phase 3: Admin review UI for supersession and audit trail (1 to 2 weeks)
- Add an `/admin/sync` panel (restricted to admin accounts using the existing `src/auth.py` session system) showing recent auto-ingested documents, pending supersession approvals, and one-click rollback to the previous tracker/status if a draft was uploaded by mistake.
