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
import logging
import os
import mimetypes
import threading
from typing import Any
from urllib.parse import parse_qs, quote, unquote
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.middleware import Middleware
from starlette.responses import JSONResponse, FileResponse, HTMLResponse, RedirectResponse, Response
from starlette.routing import Route, Mount
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from src.ai_provider import load_env, find_root_dir
from src.auth import (
    AuthError,
    AuthRateLimiter,
    authenticate_user,
    create_session,
    generate_csrf_token,
    get_user_workspace_state,
    register_user,
    resolve_session,
    revoke_all_user_sessions,
    sync_user_workspace_state,
    verify_csrf_tokens,
)
from src.db import get_sqlite_path, get_kb_health_stats
from src.form_generator import (
    add_word_signatures,
    autofill_form_fields,
    build_complete_proposal_preview,
    create_word_mcp_client,
    create_word_mcp_server,
    extract_uploaded_document_text,
    form_signature_keys,
    get_form_template_schema,
    is_official_docx_fillable,
    sanitize_docx_filename,
)
from src.form_excel import (
    EXCEL_CELLMAP_SUFFIX,
    EXCEL_MIME_TYPE,
    excel_sections_preview,
    fill_excel_form,
    load_cellmap_spec,
)
from src.form_overlay import OVERLAY_SUFFIX, fill_overlay_form, load_overlay_spec, overlay_sections_preview, parse_signatures
from src.search import UUMAssistant
from src.uum_experts import UUMExpertsError, extract_staff_id_token, get_uum_expert_profile, search_uum_experts

load_env()

ROOT_DIR = os.path.realpath(find_root_dir())
ALLOWED_DOCS_DIR = os.path.realpath(os.path.join(ROOT_DIR, "circular_forms"))
SQLITE_DB = get_sqlite_path()
TEMPLATE_PATH = os.path.join(ROOT_DIR, "templates", "index.html")
WELCOME_TEMPLATE_PATH = os.path.join(ROOT_DIR, "templates", "welcome.html")
LOGIN_TEMPLATE_PATH = os.path.join(ROOT_DIR, "templates", "login.html")
REGISTER_TEMPLATE_PATH = os.path.join(ROOT_DIR, "templates", "register.html")
STATIC_DIR = os.path.join(ROOT_DIR, "static")

_auth_rate_limiter = AuthRateLimiter()
logger = logging.getLogger(__name__)
_CSRF_COOKIE_NAME = "uum_csrf"
_SESSION_COOKIE_HTTP = "uum_session"
_SESSION_COOKIE_HTTPS = "__Host-uum_session"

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


def _is_https_request(request) -> bool:
    if os.environ.get("UUM_COOKIE_SECURE", "").strip() == "1":
        return True
    proto = (request.headers.get("x-forwarded-proto") or "").split(",")[0].strip().lower()
    if proto == "https":
        return True
    return str(request.url.scheme).lower() == "https"


def _session_cookie_name(is_https: bool) -> str:
    return _SESSION_COOKIE_HTTPS if is_https else _SESSION_COOKIE_HTTP


def _get_session_token_from_request(request) -> str:
    return (
        request.cookies.get(_SESSION_COOKIE_HTTPS)
        or request.cookies.get(_SESSION_COOKIE_HTTP)
        or ""
    )


def _client_ip(request) -> str:
    forwarded = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    if forwarded:
        return forwarded
    if request.client and request.client.host:
        return str(request.client.host)
    return "127.0.0.1"


def _ensure_csrf_token(request) -> tuple[str, bool]:
    existing = (request.cookies.get(_CSRF_COOKIE_NAME) or "").strip()
    if existing and len(existing) >= 16:
        return existing, False
    return generate_csrf_token(), True


def _set_csrf_cookie(response: Response, csrf_token: str, is_https: bool) -> None:
    response.set_cookie(
        key=_CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        secure=is_https,
        samesite="lax",
        path="/",
        max_age=7 * 24 * 60 * 60,
    )


def _set_session_cookie(response: Response, raw_token: str, max_age: int, is_https: bool) -> None:
    response.set_cookie(
        key=_session_cookie_name(is_https),
        value=raw_token,
        httponly=True,
        secure=is_https,
        samesite="lax",
        path="/",
        max_age=max_age,
    )


