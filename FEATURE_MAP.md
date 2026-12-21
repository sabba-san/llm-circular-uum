# Feature Map (`llm_uum`)

Compact index of user-facing views, HTTP routes, webhooks, CLIs, and core modules.

## 1. Primary 3-Pane Web App (Starlette + Uvicorn, Port `8000`)
- **Server Entry**: `web_app.py` (`app = Starlette(...)`)
- **HTML Shell & Assets**: `templates/index.html`, `static/app.js`, `static/styles.css`
- **Frontend Views & Handlers (`static/app.js`)**:
  - **Search & Synthesis (`#viewSearch`)**: `triggerSearch()`, `renderAssistantTurn()`, `renderLLMUUMMarkdown()`, `renderLinkedFormsChips()`
  - **Follow-Up Question Pills (`.followup-section`)**: `renderFollowUpQuestions()`
  - **Query Auto-Predict (`#autoPredictMenu`)**: `buildAutoPredictSuggestions()`, `updateAutoPredict()`, `renderAutoPredict()`
  - **Recents Thread Cache, Pinned Chats & Session Restore (`#threadsList`, `#savedChatsList`)**: `saveThreadHistory()`, `togglePinThread()`, `restoreSavedThread()`, `renderThreadHistory()`, `persistLastSession()`, `restoreLastSession()` (`localStorage["uum_threads"]`, `localStorage["uum_last_session"]`, Clear unpinned)
  - **Sidebar Demo Questions (`#sidebarDemoSection`, `#sidebarDemoList`)**: `renderSidebarDemoQuestions()` (curated EN/BM demo queries directly above `#kbStatsFooter`)
  - **Master Document Library (`#viewCatalog`)**: `loadCatalog()`, `renderCatalogItems()`
  - **My Saved Library (`#viewSaved`)**: `toggleSaveItem()`, `renderSavedChatsList()`, `renderSavedList()`, `clearAllFormDrafts()` (`localStorage["uum_saved_items"]`, `localStorage["uum_form_drafts"]` with 7-day expiry & cross-tab `storage` sync)
  - **Full-Page Form Workspace (`#viewFormStudio`, `/?form=<doc_id>`)**: `openFormBuilder()`, `openFormByDocId()`, `closeFormWorkspace()`, `renderFormBuilderSchema()` (`history.pushState`/`popstate`, 2-column sticky Checklist + Form Fields/UUM Experts editor, `Esc`/Back focus management)
  - **Right Pane — Sources & Live PDF/Document Viewer (`#rightPane`)**: `renderReferenceCards()`, `openDocumentInInspector()`, `renderBuilderSideShortcut()`, `switchRightTab()`

## 2. HTTP API Endpoints (`web_app.py`)
| Route | Handler | Backing Service / Data |
| :--- | :--- | :--- |
| `GET /` | `homepage` | Serves `templates/index.html` |
| `GET /health` | `health_check` | SQLite connectivity + table counts (`503` if missing or `chunks == 0`) |
| `GET /api/catalog` | `api_catalog` | `UUMAssistant.doc_registry` + live DB stats |
| `POST /api/ask` | `api_ask` | `UUMAssistant.ask(query, filter_active, scope, top_k, previous_query)` |
| `GET /api/doc/{doc_id}` | `api_doc_preview` | `UUMAssistant.get_document_preview(doc_id)` |
| `GET /api/form-template/{doc_id}` | `api_form_template` | `src.form_generator.get_form_template_schema` (checklist-first steps, curated multi-section schemas, and dynamic MS Word MCP schemas for `.docx` forms) |
| `POST /api/form-fill-official` | `api_form_fill_official` | `WordMCPClient` → `word_fill_uum_form` (in-memory layout-preserving `.docx` filling via MS Word MCP) |
| `POST /api/form-preview-filled` | `api_form_preview_filled` | `WordMCPClient` → `word_fill_uum_form` + `build_complete_proposal_preview` (returns unified complete proposal document preview, Gantt/budget tables, and live Word XML fill report) |
| `POST /api/form-autofill` | `api_form_autofill` | `src.form_generator.autofill_form_fields` (safe context extraction with sensitive-ID guard) |
| `POST /api/form-extract-file` | `api_form_extract_file` | `src.form_generator.extract_uploaded_document_text` (extracts text from uploaded CV/Resume/Proposal `.pdf`, `.docx`, `.txt` for Quick Auto-Fill) |
| `GET /api/uum-experts/search` | `api_uum_experts_search` | `src.uum_experts.search_uum_experts` (lookup UUM academics by Name or Staff ID `nopkj` on `experts.uum.edu.my`) |
| `GET /api/uum-experts/profile/{staff_id}` | `api_uum_experts_profile` | `src.uum_experts.get_uum_expert_profile` (retrieves Name, Staff ID, School, Position, Phone, Email & 3-year Grants/Publications) |
| `POST /api/mcp/word` | `api_mcp_word_rpc` | Streamable HTTP JSON-RPC 2.0 endpoint for `WordMCPServer` (strictly in-memory; rejects `output_path`) |
| `GET /api/mcp/word/info` | `api_mcp_word_info` | MS Word MCP server capabilities & registered tools metadata |
| `GET /api/file/{doc_id}` | `api_serve_file` | Path-jailed (`ALLOWED_DOCS_DIR`) file serving + RFC 5987 UTF-8 header |
| `GET /api/document/{doc_id}/preview` | `api_serve_file` | Inline PDF/image preview (`Content-Disposition: inline`) |
| `GET /api/document/{doc_id}/download` | `api_serve_file` | Attachment download (`Content-Disposition: attachment`) |

