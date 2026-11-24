# Teammate Sync Guide: Updating to the 717-Document 3-Pane UI

If a teammate's machine still shows the old "UUM Consensus" single-page search screen with 249 circulars and forms, follow these steps to update their checkout to the 3-pane web application with 717 indexed documents and 13,622 chunks.

## Why the screen looks different

| Symptom on Teammate's Machine | Root Cause | Fix |
| :--- | :--- | :--- |
| Header says `UUM Consensus` instead of `UUM Guide & Forms` | Checkout is on an older git commit or branch | `git pull origin main` |
| Catalog shows only 249 documents (175 circulars, 74 forms) | Local `data/uum_knowledge.db` was built before college documents and JUU statutes were ingested | Run `python3 scripts/ingest.py` to index all 717 documents |
| Single-page search bar without 3-pane chat or PDF viewer | Old container image or stale server process | Rebuild with `docker compose up -d --build` or restart `uvicorn` |

## Upgrade steps

### Option A: Docker Compose

Run these commands inside the repository root:

```bash
# 1. Fetch the latest code from GitHub
git pull origin main

# 2. Stop existing containers
docker compose down

# 3. Rebuild and start the stack
docker compose up -d --build
```

> **Note:** `scripts/docker-entrypoint.sh` checks whether `data/uum_knowledge.db` is missing college documents and runs `scripts/ingest.py` automatically on container startup.

Open `http://localhost:8000` in your browser.

### Option B: Native Python virtual environment

If running without Docker:

```bash
# 1. Fetch the latest code
git pull origin main

# 2. Activate the virtual environment
source venv/bin/activate       # Linux / macOS
# or: venv\Scripts\activate   # Windows PowerShell

# 3. Ingest the 717-document catalog
python3 scripts/ingest.py

# 4. Start the web server
python3 -m uvicorn web_app:app --host 0.0.0.0 --port 8000 --reload
```

Open `http://localhost:8000` in your browser.

## Verification checklist

After loading `http://localhost:8000`, verify:

1. Sidebar brand title reads `UUM Guide & Forms`.
2. The `Documents & Forms` badge in the left sidebar shows `717`.
3. The layout renders three panes: left navigation sidebar, center chat and synthesis view, and right sources and PDF inspector pane.
4. Clicking an inline citation pill (such as `Source 1 · p.1`) opens the cited PDF page in the right pane.