def _clear_session_cookies(response: Response, is_https: bool) -> None:
    for cname in (_SESSION_COOKIE_HTTP, _SESSION_COOKIE_HTTPS):
        response.delete_cookie(key=cname, path="/")
    if is_https:
        response.set_cookie(
            key=_SESSION_COOKIE_HTTPS,
            value="",
            httponly=True,
            secure=True,
            samesite="lax",
            path="/",
            max_age=0,
        )


async def _parse_auth_payload(request) -> tuple[dict[str, Any], bool]:
    """Parse JSON or application/x-www-form-urlencoded auth body cleanly without python-multipart."""
    content_type = (request.headers.get("content-type") or "").lower()
    raw_body = await request.body()
    if "application/json" in content_type:
        try:
            parsed = await request.json()
            return (parsed if isinstance(parsed, dict) else {}), True
        except (ValueError, TypeError):
            return {}, True
    form_text = raw_body.decode("utf-8", errors="replace")
    qs = parse_qs(form_text, keep_blank_values=True)
    flat: dict[str, Any] = {k: (v[0] if v else "") for k, v in qs.items()}
    return flat, False


def _live_doc_count_str() -> str:
    health = get_kb_health_stats(SQLITE_DB)
    total = int(health.get("documents", {}).get("total", 0) or 0)
    return str(total) if total > 0 else "official"


async def homepage(request):
    """Serve the 3-pane LLM UUM SPA shell with live indexed document count."""
    if not os.path.exists(TEMPLATE_PATH):
        return HTMLResponse("<h1>Template not found</h1>", status_code=500)
    with open(TEMPLATE_PATH, "r", encoding="utf-8") as f:
        html_content = f.read()
    total_docs_str = await run_in_threadpool(_live_doc_count_str)
    html_content = html_content.replace("{{TOTAL_DOCS}}", total_docs_str)
    headers = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "SAMEORIGIN",
        "Referrer-Policy": "strict-origin-when-cross-origin",
    }
    return HTMLResponse(html_content, headers=headers)


async def welcome_page(request):
    """Serve the responsive workspace overview page with live indexed document counts."""
    if not os.path.exists(WELCOME_TEMPLATE_PATH):
        return HTMLResponse("<h1>Welcome template not found</h1>", status_code=500)
    with open(WELCOME_TEMPLATE_PATH, "r", encoding="utf-8") as f:
        html_content = f.read()
    total_docs_str = await run_in_threadpool(_live_doc_count_str)
    html_content = html_content.replace("{{TOTAL_DOCS}}", total_docs_str)
    csrf_token, needs_cookie = _ensure_csrf_token(request)
    resp = HTMLResponse(html_content)
    if needs_cookie:
        _set_csrf_cookie(resp, csrf_token, _is_https_request(request))
    return resp


async def _serve_auth_template(request, template_path: str):
    if not os.path.exists(template_path):
        return HTMLResponse("<h1>Auth template not found</h1>", status_code=500)
    with open(template_path, "r", encoding="utf-8") as f:
        html_content = f.read()
    csrf_token, _ = _ensure_csrf_token(request)
    total_docs_str = await run_in_threadpool(_live_doc_count_str)
    html_content = html_content.replace("{{CSRF_TOKEN}}", csrf_token).replace("{{TOTAL_DOCS}}", total_docs_str)
    resp = HTMLResponse(html_content, headers={"Cache-Control": "no-store"})
    _set_csrf_cookie(resp, csrf_token, _is_https_request(request))
    return resp


async def login_page(request):
    """Serve the responsive Sign In page."""
    return await _serve_auth_template(request, LOGIN_TEMPLATE_PATH)


async def register_page(request):
    """Serve the responsive Create Account page."""
    return await _serve_auth_template(request, REGISTER_TEMPLATE_PATH)


async def api_auth_me(request):
    """Return current session status. Always returns HTTP 200 (never 401) for clean guest browsing."""
    raw_token = _get_session_token_from_request(request)
    user = await run_in_threadpool(resolve_session, raw_token) if raw_token else None
    csrf_token, needs_cookie = _ensure_csrf_token(request)
    resp = JSONResponse(
        {
            "authenticated": user is not None,
            "user": user,
            "csrf_token": csrf_token,
        },
        headers={"Cache-Control": "no-store"},
    )
    if needs_cookie:
        _set_csrf_cookie(resp, csrf_token, _is_https_request(request))
    return resp


