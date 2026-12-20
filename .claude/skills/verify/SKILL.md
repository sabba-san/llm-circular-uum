---
name: verify
description: Launch an isolated LLM UUM web app (Starlette, web_app.py) plus headless Chrome and drive it like a user to prove a UI or API change works — asking questions, browsing the document catalog, filling forms, signing up. Use after changing web_app.py, static/app.js, templates/, or src/ behaviour a user can see. This drives the real app; `./scripts/verify` (lint, tests, smoke) is a different thing and still required by AGENTS.md.
---

# verify: drive the LLM UUM web app

Primary surface: the 3-pane web UI at `/` (`templates/index.html` + `static/app.js`). Other surfaces: `/register` and `/login` pages, the JSON API in `web_app.py` (curl it), and the CLIs in `scripts/` (`ask.py`, `pipeline.py`), which this skill does not cover.

All helpers live in `.claude/skills/verify/scripts/` and run from the repo root.

## Rules

- **Never drive port 8000.** That is the user's own dev server (`uvicorn --reload`). `launch.sh` refuses it. Use 18000 (default) or another free port; two runs side by side need two ports (18000, 18100, ...).
- The knowledge store is shared and read-only for these journeys (Postgres from `DATABASE_URL` in `.env`, else `data/uum_knowledge.db`). Accounts are isolated: `USERS_DB_PATH` points at a scratch SQLite file per run. Do not run `scripts/pipeline.py` or ingestion from a verify run: that writes the shared knowledge store.
- Default LLM mode is **offline**: cloud keys are blanked and `OLLAMA_FALLBACK=0`, so `/api/ask` answers from the extractive engine (a yellow "Limited mode · excerpts only" banner). That is deterministic and spends no Gemini quota (free tier is ~20 requests a day). Pass `--live-llm` only when the change is about AI-written answers, and say so in the proof.

## Launch

```bash
.claude/skills/verify/scripts/launch.sh            # port 18000, CDP 19000, offline LLM
.claude/skills/verify/scripts/launch.sh 18100 --live-llm
```

Ready means the last two lines print:

```
ready: app http://127.0.0.1:18000  cdp 19000  state /tmp/uum-verify-18000  evidence /home/abbas/llm_uum/verify-out/<stamp>-18000  llm=offline
PORT=18000 CDP=19000 STATE=/tmp/uum-verify-18000 EVIDENCE=...
```

`launch.sh` only reports ready once `/health` returns 200 (the DB has chunks) and Chrome's CDP answers; startup takes ~5–15 s while the search index loads. It starts uvicorn without `--reload` (code changes need a relaunch) and `google-chrome --headless=new` at 1440×900, both under `setsid` with pids in `$STATE`. It fails loudly if a port is taken or `$STATE` is left over; run `cleanup.sh <port>` in that case.

No migrations or seeds are needed: the users DB schema is created on first use, and the knowledge store is whatever the user's checkout already has. If `/health` is 503 with `chunks == 0`, the knowledge base is empty: report that and do not try to ingest.

## Doctor

```bash
.claude/skills/verify/scripts/doctor.sh 18000
```

Read-only. Checks both pids are alive, port 18000 is owned by our server pid (not some other process), `/health` is `"status":"ok"`, CDP answers, and prints the git commit plus how many app files are dirty (uncommitted changes are what you are testing, so expect a non-zero count). Ends with `DOCTOR OK` or `DOCTOR FAIL` and exit 1. Run it first whenever anything looks off.

## Drive

`drive.mjs` talks CDP to the Chrome that `launch.sh` started. No npm dependency: it needs only Node ≥ 22 (global `WebSocket`). One command per call; the page state carries between calls. Any failure prints `FAIL ...` and exits 1, so chain steps with `&&`.

