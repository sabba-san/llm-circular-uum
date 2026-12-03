#!/usr/bin/env python3
"""
LLM UUM — Academic & Circular Document Intelligence Web Server
Built with Starlette + Uvicorn, serving a 3-pane LLM UUM UI:
  1. Left Sidebar: Threads, My Saved Library, Master Catalog & Scope Filters
  2. Center Pane: AI Synthesis with Clickable Inline Citations & Form Chips
  3. Right Pane: LLM UUM Reference Cards & Live PDF / Document Inspector

Usage:
    ./venv/bin/uvicorn web_app:app --host 127.0.0.1 --port 8000 --reload
"""

import base64
import os
import mimetypes
import threading
from urllib.parse import quote, unquote
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse, FileResponse, HTMLResponse, Response
from starlette.routing import Route, Mount
from starlette.staticfiles import StaticFiles
from src.ai_provider import load_env, find_root_dir
from src.db import get_sqlite_path, get_kb_health_stats
from src.form_generator import (
    autofill_form_fields,
    build_complete_proposal_preview,
    create_word_mcp_client,
    create_word_mcp_server,
    extract_uploaded_document_text,
    get_form_template_schema,
    is_official_docx_fillable,
    sanitize_docx_filename,
)
from src.search import UUMAssistant
from src.uum_experts import UUMExpertsError, extract_staff_id_token, get_uum_expert_profile, search_uum_experts

load_env()

ROOT_DIR = os.path.realpath(find_root_dir())
ALLOWED_DOCS_DIR = os.path.realpath(os.path.join(ROOT_DIR, "circular_forms"))
SQLITE_DB = get_sqlite_path()
TEMPLATE_PATH = os.path.join(ROOT_DIR, "templates", "index.html")
STATIC_DIR = os.path.join(ROOT_DIR, "static")

os.makedirs(STATIC_DIR, exist_ok=True)
os.makedirs(os.path.dirname(TEMPLATE_PATH), exist_ok=True)

ALLOWED_SCOPES = {
    "All", "All UUM", "Circulars", "Colleges",
    "CAS", "COB", "COLGIS", "HEA",
    "RMC", "Bendahari", "ICC", "JUU", "CoPED",
}

_assistant = None
_assistant_lock = threading.Lock()
_word_mcp_server = None
_word_mcp_client = None


def get_assistant():
    global _assistant
    if _assistant is None:
        with _assistant_lock:
            if _assistant is None:
                _assistant = UUMAssistant()
    else:
        _assistant._ensure_fresh_sqlite()
    return _assistant


def get_word_mcp_server():
    """Return the HTTP-safe in-memory MS Word MCP Server (`allow_disk_output=False`)."""
    global _word_mcp_server
    if _word_mcp_server is None:
        _word_mcp_server = create_word_mcp_server(
            root_dir=ROOT_DIR,
            allowed_docs_dir=ALLOWED_DOCS_DIR,
            doc_registry_getter=lambda: get_assistant().doc_registry,
            allow_disk_output=False,
        )
    return _word_mcp_server


def get_word_mcp_client():
    """Return the in-process MS Word MCP Client bound to the HTTP-safe MCP server."""
    global _word_mcp_client
    if _word_mcp_client is None:
        _word_mcp_client = create_word_mcp_client(
            root_dir=ROOT_DIR,
            allowed_docs_dir=ALLOWED_DOCS_DIR,
            doc_registry_getter=lambda: get_assistant().doc_registry,
            allow_disk_output=False,
        )
    return _word_mcp_client


async def homepage(request):
    """Serve the 3-pane LLM UUM SPA shell."""
    if not os.path.exists(TEMPLATE_PATH):
        return HTMLResponse("<h1>Template not found</h1>", status_code=500)
    with open(TEMPLATE_PATH, "r", encoding="utf-8") as f:
        html_content = f.read()
    headers = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "SAMEORIGIN",
        "Referrer-Policy": "strict-origin-when-cross-origin",
    }
    return HTMLResponse(html_content, headers=headers)