async def api_auth_register(request):
    """Register a public student/lecturer/staff/other account and start an HttpOnly session."""
    body, is_json = await _parse_auth_payload(request)
    cookie_csrf = request.cookies.get(_CSRF_COOKIE_NAME) or ""
    submitted_csrf = request.headers.get("x-csrf-token") or str(body.get("csrf_token") or "")
    if not verify_csrf_tokens(cookie_csrf, submitted_csrf):
        return JSONResponse(
            {"error": "Invalid or missing CSRF token. Refresh the page and try again.", "code": "csrf"},
            status_code=403,
            headers={"Cache-Control": "no-store"},
        )

    client_ip = _client_ip(request)
    allowed, retry_after = _auth_rate_limiter.check_and_record("register", client_ip, max_attempts=5, window_seconds=900)
    if not allowed:
        return JSONResponse(
            {"error": "Too many registration attempts. Please try again later.", "code": "rate_register"},
            status_code=429,
            headers={"Retry-After": str(retry_after), "Cache-Control": "no-store"},
        )

    try:
        user = await run_in_threadpool(
            register_user,
            str(body.get("email") or ""),
            str(body.get("password") or ""),
            str(body.get("full_name") or ""),
            str(body.get("role") or "student"),
            str(body.get("staff_matric_no") or ""),
            str(body.get("ptj_code") or "All"),
        )
        raw_token, ttl = await run_in_threadpool(create_session, user["id"], False)
    except AuthError as exc:
        return JSONResponse(
            {"error": exc.message, "field": exc.field, "code": exc.code},
            status_code=exc.status_code,
            headers={"Cache-Control": "no-store"},
        )

    is_https = _is_https_request(request)
    new_csrf = generate_csrf_token()
    resp: Response
    if is_json:
        resp = JSONResponse(
            {"authenticated": True, "user": user, "csrf_token": new_csrf},
            status_code=201,
            headers={"Cache-Control": "no-store"},
        )
    else:
        resp = RedirectResponse(url="/", status_code=303, headers={"Cache-Control": "no-store"})
    _set_session_cookie(resp, raw_token, ttl, is_https)
    _set_csrf_cookie(resp, new_csrf, is_https)
    return resp


async def api_auth_login(request):
    """Authenticate an existing account via scrypt and issue a hardened HttpOnly session cookie."""
    body, is_json = await _parse_auth_payload(request)
    cookie_csrf = request.cookies.get(_CSRF_COOKIE_NAME) or ""
    submitted_csrf = request.headers.get("x-csrf-token") or str(body.get("csrf_token") or "")
    if not verify_csrf_tokens(cookie_csrf, submitted_csrf):
        return JSONResponse(
            {"error": "Invalid or missing CSRF token. Refresh the page and try again.", "code": "csrf"},
            status_code=403,
            headers={"Cache-Control": "no-store"},
        )

    email = str(body.get("email") or "").strip().lower()
    rate_key = f"{_client_ip(request)}:{email[:64]}"
    allowed, retry_after = _auth_rate_limiter.check_and_record("login", rate_key, max_attempts=10, window_seconds=900)
    if not allowed:
        return JSONResponse(
            {"error": "Too many sign-in attempts. Please wait and try again.", "code": "rate_login"},
            status_code=429,
            headers={"Retry-After": str(retry_after), "Cache-Control": "no-store"},
        )

    remember_raw = body.get("remember_me")
    remember_me = remember_raw is True or str(remember_raw or "").strip().lower() in ("1", "true", "on", "yes")

    try:
        user = await run_in_threadpool(authenticate_user, email, str(body.get("password") or ""))
        raw_token, ttl = await run_in_threadpool(create_session, user["id"], remember_me)
    except AuthError as exc:
        return JSONResponse(
            {"error": exc.message, "field": exc.field, "code": exc.code},
            status_code=exc.status_code,
            headers={"Cache-Control": "no-store"},
        )

    is_https = _is_https_request(request)
    new_csrf = generate_csrf_token()
    resp: Response
    if is_json:
        resp = JSONResponse(
            {"authenticated": True, "user": user, "csrf_token": new_csrf},
            status_code=200,
            headers={"Cache-Control": "no-store"},
        )
    else:
        resp = RedirectResponse(url="/", status_code=303, headers={"Cache-Control": "no-store"})
    _set_session_cookie(resp, raw_token, ttl, is_https)
    _set_csrf_cookie(resp, new_csrf, is_https)
    return resp