```bash
D=".claude/skills/verify/scripts/drive.mjs 19000"   # CDP port = app port + 1000
node $D goto http://127.0.0.1:18000/
node $D wait '#queryInput'                          # visible element, default 20 s
node $D type '#queryInput' 'How do I apply for annual leave?'   # real click, then keyboard insertText
node $D press Enter                                 # Enter | Escape | Tab
node $D click '#navCatalog'                         # mouse click at the element's centre
node $D waitjs '!document.querySelector(".btn-cancel-turn")' 90000
node $D text '#turnsContainer .turn-assistant'      # innerText
node $D eval 'localStorage.uum_threads'             # read-only checks only
node $D shot "$EVIDENCE/03-answer.png"
```

Stable handles, all ids from `templates/index.html`: `#queryInput`, `#btnSubmitQuery`, `#navSearch`, `#navCatalog`, `#navSaved`, `#btnNewThread`, `#catSearchInput`, `#catalogList`, `#refsCardsList`, `#viewerDocTitle`, `#viewFormStudio`, `#formStudioTitle`, `#btnFormStudioSave`, `#accountBlock`. Classes rendered by `static/app.js`: `.turn-user`, `.turn-assistant`, `.turn-assistant-actions` (appears when an answer finishes), `.btn-cancel-turn` (exists only while one is pending), `.catalog-item-card`, `.btn-cat-fill`, `.ref-card`. Form fields are `#bf_<DOC_ID>_<field_key>`. Use `eval` only to read state (localStorage, counts, `fetch('/api/auth/me')`); never call app functions or set values through it — that skips the user path.

Which journeys to run, with exact steps and end states: `features/README.md`.

API-only checks: `curl -s http://127.0.0.1:18000/api/catalog`, `curl -s -X POST http://127.0.0.1:18000/api/ask -H 'content-type: application/json' -d '{"query":"..."}'`. POSTs other than `/api/ask` need the CSRF cookie and header, so drive those through the browser.

## Evidence

Everything goes in `$EVIDENCE` = `verify-out/<stamp>-<port>/` (gitignored). `cleanup.sh` copies `server.log` into it. Name screenshots by step order (`01-home.png`, `02-typed.png`, `03-answer.png`).

Proof standards:
- Drive the real user path: clicks, typing, Enter. No calling `app.js` functions, no test-only endpoints, no setting `.value` by script.
- Capture the action and the result: a screenshot before the action (form filled, query typed) and after (answer rendered, page reloaded with the value back).
- Check the side effects as well as the screen: `localStorage` keys (`uum_threads`, `uum_saved_items`, `uum_form_drafts`), rows in `$STATE/users.db` (read them with `./venv/bin/python -c "import sqlite3; ..."`, since there is no `sqlite3` CLI), `/api/auth/me`, and the lines `$STATE/server.log` writes for the request.
- Offline mode is a production fallback (the app ships the extractive engine for when providers fail), not a mock. A proof made offline does not prove anything about AI-written answer text.
- Look at the screenshots (Read the PNG) before you claim a visual result.

## Cleanup

```bash
.claude/skills/verify/scripts/cleanup.sh 18000
```

It kills only the process groups whose pids `launch.sh` recorded (never by name), deletes `$STATE` (the scratch users DB and Chrome profile), and keeps `verify-out/<stamp>-<port>/`. Run it after every run, including failed ones. Check that it worked with `ss -ltn | grep -E ':(18000|19000)\b'`, which should print nothing.

## Helpers

| Script | Invocation |
| --- | --- |
| `scripts/launch.sh` | `launch.sh [PORT] [--live-llm]` |
| `scripts/doctor.sh` | `doctor.sh [PORT]` |
| `scripts/drive.mjs` | `node drive.mjs <CDP_PORT> <goto\|wait\|waitjs\|click\|type\|press\|text\|eval\|shot> [args]` |
| `scripts/cleanup.sh` | `cleanup.sh [PORT]` |

Chrome is `google-chrome` on PATH (`/usr/bin/google-chrome`, also linked as `/usr/local/bin/chromium`). The Bombadil UI fuzz in `./scripts/verify --ui-fuzz` is a separate property-based harness with its own server start-up. It does not use these helpers.