## 3. Webhooks & Automation
- **n8n Automation Webhook (Port `5678`)**: `n8n/llm_uum_chat_webhook_workflow.json` (`POST /webhook/uum-chat` → `http://llm-uum:8000/api/ask`), guide in `docs/N8N_WORKFLOW_GUIDE.md`

## 4. CLI Entrypoints & Evaluation (`scripts/`, `eval/`)
- `scripts/pipeline.py`: Unified 1-click sync (`--all`, `--circulars-only`, `--college-only`, `--clean`, `--force-ocr`, `--force-reembed`)
- `scripts/ingest.py`: Chunking & vector indexing CLI (`--circulars-only`, `--college-only`, `--force-reembed`)
- `scripts/sort.py`: PTJ circular/form metadata & OCR scanner (`src.tracker_sorter.main`)
- `scripts/ask.py`: CLI Q&A assistant (one-shot & `-i` interactive mode)
- `scripts/convert_forms_to_docx.py`: Makes every non-`.docx` form fillable (`make_forms_fillable`, also run as `scripts/pipeline.py` step 3, `--skip-fillable` to opt out): (A) Word conversion of `.pdf`/`.doc` via Microsoft Word on the Windows host (WSL, `powershell.exe`), kept as `circular_forms/.word_converted/<rel>.docx` when >= `MIN_FIELDS` readable labels; (B) otherwise an original-layout overlay map `<rel>.overlay.json` from `src/form_overlay.py` (`.doc`/`.xls`/`.xlsx` pages from an Office-rendered `<rel>.render.pdf`, `office_batch(..., "pdf")` with Word/Excel COM); (C) if vision fails, a re-typed fill-in sheet `<rel>.fillsheet.docx` from `src/form_fillsheet.py`. Skip decisions (not a form / looks filled in) in `.word_converted/skipped.json` (`--dry-run`, `--limit`, `--force`, `--no-word`, `--redo-junk`, `--redo-fillsheets` upgrades fill-in sheets to overlays)
- `scripts/word_mcp_server.py`: Standalone stdio MS Word MCP server (`./venv/bin/python scripts/word_mcp_server.py`; guide in `docs/WORD_MCP_GUIDE.md`)
- `eval/run_ir_eval.py`: Phase 5 IR benchmark (`P@K`, `R@K`, `MRR@K`, `nDCG@K`, weight ablation) against `eval/datasets/bilingual_eval_set.json` -> `eval/results/baseline_results.json`
- `eval/run_gen_eval.py`: End-to-end generation benchmark (20 cases, 4 deterministic checks + cross-provider LLM-as-a-Judge) against `eval/datasets/generation_eval_set.json` -> `eval/results/gen_eval_results.json` & `eval/results/GEN_EVAL_ANALYSIS.md`
- `scripts/check_bm_ui.mjs`: Bahasa Melayu UI check (default `scripts/verify` step `bm-ui`): own offline server + headless Chrome, opens /welcome, /login, /register, Catalog, Saved and Form Studio with `uum_lang=ms` and fails on English UI text (i18n.js EN values that BM translates, plus known phrases), raw i18n keys, a missing EN/BM switch, or the old fill-action names; `--shots <dir>` saves EN/BM screenshots
- `scripts/verify`: Unified verification CLI (`--eval`, `--render` page-count check of filled vs blank forms via LibreOffice or Word-on-WSL in `tests/test_page_count.py`, `--ui-fuzz`, `--ui-fuzz-offline`, `--verbose`)