async def api_catalog(request):
    """Return knowledge base statistics and all cataloged documents & forms."""
    ast = await run_in_threadpool(get_assistant)
    items = list(ast.doc_registry.values())

    health = await run_in_threadpool(get_kb_health_stats, SQLITE_DB)
    total_chunks = health.get("chunks", 0)
    active_circulars = health.get("documents", {}).get("active_circulars", 0)

    stats = {
        "total_documents": len(items),
        "total_circulars": sum(1 for x in items if x.get("doc_type") == "circular"),
        "active_circulars": active_circulars,
        "total_admin_forms": sum(1 for x in items if x.get("doc_type") == "admin_form"),
        "total_college_docs": sum(1 for x in items if x.get("doc_type") == "college_doc"),
        "total_college_forms": sum(1 for x in items if x.get("doc_type") == "college_form"),
        "total_chunks": total_chunks,
        "ai_engine": "Google Gemini Flash" if os.environ.get("GEMINI_API_KEY") else "Groq / Extractive Engine",
    }
    return JSONResponse({"stats": stats, "items": items})


async def api_ask(request):
    """Execute hybrid RAG search + synthesis and return sources with document preview metadata."""
    try:
        body = await request.json()
    except (ValueError, TypeError):
        return JSONResponse({"error": "Invalid JSON request body."}, status_code=400)

    query = str(body.get("query", "")).strip()
    if not query:
        return JSONResponse({"error": "Query cannot be empty."}, status_code=400)
    if len(query) > 1000:
        query = query[:1000]

    scope = str(body.get("scope", "All")).strip()
    if scope not in ALLOWED_SCOPES:
        scope = "All"

    filter_active = bool(body.get("filter_active", True))
    previous_query = str(body.get("previous_query", "")).strip()[:500]

    ast = await run_in_threadpool(get_assistant)
    res = await run_in_threadpool(
        ast.ask,
        query=query,
        filter_active=filter_active,
        scope=scope,
        top_k=6,
        previous_query=previous_query,
    )
    return JSONResponse(res)


async def api_doc_preview(request):
    """Return metadata and extracted text sections for a specific document ID."""
    doc_id = request.path_params.get("doc_id", "").strip()
    if not doc_id or len(doc_id) > 120:
        return JSONResponse({"error": "Invalid document ID."}, status_code=400)

    ast = await run_in_threadpool(get_assistant)
    preview = await run_in_threadpool(ast.get_document_preview, doc_id)
    if not preview:
        return JSONResponse({"error": "Document not found in registry."}, status_code=404)

    return JSONResponse(preview)


async def api_form_template(request):
    """Return interactive fillable schema and checklist for any UUM form or document."""
    doc_id = request.path_params.get("doc_id", "").strip()
    if not doc_id or len(doc_id) > 120:
        return JSONResponse({"error": "Invalid document ID."}, status_code=400)

    ast = await run_in_threadpool(get_assistant)
    preview = await run_in_threadpool(ast.get_document_preview, doc_id)
    if not preview:
        return JSONResponse({"error": "Document not found in registry."}, status_code=404)

    schema = await run_in_threadpool(
        get_form_template_schema, preview["meta"], preview.get("sections", []), ROOT_DIR
    )
    return JSONResponse(schema)


async def api_form_fill_official(request):
    """Fill mapped or dynamic fields directly into the official UUM .docx via MS Word MCP."""
    try:
        body = await request.json()
    except (ValueError, TypeError):
        return JSONResponse({"error": "Invalid JSON request body."}, status_code=400)

    doc_id = str(body.get("doc_id", "")).strip()
    if not doc_id or len(doc_id) > 120:
        return JSONResponse({"error": "Invalid document ID."}, status_code=400)

    raw_values = body.get("values")
    values = {str(k): str(v)[:4000] for k, v in raw_values.items() if v is not None} if isinstance(raw_values, dict) else {}

    ast = await run_in_threadpool(get_assistant)
    meta = ast.doc_registry.get(doc_id)
    if not meta:
        return JSONResponse({"error": "Document not found in registry."}, status_code=404)

    rel_path = str(meta.get("file_path") or "")
    if not is_official_docx_fillable(doc_id, rel_path):
        return JSONResponse(
            {"error": "This form is not a fillable Microsoft Word (.docx) template. Download the official file instead."},
            status_code=400,
        )

    resolved_path = os.path.realpath(os.path.join(ROOT_DIR, rel_path))
    if not resolved_path.startswith(ALLOWED_DOCS_DIR + os.sep):
        return JSONResponse({"error": "Access denied outside document repository."}, status_code=403)
    if not os.path.isfile(resolved_path):
        return JSONResponse({"error": "Official form file not found on disk."}, status_code=404)

    mcp_client = get_word_mcp_client()
    try:
        mcp_res = await run_in_threadpool(
            mcp_client.call_tool,
            "word_fill_uum_form",
            {
                "doc_id": doc_id,
                "values": values,
                "return_base64": True,
                "include_preview": False,
            },
        )
    except (ValueError, RuntimeError) as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)

    docx_bytes = base64.b64decode(str(mcp_res.get("docx_base64") or ""))
    report = mcp_res.get("report") or {}

    safe_fn = sanitize_docx_filename(os.path.basename(resolved_path), suffix="_filled.docx")
    encoded_fn = quote(safe_fn)
    headers = {
        "Content-Disposition": f"attachment; filename=\"{safe_fn}\"; filename*=UTF-8''{encoded_fn}",
        "X-Content-Type-Options": "nosniff",
        "X-Filled-Fields": str(len(report.get("filled", []))),
        "X-Auto-Propagated": str(len(report.get("auto_propagated", []))),
        "X-Fill-Mode": str(report.get("fill_mode", "curated_mcp")),
    }
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers=headers,
    )