async def api_auth_logout(request):
    """Revoke all active sessions for the signed-in user and clear session cookies."""
    cookie_csrf = request.cookies.get(_CSRF_COOKIE_NAME) or ""
    submitted_csrf = request.headers.get("x-csrf-token") or ""
    if not verify_csrf_tokens(cookie_csrf, submitted_csrf):
        return JSONResponse(
            {"error": "Invalid or missing CSRF token."},
            status_code=403,
            headers={"Cache-Control": "no-store"},
        )

    raw_token = _get_session_token_from_request(request)
    if raw_token:
        user = await run_in_threadpool(resolve_session, raw_token)
        if user is not None:
            await run_in_threadpool(revoke_all_user_sessions, user["id"])

    is_https = _is_https_request(request)
    resp = JSONResponse({"authenticated": False}, headers={"Cache-Control": "no-store"})
    _clear_session_cookies(resp, is_https)
    return resp


async def api_user_state(request):
    """Return owner-scoped synced threads, bookmarks, and form drafts for the active session."""
    raw_token = _get_session_token_from_request(request)
    user = await run_in_threadpool(resolve_session, raw_token) if raw_token else None
    if user is None:
        return JSONResponse(
            {"error": "Sign in required."},
            status_code=401,
            headers={"Cache-Control": "no-store"},
        )
    data = await run_in_threadpool(get_user_workspace_state, user["id"])
    return JSONResponse(data, headers={"Cache-Control": "no-store"})


