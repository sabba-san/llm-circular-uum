# Phase 5: n8n Chat Webhook Workflow Guide

This guide covers starting, importing, activating, and testing the UUM Document Intelligence Hybrid RAG Chat Webhook in `n8n` (Phase 5).

## Step 1: Start both containers (`llm-uum` and `n8n`)

From your terminal inside `/home/abbas/llm_uum`:

```bash
docker compose up -d
```

- LLM UUM web app: `http://localhost:8000`
- n8n workflow editor: `http://localhost:5678`

## Step 2: Import the workflow

### Option A: CLI import and publish

```bash
docker exec llm_uum_n8n n8n import:workflow --input=/home/node/workflows/llm_uum_chat_webhook_workflow.json
docker exec llm_uum_n8n n8n publish:workflow --id=RlW9NCFZLsGQYvtd
docker restart llm_uum_n8n
```

### Option B: Import through the n8n web UI

1. Open `http://localhost:5678` in your browser and complete the local owner setup if prompted.
2. Click **Create Workflow** (or **Workflows** -> **Add Workflow**).
3. Open the `...` menu in the top right and select **Import from File...**.
4. Choose `n8n/llm_uum_chat_webhook_workflow.json`.

## Step 3: Activate and test the workflow

1. Open the imported workflow in the n8n canvas.
2. Set the **Active** toggle in the top right to **ON** so the production webhook `/webhook/uum-chat` listens for requests.
3. Send a test request from your terminal:

```bash
curl -s -X POST http://localhost:5678/webhook/uum-chat \
  -H "Content-Type: application/json" \
  -d '{"query":"Apakah syarat lantikan GRA di bawah geran penyelidikan?","scope":"RMC","filter_active":true}' | python3 -m json.tool
```

To test inside the n8n editor, click **Test workflow** (which listens on `/webhook-test/uum-chat`) and send a `POST` request to `http://localhost:5678/webhook-test/uum-chat`. All five nodes will execute and show the JSON response.

## Step 4: Screenshots for the Phase 5 report

Capture these three outputs for the industrial training report:

1. Visual workflow canvas (`http://localhost:5678`) showing the five connected nodes (`Webhook` -> `Prepare RAG Payload` -> `Query LLM UUM RAG` -> `Format Citations & Forms` -> `Respond to Webhook`) after execution.
2. Execution output JSON showing the grounded answer, `citations` with PDF preview URLs, `linked_forms`, and `follow_up_questions`.
3. Terminal IR evaluation table from `./venv/bin/python3 eval/run_ir_eval.py` showing `MRR@5 = 0.9120` and the `40:60` weight ablation sweep.