async def api_form_preview_filled(request):
    """Fill an official UUM .docx in memory via MS Word MCP and return structured section previews."""
    try:
        body = await request.json()
    except (ValueError, TypeError):
        return JSONResponse({"error": "Invalid JSON request body."}, status_code=400)

    doc_id = str(body.get("doc_id", "")).strip()
    if not doc_id or len(doc_id) > 120:
        return JSONResponse({"error": "Invalid document ID."}, status_code=400)

    raw_values = body.get("values")
    values = {str(k): str(v)[:4000] for k, v in raw_values.items() if v is not None} if isinstance(raw_values, dict) else {}

    ast = await run_in_threadpool(get_assistant)
    meta = ast.doc_registry.get(doc_id)
    if not meta:
        return JSONResponse({"error": "Document not found in registry."}, status_code=404)
    if not is_official_docx_fillable(doc_id, str(meta.get("file_path") or "")):
        return JSONResponse({"error": "Preview is available for Microsoft Word (.docx) forms only."}, status_code=400)

    mcp_client = get_word_mcp_client()
    try:
        mcp_res = await run_in_threadpool(
            mcp_client.call_tool,
            "word_fill_uum_form",
            {
                "doc_id": doc_id,
                "values": values,
                "return_base64": False,
                "include_preview": True,
            },
        )
    except (ValueError, RuntimeError) as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)

    schema = await run_in_threadpool(get_form_template_schema, meta, None, ROOT_DIR)
    proposal_doc = await run_in_threadpool(build_complete_proposal_preview, doc_id, schema, values)

    return JSONResponse(
        {
            "doc_id": doc_id,
            "report": mcp_res.get("report", {}),
            "sections_preview": mcp_res.get("sections_preview", []),
            "proposal_document": proposal_doc,
        }
    )


async def api_mcp_word_info(request):
    """Return MS Word MCP server metadata and registered tools for diagnostics and UI status."""
    server = get_word_mcp_server()
    tools = server.get_tool_definitions()
    return JSONResponse(
        {
            "status": "ok",
            "transport": ["streamable-http", "stdio"],
            "allow_disk_output_http": False,
            "tools": [{"name": t["name"], "description": t["description"]} for t in tools],
        }
    )