async def api_user_sync(request):
    """Persist owner-scoped threads, bookmarks, and form drafts for the authenticated user."""
    cookie_csrf = request.cookies.get(_CSRF_COOKIE_NAME) or ""
    submitted_csrf = request.headers.get("x-csrf-token") or ""
    if not verify_csrf_tokens(cookie_csrf, submitted_csrf):
        return JSONResponse(
            {"error": "Invalid or missing CSRF token."},
            status_code=403,
            headers={"Cache-Control": "no-store"},
        )

    raw_token = _get_session_token_from_request(request)
    user = await run_in_threadpool(resolve_session, raw_token) if raw_token else None
    if user is None:
        return JSONResponse(
            {"error": "Sign in required."},
            status_code=401,
            headers={"Cache-Control": "no-store"},
        )

    try:
        body = await request.json()
    except (ValueError, TypeError):
        return JSONResponse(
            {"error": "Invalid JSON body."},
            status_code=400,
            headers={"Cache-Control": "no-store"},
        )
    if not isinstance(body, dict):
        return JSONResponse(
            {"error": "JSON object expected."},
            status_code=400,
            headers={"Cache-Control": "no-store"},
        )

    updated = await run_in_threadpool(
        sync_user_workspace_state,
        user["id"],
        body.get("threads"),
        body.get("saved_items"),
        body.get("form_drafts"),
    )
    return JSONResponse(updated, headers={"Cache-Control": "no-store"})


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
    previous_answer = str(body.get("previous_answer", "")).strip()[:600]
    raw_form = body.get("form_context")
    form_context: dict[str, Any] | None = None
    if isinstance(raw_form, dict):
        form_context = {
            key: str(raw_form.get(key) or "").strip()[:200] for key in ("doc_id", "form_code", "form_title", "section_title")
        }
        labels = raw_form.get("field_labels")
        form_context["field_labels"] = [s.strip()[:120] for s in labels[:20] if isinstance(s, str) and s.strip()] if isinstance(labels, list) else []

    ast = await run_in_threadpool(get_assistant)
    res = await run_in_threadpool(
        ast.ask,
        query=query,
        filter_active=filter_active,
        scope=scope,
        top_k=6,
        previous_query=previous_query,
        previous_answer=previous_answer,
        form_context=form_context,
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

    try:
        # Uploaded e-signatures are validated and kept in memory only; nothing is written to disk.
        signatures = parse_signatures(body.get("signatures"), await run_in_threadpool(form_signature_keys, doc_id, resolved_path))
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)

    media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    out_suffix = "_filled.docx"
    if rel_path.lower().endswith(OVERLAY_SUFFIX):
        out_bytes = await run_in_threadpool(fill_overlay_form, resolved_path, ROOT_DIR, values, signatures)
        report: dict[str, Any] = {"filled": [k for k, v in values.items() if v.strip()], "fill_mode": "overlay"}
        download_name = os.path.basename(str(meta.get("source_file_path") or rel_path))
    elif rel_path.lower().endswith(EXCEL_CELLMAP_SUFFIX):
        try:
            out_bytes = await run_in_threadpool(fill_excel_form, resolved_path, ROOT_DIR, values, signatures)
        except (OSError, ValueError, RuntimeError) as exc:
            # Server-side file or LibreOffice trouble: the detail (with server paths) goes to the log, not the user.
            logger.warning("Excel fill failed for %s: %s", doc_id, exc)
            return JSONResponse({"error": "This Excel form could not be filled right now. Download the official file instead."}, status_code=500)
        report = {"filled": [k for k, v in values.items() if v.strip()], "fill_mode": "excel_cellmap"}
        download_name = os.path.basename(str(meta.get("source_file_path") or rel_path))
        media_type = EXCEL_MIME_TYPE
        out_suffix = "_filled.xlsx"
    else:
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
        out_bytes = await run_in_threadpool(
            add_word_signatures, base64.b64decode(str(mcp_res.get("docx_base64") or "")), resolved_path, signatures
        )
        report = mcp_res.get("report") or {}
        download_name = os.path.basename(resolved_path)

    safe_fn = sanitize_docx_filename(download_name, suffix=out_suffix)
    encoded_fn = quote(safe_fn)
    headers = {
        "Content-Disposition": f"attachment; filename=\"{safe_fn}\"; filename*=UTF-8''{encoded_fn}",
        "X-Content-Type-Options": "nosniff",
        "X-Filled-Fields": str(len(report.get("filled", []))),
        "X-Auto-Propagated": str(len(report.get("auto_propagated", []))),
        "X-Fill-Mode": str(report.get("fill_mode", "curated_mcp")),
        # Fields shortened or set 1pt smaller to fit their box; keys only, values stay out of headers.
        "X-Fit-Notices": ",".join(str(n.get("key", "")) for n in report.get("fit_notices", [])),
    }
    return Response(
        content=out_bytes,
        media_type=media_type,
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
    rel_path = str(meta.get("file_path") or "")
    if not is_official_docx_fillable(doc_id, rel_path):
        return JSONResponse({"error": "Preview is available for Microsoft Word (.docx) forms only."}, status_code=400)

    if rel_path.lower().endswith(OVERLAY_SUFFIX):
        resolved_path = os.path.realpath(os.path.join(ROOT_DIR, rel_path))
        if not resolved_path.startswith(ALLOWED_DOCS_DIR + os.sep) or not os.path.isfile(resolved_path):
            return JSONResponse({"error": "Official form file not found on disk."}, status_code=404)
        try:
            signed = parse_signatures(body.get("signatures"), await run_in_threadpool(form_signature_keys, doc_id, resolved_path))
        except ValueError as exc:
            return JSONResponse({"error": str(exc)}, status_code=400)
        spec = await run_in_threadpool(load_overlay_spec, resolved_path)
        mcp_res = {
            "report": {"filled": [k for k, v in values.items() if v.strip()], "fill_mode": "overlay"},
            "sections_preview": overlay_sections_preview(spec, values, set(signed)),
        }
    elif rel_path.lower().endswith(EXCEL_CELLMAP_SUFFIX):
        resolved_path = os.path.realpath(os.path.join(ROOT_DIR, rel_path))
        if not resolved_path.startswith(ALLOWED_DOCS_DIR + os.sep) or not os.path.isfile(resolved_path):
            return JSONResponse({"error": "Official form file not found on disk."}, status_code=404)
        try:
            signed = parse_signatures(body.get("signatures"), await run_in_threadpool(form_signature_keys, doc_id, resolved_path))
        except ValueError as exc:
            return JSONResponse({"error": str(exc)}, status_code=400)
        spec = await run_in_threadpool(load_cellmap_spec, resolved_path)
        mcp_res = {
            "report": {"filled": [k for k, v in values.items() if v.strip()], "fill_mode": "excel_cellmap"},
            "sections_preview": excel_sections_preview(spec, values, set(signed)),
        }
    else:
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
    context_text = str(body.get("context_text", "")).strip()[:12000]
    if not doc_id or len(doc_id) > 120:
        return JSONResponse({"error": "Invalid document ID."}, status_code=400)

    ast = await run_in_threadpool(get_assistant)
    preview = await run_in_threadpool(ast.get_document_preview, doc_id)
    if not preview:
        return JSONResponse({"error": "Document not found in registry."}, status_code=404)

    schema = await run_in_threadpool(
        get_form_template_schema, preview["meta"], preview.get("sections", []), ROOT_DIR
    )
    raw_keys = body.get("only_keys")
    only_keys = [k for k in raw_keys[:10] if isinstance(k, str) and k.strip()] if isinstance(raw_keys, list) else None
    filled = await run_in_threadpool(autofill_form_fields, ast.ai, schema, context_text, only_keys=only_keys)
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
            if doc_id in (v.get("code"), v.get("file_path"), v.get("source_file_path")):
                meta = v
                break

    if not meta:
        return JSONResponse({"error": "Document ID not found."}, status_code=404)

    rel_path = meta.get("source_file_path") or meta.get("file_path", "")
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
    Route("/welcome", endpoint=welcome_page, methods=["GET"]),
    Route("/login", endpoint=login_page, methods=["GET"]),
    Route("/register", endpoint=register_page, methods=["GET"]),
    Route("/health", endpoint=health_check, methods=["GET"]),
    Route("/api/auth/me", endpoint=api_auth_me, methods=["GET"]),
    Route("/api/auth/register", endpoint=api_auth_register, methods=["POST"]),
    Route("/api/auth/login", endpoint=api_auth_login, methods=["POST"]),
    Route("/api/auth/logout", endpoint=api_auth_logout, methods=["POST"]),
    Route("/api/user/state", endpoint=api_user_state, methods=["GET"]),
    Route("/api/user/sync", endpoint=api_user_sync, methods=["PUT"]),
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

# TODO(security): Public zero-login workspace by design for this pass; add auth/CSRF/rate-limiting
# middleware when user accounts are introduced in a dedicated follow-up pass.
# style-src allows 'unsafe-inline' solely for dynamic pane-resizer inline style updates in static/app.js.
_APP_CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; "
    "font-src 'self'; "
    "frame-src 'self' blob:; "
    "frame-ancestors 'self'; "
    "object-src 'none'; "
    "base-uri 'self'"
)
_PREVIEW_CSP = "frame-ancestors 'self'"


class SecurityHeadersMiddleware:
    """Attach baseline CSP, anti-clickjacking, and MIME-sniffing protection headers."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = str(scope.get("path") or "")
        is_doc_file = path.startswith("/api/document/") or path.startswith("/api/file/")
        csp_val = _PREVIEW_CSP if is_doc_file else _APP_CSP

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                raw_headers = list(message.get("headers") or [])
                existing = {k.lower() for k, _ in raw_headers}
                defaults = [
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"SAMEORIGIN"),
                    (b"referrer-policy", b"strict-origin-when-cross-origin"),
                    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
                    (b"content-security-policy", csp_val.encode("ascii")),
                ]
                # Unversioned /static assets must revalidate, or browsers keep running old JS after a deploy.
                if path.startswith("/static/"):
                    defaults.append((b"cache-control", b"no-cache"))
                for key, val in defaults:
                    if key not in existing:
                        raw_headers.append((key, val))
                message["headers"] = raw_headers
            await send(message)

        await self.app(scope, receive, send_with_headers)


app = Starlette(
    debug=False,
    routes=routes,
    middleware=[Middleware(SecurityHeadersMiddleware)],
)

if __name__ == "__main__":
    import uvicorn
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("web_app:app", host=host, port=port, reload=True)

