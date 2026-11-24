# UUM Circular & Project Document Intelligence System (LLM)

Search and citation system for Universiti Utara Malaysia (UUM) circulars, academic handbooks, guidelines, and official forms.  
*Prepared by: Ahmad Abbas & Lia*  
*Universiti Utara Malaysia (UUM)*

## Project overview

The UUM Circular & Project Document Intelligence System indexes official university circulars (*Pekeliling*), standard operating procedures, academic handbooks, and downloadable forms across UUM's centers of authority (PTJs) and colleges:

- Research Management Centre (RMC)
- Jabatan Bendahari (Bursar's Office)
- Innovation & Commercialization Center (ICC)
- Jabatan Undang-Undang (JUU / Legal Office)
- Colleges and academic units (CAS, COB, COLGIS, and HEA university-wide calendars and forms)

Students, researchers, and staff can ask questions in Bahasa Melayu or English to retrieve grounded answers, page and clause citations, and the required forms to download.

## Repository structure

```
llm_uum/
├── web_app.py                     # 3-pane web server and PDF inspector (Starlette + Uvicorn, port 8000)
├── Dockerfile                     # Container image definition (Python 3.12 + Poppler + Tesseract)
├── docker-compose.yml             # Docker Compose stack (llm-uum + n8n)
├── .env.example                   # Environment configuration template
├── requirements.txt               # Core Python dependencies
├── README.md                      # Project documentation and usage guide
│
├── templates/                     # Web UI HTML template (index.html)
├── static/                        # Web UI frontend assets (app.js, styles.css)
│
├── src/                           # Core domain package
│   ├── __init__.py                # Package initializer
│   ├── ai_provider.py             # Multi-provider LLM client (Gemini Flash + Groq Cloud failover + OpenRouter)
│   ├── db.py                      # Dual-mode database setup (PostgreSQL + pgvector / SQLite FTS5)
│   ├── ingestion.py               # PTJ circular and form chunking, embedding, and ingestion
│   ├── search.py                  # Hybrid search (BM25 + dense vector retrieval)
│   ├── tracker_sorter.py          # PTJ folder scanner, OCR fallback, and tracker generator
│   ├── college_extractor.py       # College document and tabular academic calendar extractor
│   ├── college_ingestion.py       # College document chunking and DB ingestion
│   ├── college_organizer.py       # College document folder organizer
│   └── college_tracker.py         # College document Excel tracker generator
│
├── scripts/                       # CLI entrypoints, verification, and container startup
│   ├── pipeline.py                # Unified sync pipeline (sort + ingest)
│   ├── ingest.py                  # Chunking and database ingestion CLI
│   ├── ask.py                     # Q&A assistant CLI (one-shot and interactive mode)
│   ├── sort.py                    # Circular and form auto-sorter and OCR CLI
│   ├── docker-entrypoint.sh       # Container startup and DB verification script
│   ├── check_boundaries.py        # Architectural boundary and JS/TS anti-slop checker
│   └── verify                     # Unified verification CLI (lint, types, boundaries, tests, IR eval, UI fuzz)
│
├── eval/                          # Retrieval and generation evaluation suite
│   ├── run_ir_eval.py             # IR retrieval benchmark (36 bilingual queries)
│   ├── run_gen_eval.py            # End-to-end generation benchmark (20 cases + LLM judge)
│   ├── datasets/                  # Golden evaluation JSON datasets
│   └── results/                   # Benchmark JSON outputs and GEN_EVAL_ANALYSIS.md
│
├── tests/                         # Pytest unit suite and Bombadil UI property spec
│
├── docs/                          # System documentation
│   ├── LLM_UUM_Proposal.md        # Industrial training proposal (Markdown)
│   ├── LLM_UUM_Proposal.docx      # Industrial training proposal (Word .docx)
│   ├── N8N_WORKFLOW_GUIDE.md      # n8n webhook integration guide
│   ├── TEAM_SYNC_GUIDE.md         # Teammate upgrade guide
│   └── archive/                   # Archived PRD reference document
│
├── data/                          # Local knowledge base, trackers, and cache (Docker volume)
│   ├── uum_knowledge.db           # SQLite FTS5 full-text and vector database (git-ignored)
│   ├── trackers/                  # Master Excel trackers (circular_Forms_tracker.xlsx and college_documents_tracker.xlsx)
│   └── .metadata_cache.json       # Pre-extracted metadata and OCR cache
│
└── circular_forms/                # Collected document corpus (717 official UUM documents)
    ├── Bedahari/                  # Jabatan Bendahari collection
    ├── RMC/                       # Research Management Centre collection
    ├── ICC/                       # Innovation & Commercialization collection
    ├── JUU/                       # Jabatan Undang-Undang / Legal collection
    └── College_documents/         # CAS, COB, COLGIS, and university-shared academic calendars and handbooks
```

## Quick start

### 1. Installation

Clone the repository and set up a virtual environment:

```bash
git clone https://github.com/sabba-san/llm-circular-uum.git
cd llm-circular-uum

python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure environment (`.env`)

Copy the example template:

```bash
cp .env.example .env
```

Edit `.env` to set your keys:

- `DATABASE_URL`: Leave blank to use the local SQLite database (`data/uum_knowledge.db`), or provide a PostgreSQL connection URL (such as Neon or Supabase).
- `GEMINI_API_KEY`: Free-tier key from [Google AI Studio](https://aistudio.google.com/app/apikey).
- `GROQ_API_KEY`: Optional fallback key from [Groq Console](https://console.groq.com/keys).
- `OPENROUTER_API_KEY`: Optional secondary fallback key from [OpenRouter](https://openrouter.ai).

> **Note**: If no API keys are configured, the server runs in Offline Extractive Mode and returns direct clause excerpts and form links from the local index.

## Web interface

### 3-pane web application and document inspector (`web_app.py`, port 8000)

The web application provides a 3-pane layout with a conversational search view, clickable inline citations, and a side-by-side PDF and form viewer:

```bash
# Run natively
python3 -m uvicorn web_app:app --host 0.0.0.0 --port 8000 --reload

# Or run via Docker Compose
docker compose up -d --build
```

Open `http://localhost:8000` in your browser.

> **Teammate sync**: If a teammate's machine still shows the legacy single-page 249-document search screen, follow the [Teammate Sync Guide](docs/TEAM_SYNC_GUIDE.md) to update their database to the 717-document 3-pane application.

### Web capabilities

- Bilingual RAG Q&A in English and Bahasa Melayu with multi-turn thread history, clickable `[Source N]` citations that jump to the cited page, a resizable PDF viewer, and downloadable form chips for cited sources.
- Document catalog for filtering and browsing all 717 official UUM circulars, handbooks, and forms by college, PTJ, document type, or keyword.
- Multi-provider AI routing that auto-discovers current Gemini Flash and Groq models and switches to Groq Cloud when Gemini returns HTTP `429` quota limits.

## CLI commands

### 1. Unified sync pipeline (`scripts/pipeline.py`)

When you add new circulars or forms under `circular_forms/`, run:

```bash
python3 scripts/pipeline.py
```

This script scans `circular_forms/` across all PTJs (RMC, Bendahari, ICC, JUU) and colleges, extracts metadata and OCR text, updates [`data/trackers/circular_Forms_tracker.xlsx`](./data/trackers/circular_Forms_tracker.xlsx) and [`data/trackers/college_documents_tracker.xlsx`](./data/trackers/college_documents_tracker.xlsx), embeds only new or modified chunks, and rebuilds the SQLite FTS5 index.

Options:

```bash
# Clean Windows artifact files (:Zone.Identifier / desktop.ini)
python3 scripts/pipeline.py --clean

# Force full re-embedding from scratch
python3 scripts/pipeline.py --force-reembed
```

### 2. Ask assistant (`scripts/ask.py`)

Run a one-shot query:

```bash
python3 scripts/ask.py "Berapakah kadar bayaran penceramah luar untuk kakitangan swasta?"
```

Or launch interactive chat mode:

```bash
python3 scripts/ask.py -i
# or
python3 scripts/ask.py --interactive
```

Example queries:

- *"Apakah syarat lantikan GRA di bawah geran penyelidikan?"*
- *"Bagaimana proses permohonan pendahuluan diri untuk perjalanan rasmi?"*
- *"Apakah borang yang perlu diisi bagi pelupusan aset universiti?"*

### 3. Ingest and chunk documents (`scripts/ingest.py`)

Parse all circulars, academic handbooks, and forms from `data/trackers/`, split text into clause-level chunks, compute 768-dimensional vector embeddings, and build the search index:

```bash
python3 scripts/ingest.py
```

This indexes 13,622 chunks across 717 documents in PostgreSQL (`pgvector`) when `DATABASE_URL` is set, or local SQLite FTS5 by default.

### 4. Auto-sort documents and update tracker (`scripts/sort.py`)

Scan `circular_forms/`, extract metadata from text and OCR, link forms to governing circulars, and update [`data/trackers/circular_Forms_tracker.xlsx`](./data/trackers/circular_Forms_tracker.xlsx):

```bash
python3 scripts/sort.py
```

Options:

```bash
# Clean Windows artifact files (:Zone.Identifier / desktop.ini)
python3 scripts/sort.py --clean

# Export extracted metadata to JSON
python3 scripts/sort.py --export-json metadata.json

# Force full re-extraction and OCR ignoring cache
python3 scripts/sort.py --force-ocr
```

### 5. Verification suite (`scripts/verify`)

Run lint (`ruff`), type checking (`mypy`), architectural and JS/TS anti-slop boundaries, unit tests (`pytest`), and API smoke tests:

```bash
./scripts/verify
./scripts/verify --eval
./scripts/verify --ui-fuzz
```

## Multi-provider AI architecture

`src/ai_provider.py` routes synthesis across four tiers:

```
User Query
    │
    ▼
[Hybrid Search Engine] (40:60 Semantic Vector + BM25 Keyword Retrieval)
    │
    ▼
Top Retrieved Context Chunks (Clause, Page, Ref No, Forms)
    │
    ├── Tier 1: Google Gemini Flash (auto-discovered, e.g. gemini-2.5-flash)
    │       └── HTTP 429 / Error ──► Tier 2: Groq Cloud (auto-discovered, e.g. openai/gpt-oss-120b)
    │                                     └── Error ──► Tier 3: OpenRouter
    │                                                       └── No Keys ──► Tier 4: Offline Extractive Engine
    ▼
Synthesized Answer with Inline Citations and Cited Forms
```

## Document corpus statistics

- Total indexed documents: 717 across PTJ and college collections
  - PTJ circulars: 189 (141 Active, 48 Superseded across Jabatan Bendahari, RMC, ICC, and JUU)
  - PTJ forms: 74 (KEW.PA series, RMC 001 to 023, BEN series, and related checklists)
  - College academic documents: 223 (calendars, handbooks, programmes, guidelines, and rubrics)
  - College forms: 231 (student, staff, and practicum forms across CAS, COB, COLGIS, and HEA)
- Semantic text chunks: 13,622 chunks indexed with section headings and page citations

## Project phases

| Phase | Focus | Status |
| :--- | :--- | :--- |
| Phase 1 | Data collection and cataloging (RMC, Bendahari, ICC, JUU, and colleges) | Completed |
| Phase 2 | Cleaning, parsing, chunking, and dual database setup (PostgreSQL + SQLite) | Completed |
| Phase 3 | Hybrid RAG pipeline, multi-provider failover, and CLI assistant | Completed |
| Phase 4 | 3-pane Starlette web UI, live PDF inspector, and Docker stack | Completed |
| Phase 5 | Bilingual IR evaluation, generation benchmark, n8n webhook, and UI fuzzing | Completed |