## 5. Core Domain Package (`src/`)
- `src/search.py`: `UUMAssistant` (40:60 hybrid BM25 + vector search, `expand_query_tokens`, `_should_carry_previous_query`, `_extract_reference_codes`, `_generate_follow_up_questions`, `_ensure_fresh_sqlite`)
- `src/ai_provider.py`: `AIProvider` (Auto-discovered Gemini Flash + automatic Groq Cloud takeover on 429/quota cooldown + OpenRouter + Tier 4 Offline Extractive Engine; `extract_cited_source_indices`, `is_abstention_response`, `get_embedding`, `batch_get_embeddings`, `find_root_dir`, `load_env`)
- `src/db.py`: Dual-mode DB schema & helpers (`setup_sqlite`, `setup_postgresql`, `rebuild_sqlite_fts`)
- `src/form_generator.py`: UI-agnostic checklist & submission steps builder, deep multi-section schemas (`FORM-RMC-060`, `FORM-RMC-073` Sections A–G + Enclosed Appendix A Full Proposal/Flow Chart/Gantt Chart, `FORM-BEN-036`, `FORM-RMC-069`, `CFORM-UNI-006`), `build_complete_proposal_preview`, 1-step `staff_id_lookup` metadata, shared-field auto-propagation, safe budget auto-sum, and privacy-guarded auto-fill (`autofill_form_fields`)
- `src/uum_experts.py`: Pinned `https://experts.uum.edu.my` client & parser (`search_uum_experts` supporting Name & 1–10 digit Staff ID, `get_uum_expert_profile` combining `researcher_info.aspx` + `researcher_print.aspx`, 3-year research project & categorized publication parsers, TTL cache)
- `src/form_fillsheet.py`: Fill-in sheets for scanned PDF / image / Excel forms: `extract_form_text` (pdftotext or cached page OCR, xlsx/xls/doc/png extractors), `read_form_fields` (`AIProvider.complete_json`, Gemini then Groq, skips non-forms and filled-in copies), `build_fillsheet_docx` (label | empty-cell tables the Word MCP inspector detects), `generate_fillsheet`
- `src/form_overlay.py`: Original-layout Word copies of picture-only forms: `page_images` (pdftoppm / image), `read_overlay_fields` (Gemini vision via `AIProvider.complete_json(images=...)`, one call per page, field boxes), `build_overlay_docx` (page picture behind the text + one positioned `w:framePr` frame per answer + signature pictures), `load_signature` / `parse_signatures` (PNG/JPG data URL, <= 1 MB, <= 2000 px, white made transparent, memory only), `overlay_sections` / `overlay_sections_preview` (Form Studio schema and preview), `fill_overlay_form`
- `src/docx_images.py`: Pictures in `.docx`: `add_image`, `inline_picture_xml`, `anchored_picture_xml`, `insert_signatures` (e-signature into the mapped cell of a dynamic Word form; fields flagged by `word_mcp.SIGNATURE_LABEL_RE`)
- `src/word_mcp.py`: Standards-compliant MS Word (`.docx`) MCP JSON-RPC 2.0 Server (`WordMCPServer`), in-process client (`WordMCPClient`), XML DTD/ENTITY hardening, `append_proposal_appendix_to_docx`, `parse_gantt_milestones`, dynamic `.docx` inspector, and namespace-/split-run-safe OpenXML editor
- `src/ingestion.py`: PTJ circulars (`CIRC-*`, `CIRC-JUU-*`, `CIRC-ACE-*`, `CIRC-CPD-*`) & admin forms (`FORM-*`, `FORM-ACE-*`, `FORM-CPD-*`) multi-page OCR chunker (with `Password:` redaction & `.ocr_page_cache.json`) and embedder (`data/trackers/circular_Forms_tracker.xlsx`)
- `src/college_ingestion.py`: College handbooks (`CDOC-*`) & college forms (`CFORM-*`) chunker and embedder (`data/trackers/college_documents_tracker.xlsx`)
- `src/college_extractor.py`: Multi-format text, tabular calendar (`pdftotext -layout`), & OCR extractor (`extract_document_chunks`)
- `src/tracker_sorter.py`: PTJ folder scanner, metadata/OCR parser, and `ExcelWriter`
- `src/college_tracker.py` & `src/college_organizer.py`: College folder organizer and tracker generator

## 6. Data, Config & Tests
- `data/uum_knowledge.db`: Local SQLite FTS5 + vector knowledge base (also supports `DATABASE_URL` PostgreSQL + `pgvector`)
- `circular_forms/.word_converted/`: Fillable copies of non-`.docx` forms: `<rel>.docx` (Word conversion, official layout) `<rel>.overlay.json` (original-layout overlay, page pictures from the source or `<rel>.render.pdf`) or `<rel>.fillsheet.docx` (re-typed fill-in sheet). `UUMAssistant._load_doc_registry` points `file_path` at the copy (word > overlay > fillsheet), keeps the official file in `source_file_path` (preview, download, chunk metadata) and sets `converted_kind` (`word` / `overlay` / `fillsheet`) for the Form Studio badge. `/api/form-fill-official` and `/api/form-preview-filled` build overlays without the Word MCP and accept `signatures: {field_key: data URL}` (signature fields: overlay type `signature`, or dynamic Word labels matching Tandatangan/Signature; curated official mappings stay sign-on-paper)
- `data/trackers/`: Master Excel trackers (`circular_Forms_tracker.xlsx`, `college_documents_tracker.xlsx`)
- `tests/`: `pytest` suite (`test_search.py`, `test_ai_provider.py`, `test_ingestion.py`, `test_web_app.py`) and Bombadil property-based UI specification (`tests/bombadil/llm_uum.spec.ts`)
- `docker-compose.yml`, `Dockerfile`, `scripts/docker-entrypoint.sh`: Containerized `llm-uum` (`:8000`) and `n8n` (`:5678`) stack
- `pyproject.toml`, `requirements-dev.txt`, `package.json`: Linter (`ruff`), type-checker (`mypy`), dev/test dependencies, and `@antithesishq/bombadil`