async def api_mcp_word_rpc(request):
    """Streamable HTTP JSON-RPC 2.0 endpoint for the UUM MS Word MCP Server (strictly in-memory)."""
    try:
        payload = await request.json()
    except (ValueError, TypeError):
        return JSONResponse(
            {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error: invalid JSON."}},
            status_code=400,
        )

    if not isinstance(payload, dict):
        return JSONResponse(
            {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request: expected JSON object."}},
            status_code=400,
        )

    server = get_word_mcp_server()
    response = await run_in_threadpool(server.handle_request, payload)
    if response is None:
        return Response(status_code=202)
    return JSONResponse(response)


async def api_form_autofill(request):
    """Safely pre-populate non-sensitive form fields from user chat/CV/proposal context."""
    try:
        body = await request.json()
    except (ValueError, TypeError):
        return JSONResponse({"error": "Invalid JSON request body."}, status_code=400)

    doc_id = str(body.get("doc_id", "")).strip()
    context_text = str(body.get("context_text", "")).strip()[:6000]
    if not doc_id or len(doc_id) > 120:
        return JSONResponse({"error": "Invalid document ID."}, status_code=400)

    ast = await run_in_threadpool(get_assistant)
    preview = await run_in_threadpool(ast.get_document_preview, doc_id)
    if not preview:
        return JSONResponse({"error": "Document not found in registry."}, status_code=404)

    schema = await run_in_threadpool(
        get_form_template_schema, preview["meta"], preview.get("sections", []), ROOT_DIR
    )
    filled = await run_in_threadpool(autofill_form_fields, ast.ai, schema, context_text)
    return JSONResponse({"doc_id": doc_id, "values": filled})


async def api_form_extract_file(request):
    """Extract readable text from an uploaded CV, Resume, or Proposal (.pdf, .docx, .txt) for Quick Auto-Fill."""
    content_type = (request.headers.get("content-type") or "").lower()
    filename = ""
    raw_bytes = b""

    if "multipart/form-data" in content_type:
        try:
            form = await request.form()
        except (AssertionError, ValueError, RuntimeError):
            return JSONResponse(
                {"error": "Multipart form parsing unavailable; send raw binary with X-File-Name header or JSON base64."},
                status_code=400,
            )
        upload = form.get("file")
        if upload is None or not hasattr(upload, "read"):
            return JSONResponse({"error": "Missing 'file' field in upload."}, status_code=400)
        filename = str(getattr(upload, "filename", "") or "uploaded_file")
        raw_bytes = await upload.read()
    elif "application/json" in content_type:
        try:
            body = await request.json()
        except (ValueError, TypeError):
            return JSONResponse({"error": "Invalid JSON request body."}, status_code=400)
        filename = str(body.get("filename") or "uploaded_file")
        b64 = str(body.get("data_base64") or "").strip()
        try:
            raw_bytes = base64.b64decode(b64, validate=True)
        except ValueError:
            return JSONResponse({"error": "Invalid base64 file payload."}, status_code=400)
    else:
        # Dependency-free binary upload path (works in minimal Docker images without python-multipart)
        raw_header_name = (request.headers.get("x-file-name") or "").strip()
        filename = unquote(raw_header_name) if raw_header_name else "uploaded_file"
        raw_bytes = await request.body()

    try:
        extracted = await run_in_threadpool(extract_uploaded_document_text, filename, raw_bytes)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)

    return JSONResponse(extracted)


async def api_uum_experts_search(request):
    """Search UUM Experts directory by researcher name, @uum.edu.my email, or Staff ID (nopkj)."""
    query = (request.query_params.get("q") or "").strip()
    is_numeric_id = bool(extract_staff_id_token(query))
    if not query or len(query) > 100 or (not is_numeric_id and len(query) < 2):
        return JSONResponse(
            {"error": "Please enter a numeric Staff ID or at least 2 characters to search UUM Experts."},
            status_code=400,
        )

    try:
        results = await run_in_threadpool(search_uum_experts, query, 8)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except UUMExpertsError as exc:
        return JSONResponse({"error": str(exc)}, status_code=502)

    return JSONResponse({"query": query, "results": results})


async def api_uum_experts_profile(request):
    """Retrieve researcher details, Staff ID, and 3-year grants/publications from UUM Experts."""
    staff_id = (request.path_params.get("staff_id") or "").strip()
    raw_years = (request.query_params.get("years") or "3").strip()
    try:
        years_window = int(raw_years)
    except ValueError:
        return JSONResponse({"error": "Invalid 'years' parameter."}, status_code=400)

    try:
        profile = await run_in_threadpool(get_uum_expert_profile, staff_id, years_window)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except UUMExpertsError as exc:
        return JSONResponse({"error": str(exc)}, status_code=502)

    return JSONResponse(profile)


async def api_serve_file(request):
    """Securely serve PDF, Image, or Word/Excel form by validated doc_id."""
    doc_id = request.path_params.get("doc_id", "").strip()
    is_download_route = request.url.path.endswith("/download")
    download = is_download_route or (request.query_params.get("download", "0") == "1")

    ast = get_assistant()
    meta = ast.doc_registry.get(doc_id)
    if not meta:
        for v in ast.doc_registry.values():
            if v.get("code") == doc_id or v.get("file_path") == doc_id:
                meta = v
                break

    if not meta:
        return JSONResponse({"error": "Document ID not found."}, status_code=404)

    rel_path = meta.get("file_path", "")
    if not rel_path:
        return JSONResponse({"error": "No file path associated with document."}, status_code=404)

    resolved_path = os.path.realpath(os.path.join(ROOT_DIR, rel_path))
    if not resolved_path.startswith(ALLOWED_DOCS_DIR + os.sep):
        return JSONResponse({"error": "Access denied outside document repository."}, status_code=403)

    if not os.path.isfile(resolved_path):
        return JSONResponse({"error": "File not found on disk."}, status_code=404)

    filename = os.path.basename(resolved_path)
    ext = os.path.splitext(filename)[1].lower()
    mime_type, _ = mimetypes.guess_type(resolved_path)
    if not mime_type:
        mime_type = "application/octet-stream"

    # Office files & archives download as attachment; PDFs & images render inline unless ?download=1 or /download route
    is_inline_viewable = ext in (".pdf", ".png", ".jpg", ".jpeg") and not download
    disposition_type = "inline" if is_inline_viewable else "attachment"

    # Sanitize ASCII filename to avoid Starlette Latin-1 header encoding crash on Unicode characters (e.g. en-dash)
    ascii_fn = filename.encode("ascii", "ignore").decode("ascii").replace('"', "").strip()
    if not ascii_fn:
        ascii_fn = f"document{ext}"
    encoded_fn = quote(filename)

    headers = {
        "Content-Disposition": f"{disposition_type}; filename=\"{ascii_fn}\"; filename*=UTF-8''{encoded_fn}",
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "SAMEORIGIN",
        "Accept-Ranges": "bytes",
    }
    return FileResponse(resolved_path, media_type=mime_type, headers=headers)


async def health_check(request):
    """Lightweight healthcheck verifying SQLite connectivity and returning index counts."""
    health = get_kb_health_stats(SQLITE_DB)
    db_state = health.get("database", "error")
    if db_state == "missing":
        return JSONResponse({"status": "error", "database": "missing"}, status_code=503)
    if db_state == "empty":
        return JSONResponse(
            {
                "status": "error",
                "database": "empty",
                "detail": "document_chunks table has 0 indexed chunks",
                "documents": health.get("documents", {}),
                "chunks": 0,
            },
            status_code=503,
        )
    if not health.get("ok"):
        return JSONResponse(
            {"status": "error", "database": "error", "detail": health.get("detail", "unknown error")},
            status_code=503,
        )
    return JSONResponse({
        "status": "ok",
        "database": "ok",
        "documents": health["documents"],
        "chunks": health["chunks"],
    })


routes = [
    Route("/", endpoint=homepage, methods=["GET"]),
    Route("/health", endpoint=health_check, methods=["GET"]),
    Route("/api/catalog", endpoint=api_catalog, methods=["GET"]),
    Route("/api/ask", endpoint=api_ask, methods=["POST"]),
    Route("/api/doc/{doc_id}", endpoint=api_doc_preview, methods=["GET"]),
    Route("/api/form-template/{doc_id}", endpoint=api_form_template, methods=["GET"]),
    Route("/api/form-fill-official", endpoint=api_form_fill_official, methods=["POST"]),
    Route("/api/form-preview-filled", endpoint=api_form_preview_filled, methods=["POST"]),
    Route("/api/form-autofill", endpoint=api_form_autofill, methods=["POST"]),
    Route("/api/form-extract-file", endpoint=api_form_extract_file, methods=["POST"]),
    Route("/api/uum-experts/search", endpoint=api_uum_experts_search, methods=["GET"]),
    Route("/api/uum-experts/profile/{staff_id}", endpoint=api_uum_experts_profile, methods=["GET"]),
    Route("/api/mcp/word", endpoint=api_mcp_word_rpc, methods=["POST"]),
    Route("/api/mcp/word/info", endpoint=api_mcp_word_info, methods=["GET"]),
    Route("/api/file/{doc_id}", endpoint=api_serve_file, methods=["GET"]),
    Route("/api/document/{doc_id}/preview", endpoint=api_serve_file, methods=["GET"]),
    Route("/api/document/{doc_id}/download", endpoint=api_serve_file, methods=["GET"]),
    Mount("/static", app=StaticFiles(directory=STATIC_DIR), name="static"),
]

app = Starlette(debug=False, routes=routes)

if __name__ == "__main__":
    import uvicorn
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("web_app:app", host=host, port=port, reload=True)

