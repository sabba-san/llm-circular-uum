"""Baseline Starlette TestClient tests for web_app.py API and file serving routes."""

import re

from starlette.testclient import TestClient
import web_app


def _disable_llm_keys(monkeypatch):
    """Ensure /api/ask uses Offline Extractive Engine during tests."""
    for key in ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    ast = web_app.get_assistant()
    ast.ai.gemini_key = ""
    ast.ai.groq_key = ""
    ast.ai.openrouter_key = ""
    ast.ai.ollama_fallback = False  # .env may enable the local backup; tests expect the offline engine
    ast.ai.embedding_provider = "gemini"  # no key -> offline vectors, even if .env selects ollama


def test_health_endpoint():
    client = TestClient(web_app.app)
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["database"] == "ok"
    assert data["documents"]["total"] > 0
    assert data["chunks"] > 0


def test_health_endpoint_rejects_empty_chunks(monkeypatch, tmp_path):
    """If a mounted DB has 0 chunks (e.g. broken WSL2 mount), /health must return 503."""
    import sqlite3
    empty_db = tmp_path / "empty.db"
    con = sqlite3.connect(str(empty_db))
    con.execute("CREATE TABLE document_chunks (chunk_id TEXT);")
    con.commit()
    con.close()

    monkeypatch.setattr(web_app, "SQLITE_DB", str(empty_db))
    client = TestClient(web_app.app)
    resp = client.get("/health")
    assert resp.status_code == 503
    data = resp.json()
    assert data["status"] == "error"
    assert data["database"] == "empty"
    assert data["chunks"] == 0


def test_catalog_endpoint():
    client = TestClient(web_app.app)
    resp = client.get("/api/catalog")
    assert resp.status_code == 200
    data = resp.json()
    assert "stats" in data and "items" in data
    assert data["stats"]["total_documents"] > 0
    assert len(data["items"]) > 0


def test_ask_endpoint_offline(monkeypatch):
    _disable_llm_keys(monkeypatch)
    client = TestClient(web_app.app)
    resp = client.post("/api/ask", json={"query": "RMC 008", "scope": "All"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["provider"] == "Offline Extractive Engine"
    assert len(data["sources"]) > 0
    assert len(data["answer"]) > 0
    assert 1 <= len(data.get("follow_up_questions", [])) <= 3
    # Structured answer contract: the UI renders status/citations instead of re-parsing the text.
    assert data["status"] == "offline"
    assert data["degraded"] is True
    assert data["checked_count"] == len(data["sources"])
    assert data["cited_count"] == len(data["citations"]) == len(data["sources"])
    assert all(c["source_index"] == c["n"] - 1 for c in data["citations"])


def test_document_preview_and_file_spaces_and_unicode():
    """Verify /api/document/{id}/preview and /api/file/{id} handle spaces and Unicode filenames."""
    client = TestClient(web_app.app)

    # 1. Bahasa Melayu filename with spaces (CDOC-CAS-001 -> Maklumat Umum.pdf)
    for url in ("/api/document/CDOC-CAS-001/preview", "/api/file/CDOC-CAS-001"):
        resp = client.get(url)
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "application/pdf"
        assert "inline;" in resp.headers["content-disposition"]
        assert "Maklumat%20Umum.pdf" in resp.headers["content-disposition"]

    # 2. Any document in registry with non-ASCII Unicode characters in filename (e.g. en-dash)
    ast = web_app.get_assistant()
    unicode_doc_id = next(
        (
            doc_id
            for doc_id, meta in ast.doc_registry.items()
            if any(ord(ch) > 127 for ch in (meta.get("file_path") or ""))
        ),
        None,
    )
    if unicode_doc_id:
        resp = client.get(f"/api/document/{unicode_doc_id}/preview")
        assert resp.status_code == 200
        assert "filename*=UTF-8''" in resp.headers["content-disposition"]


def test_ask_response_language_and_clean_fallback(monkeypatch):
    """/api/ask returns explicit language ('en'|'ms') and never leaks .env / API key instructions."""
    _disable_llm_keys(monkeypatch)
    client = TestClient(web_app.app)

    en_resp = client.post("/api/ask", json={"query": "How do I apply for a research grant?", "scope": "All"})
    assert en_resp.status_code == 200
    en_data = en_resp.json()
    assert en_data["language"] == "en"
    assert "GEMINI_API_KEY" not in en_data["answer"]
    assert ".env" not in en_data["answer"]

    ms_resp = client.post("/api/ask", json={"query": "Apakah borang pelupusan aset universiti?", "scope": "All"})
    assert ms_resp.status_code == 200
    ms_data = ms_resp.json()
    assert ms_data["language"] == "ms"
    assert "GEMINI_API_KEY" not in ms_data["answer"]
    assert ".env" not in ms_data["answer"]


def test_form_checklist_and_official_docx_fill_endpoints(monkeypatch):
    """Verify /api/form-template/{id}, /api/form-fill-official, and /api/form-autofill."""
    import io
    import zipfile

    _disable_llm_keys(monkeypatch)
    client = TestClient(web_app.app)

    # 1. Fetch curated Grant Form checklist & fillable flag
    tpl_resp = client.get("/api/form-template/FORM-RMC-073")
    assert tpl_resp.status_code == 200
    tpl = tpl_resp.json()
    assert tpl["doc_id"] == "FORM-RMC-073"
    assert tpl["form_code"] == "RMC-APP-GU"
    assert tpl["fillable"] is True
    assert len(tpl["steps"]) >= 3
    assert len(tpl["checklist"]) >= 4

    # 2. A PDF form without a Word copy returns fillable=False and HTTP 400 on /api/form-fill-official
    pdf_form_id = next(
        doc_id
        for doc_id, meta in web_app.get_assistant().doc_registry.items()
        if doc_id.startswith("FORM-") and (meta.get("file_path") or "").lower().endswith(".pdf")
    )
    pdf_tpl = client.get(f"/api/form-template/{pdf_form_id}")
    assert pdf_tpl.status_code == 200
    assert pdf_tpl.json()["fillable"] is False

    bad_fill = client.post(
        "/api/form-fill-official",
        json={"doc_id": pdf_form_id, "values": {"applicant_name": "Test"}},
    )
    assert bad_fill.status_code == 400

    # 3. Fill into the official Grant .docx and verify official ZIP parts + typed values
    gen_resp = client.post(
        "/api/form-fill-official",
        json={
            "doc_id": "FORM-RMC-073",
            "values": {
                "project_title": "Smart Campus Document Automation",
                "leader_name": "Dr. Siti Aminah",
                "school": "SOC, UUM CAS",
            },
        },
    )
    assert gen_resp.status_code == 200
    assert (
        gen_resp.headers["content-type"]
        == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    disp = gen_resp.headers["content-disposition"]
    assert "attachment;" in disp
    assert "_filled.docx" in disp
    assert "/" not in disp.split("filename=")[1].split(";")[0]

    with zipfile.ZipFile(io.BytesIO(gen_resp.content), "r") as zf:
        xml_body = zf.read("word/document.xml").decode("utf-8")
        assert "Smart Campus Document Automation" in xml_body
        assert "Dr. Siti Aminah" in xml_body
        assert "TITLE OF PROPOSED RESEARCH" in xml_body

    # 4. Offline auto-fill returns HTTP 200 with empty dict cleanly
    auto_resp = client.post(
        "/api/form-autofill",
        json={"doc_id": "FORM-RMC-073", "context_text": "Applying for university grant in SOC"},
    )
    assert auto_resp.status_code == 200
    assert auto_resp.json() == {"doc_id": "FORM-RMC-073", "values": {}}


def test_word_mcp_http_endpoints_and_preview_filled(tmp_path):
    """Verify /api/mcp/word/info, /api/mcp/word JSON-RPC 2.0 (including output_path block), and /api/form-preview-filled."""
    client = TestClient(web_app.app)

    # 1. MCP info endpoint
    info = client.get("/api/mcp/word/info")
    assert info.status_code == 200
    info_data = info.json()
    assert info_data["status"] == "ok"
    assert info_data["allow_disk_output_http"] is False
    tool_names = {t["name"] for t in info_data["tools"]}
    assert {"word_list_fillable_forms", "word_inspect_docx", "word_fill_uum_form"}.issubset(tool_names)

    # 2. MCP JSON-RPC initialize & tools/list
    init_resp = client.post(
        "/api/mcp/word",
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}},
        },
    )
    assert init_resp.status_code == 200
    assert init_resp.json()["result"]["serverInfo"]["name"] == "uum-msword-mcp"

    # 3. Safeguard 1: HTTP MCP MUST reject output_path
    reject_resp = client.post(
        "/api/mcp/word",
        json={
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "word_fill_uum_form",
                "arguments": {
                    "doc_id": "FORM-RMC-060",
                    "values": {"candidate_name": "Test RA"},
                    "output_path": str(tmp_path / "should_not_exist.docx"),
                },
            },
        },
    )
    assert reject_resp.status_code == 200
    assert reject_resp.json()["error"]["code"] == -32602
    assert not (tmp_path / "should_not_exist.docx").exists()

    # 4. In-memory live preview endpoint (/api/form-preview-filled)
    prev_resp = client.post(
        "/api/form-preview-filled",
        json={
            "doc_id": "FORM-RMC-060",
            "values": {
                "candidate_name": "Abbas Abu Dzarr",
                "school": "SOC",
                "qualification": "Ijazah Sarjana Muda / Bachelor's Degree",
            },
        },
    )
    assert prev_resp.status_code == 200
    prev_data = prev_resp.json()
    assert prev_data["doc_id"] == "FORM-RMC-060"
    assert len(prev_data["report"]["filled"]) >= 3
    assert len(prev_data["report"]["auto_propagated"]) >= 1
    assert len(prev_data["sections_preview"]) >= 5
    assert prev_data["proposal_document"]["doc_id"] == "FORM-RMC-060"

    # 5. Unified complete proposal preview for FORM-RMC-073 (Sections A-G + Gantt + Budget)
    grant_prev = client.post(
        "/api/form-preview-filled",
        json={
            "doc_id": "FORM-RMC-073",
            "values": {
                "project_title": "Single Proposal Output Verification",
                "leader_name": "Dr. Syafiq",
                "staff_id": "2822",
                "gantt_milestones_rows": "Phase 1 | Report | Q1, Q2",
                "vote_11000": "1 GRA x RM 1,500 x 10 months = RM 15,000.00",
            },
        },
    )
    assert grant_prev.status_code == 200
    g_data = grant_prev.json()
    assert g_data["report"]["appendix_appended"] is True
    pdoc = g_data["proposal_document"]
    assert pdoc["is_grant_proposal"] is True
    assert pdoc["appendix_included"] is True
    assert pdoc["requested_budget"] == "RM 15,000.00"
    assert len(pdoc["tables"]["gantt_milestones"]) == 1
    assert len(pdoc["tables"]["budget_votes"]) == 1


def test_form_extract_file_endpoint_binary_multipart_and_validation(monkeypatch):
    """Verify POST /api/form-extract-file handles binary X-File-Name uploads (Docker-safe), multipart, and missing python-multipart."""
    import starlette.requests

    client = TestClient(web_app.app)

    # 1. Dependency-free raw binary upload (exact path used by static/app.js, works without python-multipart)
    bin_resp = client.post(
        "/api/form-extract-file",
        headers={
            "Content-Type": "application/octet-stream",
            "X-File-Name": "My%20Resume%202026.txt",
        },
        content=b"Dr. Ahmad Faiz\nSchool of Computing UUM\nEmail: faiz@uum.edu.my",
    )
    assert bin_resp.status_code == 200
    bin_data = bin_resp.json()
    assert bin_data["filename"] == "My Resume 2026.txt"
    assert "Dr. Ahmad Faiz" in bin_data["text"]

    # 2. Multipart .txt upload
    ok_resp = client.post(
        "/api/form-extract-file",
        files={"file": ("candidate_cv.txt", b"Abbas Abu Dzarr\nBSc Computer Science UUM\nEmail: abbas@uum.edu.my", "text/plain")},
    )
    assert ok_resp.status_code == 200
    data = ok_resp.json()
    assert data["filename"] == "candidate_cv.txt"
    assert "Abbas Abu Dzarr" in data["text"]
    assert data["char_count"] > 10

    # 3. Regression: if python-multipart is absent (e.g. minimal Docker container), multipart returns clean JSON 400 (never 500)
    monkeypatch.setattr(starlette.requests, "parse_options_header", None)
    no_mp_resp = client.post(
        "/api/form-extract-file",
        headers={"Content-Type": "multipart/form-data; boundary=----abc"},
        content=b"------abc--\r\n",
    )
    assert no_mp_resp.status_code == 400
    assert "error" in no_mp_resp.json()

    # 4. Unsupported file type rejected with HTTP 400
    bad_resp = client.post(
        "/api/form-extract-file",
        headers={"Content-Type": "application/octet-stream", "X-File-Name": "script.sh"},
        content=b"#!/bin/sh\necho hi",
    )
    assert bad_resp.status_code == 400
    assert "Unsupported file type" in bad_resp.json()["error"]


def test_uum_experts_search_and_profile_endpoints(monkeypatch):
    """Verify GET /api/uum-experts/search and GET /api/uum-experts/profile/{staff_id} validation and error handling."""
    from src.uum_experts import UUMExpertsError

    client = TestClient(web_app.app)

    # 1. Validation errors (400)
    short_resp = client.get("/api/uum-experts/search?q=a")
    assert short_resp.status_code == 400

    bad_years = client.get("/api/uum-experts/profile/2822?years=abc")
    assert bad_years.status_code == 400

    bad_id = client.get("/api/uum-experts/profile/not-an-id")
    assert bad_id.status_code == 400

    # 2. Successful search (by name and by numeric Staff ID) & profile lookup
    monkeypatch.setattr(
        web_app,
        "search_uum_experts",
        lambda q, limit=8: [
            {
                "staff_id": "2822" if not q.isdigit() else q,
                "name": "Associate Prof. Dr. Muhamad Dzahir Bin Kasa",
                "department": "Pendidikan",
                "college": "UUM College of Arts and Sciences",
                "school": "Pendidikan, UUM College of Arts and Sciences",
                "email": "m.dzahir@uum.edu.my",
            }
        ],
    )
    s_resp = client.get("/api/uum-experts/search?q=Dzahir")
    assert s_resp.status_code == 200
    s_data = s_resp.json()
    assert s_data["query"] == "Dzahir"
    assert s_data["results"][0]["staff_id"] == "2822"

    id_resp = client.get("/api/uum-experts/search?q=7")
    assert id_resp.status_code == 200
    assert id_resp.json()["results"][0]["staff_id"] == "7"

    monkeypatch.setattr(
        web_app,
        "get_uum_expert_profile",
        lambda sid, years_window=3: {
            "staff_id": sid,
            "name": "Associate Prof. Dr. Muhamad Dzahir Bin Kasa",
            "years_window": years_window,
            "research_projects": [{"title": "AI Grant", "grant_name": "KPT", "role": "Ketua", "start_year": "2026", "end_year": "", "status": ""}],
            "publications": [{"title": "Ethics Study", "venue": "Acta Psychologica", "year": "2025", "category": "journal"}],
            "form_values": {
                "leader_name": "Associate Prof. Dr. Muhamad Dzahir Bin Kasa",
                "staff_id": sid,
                "grant_track_rows": "AI Grant | KPT | Ketua | 2026 |  | ",
                "publication_rows": "Ethics Study | Acta Psychologica | 2025",
            },
        },
    )
    p_resp = client.get("/api/uum-experts/profile/2822?years=3")
    assert p_resp.status_code == 200
    p_data = p_resp.json()
    assert p_data["staff_id"] == "2822"
    assert p_data["form_values"]["staff_id"] == "2822"

    # 3. Upstream outage maps cleanly to HTTP 502 JSON
    def raise_upstream(*args, **kwargs):
        raise UUMExpertsError("Unable to reach UUM Experts directory.")

    monkeypatch.setattr(web_app, "search_uum_experts", raise_upstream)
    err_resp = client.get("/api/uum-experts/search?q=Dzahir")
    assert err_resp.status_code == 502
    assert "Unable to reach UUM Experts" in err_resp.json()["error"]


def test_homepage_ui_shells_form_deeplink_and_doc_lookup_safety():
    """Verify homepage renders Form Workspace / Saved Chats containers and /api/doc rejects malicious IDs."""
    client = TestClient(web_app.app)

    home = client.get("/")
    assert home.status_code == 200
    assert 'id="viewFormStudio"' in home.text
    # Stitch v2 (J2.1): the rail carries a collapsible Demo Questions list built from the welcome starters.
    assert 'id="sidebarDemoSection"' in home.text
    assert 'id="sidebarDemoList"' in home.text
    assert 'id="savedChatsList"' in home.text

    deeplink = client.get("/?form=FORM-RMC-073")
    assert deeplink.status_code == 200
    assert 'id="viewFormStudio"' in deeplink.text

    valid_doc = client.get("/api/doc/FORM-RMC-073")
    assert valid_doc.status_code == 200
    assert valid_doc.json()["meta"]["doc_id"] == "FORM-RMC-073"

    malicious_doc = client.get('/api/doc/"><script>alert(1)</script>')
    assert malicious_doc.status_code in (400, 404)
    assert "<script>" not in malicious_doc.text


def test_design_tokens_fonts_accessibility_and_security_headers():
    """Verify vendored IBM Plex WOFF2 fonts, v2 tokens.css, no raw hex in styles.css, zero external CDNs, a11y landmarks, and strict CSP headers."""
    client = TestClient(web_app.app)

    home = client.get("/")
    assert home.status_code == 200
    assert 'class="skip-link"' in home.text
    assert 'id="btnCloseMobileSidebar"' in home.text
    assert 'id="btnMobileBackAnswer"' in home.text
    assert "cdn.tailwindcss.com" not in home.text
    assert "fonts.googleapis.com" not in home.text

    csp = home.headers.get("content-security-policy", "")
    assert "script-src 'self'" in csp
    assert "font-src 'self'" in csp
    assert "frame-ancestors 'self'" in csp
    assert home.headers.get("x-content-type-options") == "nosniff"
    assert home.headers.get("x-frame-options") == "SAMEORIGIN"

    assert '<link rel="stylesheet" href="/static/tokens.css" />' in home.text
    tokens = client.get("/static/tokens.css")
    assert tokens.status_code == 200
    assert "--primary: #223F99" in tokens.text
    assert '[data-theme="dark"]' in tokens.text
    assert "--evidence:" in tokens.text and "--sheet-bg:" in tokens.text
    assert "Jakarta" not in tokens.text

    # Colours live in tokens.css only; check property values so ID selectors like #d1 don't count.
    styles = client.get("/static/styles.css").text
    raw_hex = re.findall(r":[^;{}]*#[0-9A-Fa-f]{3,8}\b", styles)
    assert raw_hex == []

    for font_path in (
        "/static/fonts/IBMPlexSans-400-latin.woff2",
        "/static/fonts/IBMPlexSans-600-latin.woff2",
        "/static/fonts/IBMPlexMono-500-latin.woff2",
    ):
        f_resp = client.get(font_path)
        assert f_resp.status_code == 200
        assert f_resp.content[:4] == b"wOF2"

    pdf_resp = client.get("/api/document/CDOC-CAS-001/preview")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers.get("x-frame-options") == "SAMEORIGIN"
    assert "frame-ancestors 'self'" in pdf_resp.headers.get("content-security-policy", "")
    assert "object-src 'none'" not in pdf_resp.headers.get("content-security-policy", "")


def test_welcome_login_register_routes_and_dynamic_doc_count():
    """Verify /welcome, /login, /register, and dynamic corpus count on / with zero external CDNs or admin role."""
    client = TestClient(web_app.app)

    home = client.get("/")
    assert home.status_code == 200
    assert "{{TOTAL_DOCS}}" not in home.text
    assert 'id="heroDocCount"' in home.text
    # Brief §3.8 / C13: auth lives in the rail account block, with EN/BM and theme switches beside it.
    assert 'id="accountBlock"' in home.text
    assert 'data-lang-val="ms"' in home.text and 'data-lang-val="en"' in home.text
    assert "LLM UUM" not in home.text

    welcome = client.get("/welcome")
    assert welcome.status_code == 200
    assert "{{TOTAL_DOCS}}" not in welcome.text
    assert "142 official documents" not in welcome.text
    assert "cdn.tailwindcss.com" not in welcome.text
    assert "script-src 'self'" in welcome.headers.get("content-security-policy", "")
    # The "Sample verified citation" must point at a document that really exists.
    cite_docs = re.findall(r'href="/api/document/([^/"]+)/preview[^"]*" class="cite-pill"', welcome.text)
    assert cite_docs
    for doc_id in cite_docs:
        assert client.get(f"/api/doc/{doc_id}").status_code == 200, doc_id

    login = client.get("/login")
    assert login.status_code == 200
    assert 'method="post"' in login.text
    assert 'action="/api/auth/login"' in login.text
    assert 'src="/static/auth.js"' in login.text
    assert login.headers.get("cache-control") == "no-store"

    reg = client.get("/register")
    assert reg.status_code == 200
    assert 'method="post"' in reg.text
    assert 'action="/api/auth/register"' in reg.text
    assert 'value="admin"' not in reg.text
    assert 'value="student"' in reg.text
    assert 'value="lecturer"' in reg.text
    assert 'value="staff"' in reg.text
    assert 'value="other"' in reg.text
    assert "PDPA" in reg.text
    assert reg.headers.get("cache-control") == "no-store"


def test_frontend_citation_pill_codes_and_nested_ordered_lists():
    """Verify static/app.js renders concise PB circular codes in pills and preserves <ol> numbering across nested bullets."""
    import os
    import shutil
    import subprocess

    node = shutil.which("node") or "/home/abbas/.nvm/versions/node/v26.1.0/bin/node"
    assert os.path.isfile(node), "Node runtime required for frontend markdown/pill test"

    js_probe = r"""
const fs = require("fs");
const src = fs.readFileSync("static/app.js", "utf8");
function extractFn(name) {
  const start = src.indexOf(`function ${name}(`);
  if (start < 0) throw new Error(`Missing ${name}`);
  let depth = 0, i = start, started = false;
  while (i < src.length) {
    if (src[i] === "{") { depth++; started = true; }
    else if (src[i] === "}") { depth--; if (started && depth === 0) return src.slice(start, i + 1); }
    i++;
  }
  throw new Error(`Unclosed ${name}`);
}
const ICONS = { doc: "<svg></svg>" };
eval([
  "function escapeHtml(s){return String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/\"/g,'&quot;');}",
  "function compactList(arr, fn){const o=[];for(const x of arr){const v=fn(x);if(v)o.push(v);}return o;}",
  extractFn("formatFriendlySourceLabel"),
  extractFn("buildCitePillHtml"),
  extractFn("replaceCitationsInHtml"),
  extractFn("formatInlineMarkdown"),
  extractFn("isTableSeparatorLine"),
  extractFn("splitTableCells"),
  extractFn("renderLLMUUMMarkdown"),
].join("\n"));

const sources = [
  { doc_id: "CIRC-BEN-018", circular_ref_no: "PEKELILING BENDAHARI BIL. 10/2026", title: "WP1.4", page_number: 19 },
  { doc_id: "CIRC-BEN-095", circular_ref_no: "PEKELILING BENDAHARI BIL. 2/2025", title: "Tambang Gantian", page_number: 1 },
];
const md = [
  "1. **Elaun Perjalanan:** [Source 1, p. 19]",
  "   - 500 km pertama: RM500.00",
  "   - 420 km baki: RM378.00",
  "",
  "2. **Elaun Lojing:** [Source 2]",
  "   - 2 malam x RM100 = RM200.00",
  "3. **Jumlah:** RM1,078.00",
].join("\n");

const html = renderLLMUUMMarkdown(md, sources, "ms");
if (!html.includes("PB 10/2026 · p.19")) throw new Error("Missing PB 10/2026 pill: " + html);
if (!html.includes("PB 2/2025 · p.1")) throw new Error("Missing PB 2/2025 pill: " + html);
const olCount = (html.match(/<ol\b/g) || []).length;
if (olCount !== 1) throw new Error(`Expected 1 <ol>, got ${olCount}: ` + html);
const ulCount = (html.match(/<ul\b/g) || []).length;
if (ulCount !== 2) throw new Error(`Expected 2 nested <ul>, got ${ulCount}: ` + html);
console.log("UI_MARKDOWN_OK");
"""
    proc = subprocess.run([node, "-e", js_probe], capture_output=True, text=True, timeout=10)
    assert proc.returncode == 0, f"Node UI probe failed: {proc.stderr or proc.stdout}"
    assert "UI_MARKDOWN_OK" in proc.stdout








def test_shared_undo_toast_and_copy_with_undo_assets():
    """Brief §2.3: shared undo toast + Copy with Undo are served locally and wired into the workspace shell."""
    client = TestClient(web_app.app)

    home = client.get("/")
    assert home.status_code == 200
    html = home.text
    assert html.index('src="/static/i18n.js"') < html.index('src="/static/toast.js"') < html.index('src="/static/app.js"')
    assert 'id="toastContainer" role="status" aria-live="polite"' in html
    # C1: the header text "Copy Answer" button is replaced by the per-answer action bar copy.
    assert 'id="btnCopyThread"' not in html

    toast_js = client.get("/static/toast.js")
    assert toast_js.status_code == 200
    src = toast_js.text
    assert "navigator.clipboard.readText" in src  # previous clipboard captured before writing
    assert "DEFAULT_MS = 6000" in src and "UNDONE_MS = 2500" in src
    assert "isTextField(document.activeElement)" in src  # Ctrl/Cmd+Z ignored inside text fields

    # The turn request module is a classic same-origin script (CSP script-src 'self') loaded before app.js.
    assert html.index('src="/static/toast.js"') < html.index('src="/static/turn-request.js"') < html.index('src="/static/app.js"')
    turn_js = client.get("/static/turn-request.js")
    assert turn_js.status_code == 200
    assert "root.UUMTurnRequest = { startTurn, isCommittable" in turn_js.text
    assert "import " not in turn_js.text and "eval(" not in turn_js.text

    i18n_js = client.get("/static/i18n.js")
    assert i18n_js.status_code == 200
    assert '"copy.answer": "Answer copied with citations"' in i18n_js.text
    assert '"copy.undone": "Salinan dibatalkan · papan keratan dipulihkan"' in i18n_js.text


def test_api_ask_passes_a_sanitised_form_context(monkeypatch):
    ast = web_app.get_assistant()
    seen = {}
    monkeypatch.setattr(ast, "ask", lambda **kw: (seen.update(kw) or {"answer": "ok", "sources": []}))
    client = TestClient(web_app.app)

    client.post(
        "/api/ask",
        json={
            "query": "Is there a limit for equipment?",
            "form_context": {"doc_id": "FORM-RMC-073", "section_title": "Section F", "field_labels": ["Vote 35000", 7], "extra": "x"},
        },
    )
    assert seen["form_context"] == {
        "doc_id": "FORM-RMC-073",
        "form_code": "",
        "form_title": "",
        "section_title": "Section F",
        "field_labels": ["Vote 35000"],
    }

    client.post("/api/ask", json={"query": "Is there a limit for equipment?", "form_context": "not a dict"})
    assert seen["form_context"] is None


def test_api_form_autofill_passes_only_keys(monkeypatch):
    seen = {}
    monkeypatch.setattr(web_app, "autofill_form_fields", lambda ai, schema, ctx, only_keys=None: (seen.update(only_keys=only_keys) or {}))
    client = TestClient(web_app.app)
    client.post("/api/form-autofill", json={"doc_id": "FORM-RMC-073", "context_text": "notes", "only_keys": ["research_objectives", 5]})
    assert seen["only_keys"] == ["research_objectives"]
    client.post("/api/form-autofill", json={"doc_id": "FORM-RMC-073", "context_text": "notes"})
    assert seen["only_keys"] is None


def test_static_assets_revalidate_so_deploys_reach_browsers():
    client = TestClient(web_app.app)
    resp = client.get("/static/auth.js")
    assert resp.status_code == 200
    assert resp.headers["cache-control"] == "no-cache"


def test_form_studio_topbar_has_secondary_blank_template_and_primary_download_proposal():
    client = TestClient(web_app.app)
    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.text
    assert 'class="btn-form-studio-action" id="btnFormStudioDownload"' in html
    assert 'class="btn-form-studio-primary hidden" id="btnFormStudioDownloadFilled"' in html
    assert "Download Complete Proposal" in html


def test_download_serves_official_file_for_form_with_word_copy(monkeypatch):
    """Forms filled from a converted Word copy still download/preview as the official original."""
    ast = web_app.get_assistant()
    pdf_meta = next(m for m in ast.doc_registry.values() if (m.get("file_path") or "").lower().endswith(".pdf"))
    monkeypatch.setitem(
        ast.doc_registry,
        "FORM-TEST-CONVERTED",
        {**pdf_meta, "source_file_path": pdf_meta["file_path"], "file_path": "circular_forms/.word_converted/missing.pdf.docx"},
    )
    resp = TestClient(web_app.app).get("/api/document/FORM-TEST-CONVERTED/download")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"


def test_overlay_form_fills_original_layout_with_uploaded_signature(monkeypatch, tmp_path):
    """Picture-only forms download as the original page with typed answers; signatures are validated."""
    import base64
    import io
    import json
    import zipfile

    from PIL import Image

    page = tmp_path / "circular_forms" / "x.png"
    page.parent.mkdir(parents=True)
    Image.new("RGB", (300, 424), "white").save(page)
    rel = "circular_forms/.word_converted/x.png.overlay.json"
    (tmp_path / rel).parent.mkdir(parents=True)
    fields = [
        {"key": "f01_nama", "label": "Nama", "type": "text", "section": "", "page": 1, "box": [0.3, 0.2, 0.9, 0.24]},
        {"key": "f02_tt", "label": "Tandatangan", "type": "signature", "section": "", "page": 1, "box": [0.5, 0.7, 0.9, 0.78]},
    ]
    (tmp_path / rel).write_text(json.dumps({"title": "X", "pages_from": "circular_forms/x.png", "fields": fields}))
    monkeypatch.setattr(web_app, "ROOT_DIR", str(tmp_path))
    monkeypatch.setattr(web_app, "ALLOWED_DOCS_DIR", str(tmp_path / "circular_forms"))
    ast = web_app.get_assistant()
    monkeypatch.setitem(
        ast.doc_registry,
        "FORM-TEST-OVERLAY",
        {"doc_id": "FORM-TEST-OVERLAY", "title": "X", "file_path": rel, "source_file_path": "circular_forms/x.png", "converted_kind": "overlay"},
    )
    sig = Image.new("RGB", (120, 40), "white")
    sig.putpixel((10, 20), (0, 0, 0))
    buf = io.BytesIO()
    sig.save(buf, "PNG")
    sig_url = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    client = TestClient(web_app.app)

    resp = client.post("/api/form-fill-official", json={"doc_id": "FORM-TEST-OVERLAY", "values": {"f01_nama": "Siti"}, "signatures": {"f02_tt": sig_url}})
    assert resp.status_code == 200
    assert 'filename="x_filled.docx"' in resp.headers["content-disposition"]
    z = zipfile.ZipFile(io.BytesIO(resp.content))
    assert "Siti" in z.read("word/document.xml").decode()
    assert sum(n.startswith("word/media/") for n in z.namelist()) == 2

    resp = client.post("/api/form-preview-filled", json={"doc_id": "FORM-TEST-OVERLAY", "values": {"f01_nama": "Siti"}, "signatures": {"f02_tt": sig_url}})
    assert resp.status_code == 200
    assert resp.json()["sections_preview"][0]["lines"] == ["Nama | Siti", "Tandatangan | e-signature attached"]

    resp = client.post("/api/form-fill-official", json={"doc_id": "FORM-TEST-OVERLAY", "values": {}, "signatures": {"f02_tt": "data:image/png;base64,AAAA"}})
    assert resp.status_code == 400 and "Signature" in resp.json()["error"]


def test_office_admin_variations_autofill_and_fill_docx():
    """Every office admin 3-variation test pack file auto-fills cleanly and produces a filled .docx."""
    import base64
    import io
    import json
    import pathlib
    import re
    import zipfile
    from xml.sax.saxutils import escape

    from src.form_generator import _extract_structured_autofill_json

    pack_root = pathlib.Path("test/office_admin")
    sig_bytes = (pack_root / "sample_signature.png").read_bytes()
    sig_url = "data:image/png;base64," + base64.b64encode(sig_bytes).decode()
    variations = sorted(pack_root.glob("variation_*"))
    assert len(variations) == 3

    applicant_sig_key = {
        "FORM-ADM-083": "f07_tandatangan_dan_cop",
        "FORM-ADM-084": "f08_tandatangan_pemohon",
        "FORM-ADM-091": "f06_tandatangan_pemohon",
        "FORM-ADM-095": "f10_tandatangan_pemohon",
    }
    client = TestClient(web_app.app)
    checked = 0
    for var_dir in variations:
        for md_path in sorted(var_dir.glob("*.md")):
            m_id = re.search(r"(FORM-ADM-\d+)", md_path.name)
            assert m_id, f"Missing FORM-ADM ID in {md_path}"
            doc_id = m_id.group(1)
            text = md_path.read_text(encoding="utf-8")
            m_json = re.search(r"## Auto-Fill Form.*?```json\s*(\{.*?\})\s*```", text, re.S)
            assert m_json, f"Missing Auto-Fill JSON block in {md_path}"
            expected = json.loads(m_json.group(1))

            tmpl_resp = client.get(f"/api/form-template/{doc_id}")
            assert tmpl_resp.status_code == 200
            schema = tmpl_resp.json()
            assert schema["fillable"] is True

            field_by_key = {f["key"]: f for sec in schema["sections"] for f in sec["fields"]}
            extracted = _extract_structured_autofill_json(field_by_key, text)
            assert extracted == expected, f"Mismatch for {md_path}"

            sigs = {applicant_sig_key[doc_id]: sig_url} if doc_id in applicant_sig_key else {}
            payload_vals = {**extracted, "f07_jumlah_hari_diluluskan": "99"} if doc_id == "FORM-ADM-091" else extracted
            fill_resp = client.post("/api/form-fill-official", json={"doc_id": doc_id, "values": payload_vals, "signatures": sigs})
            assert fill_resp.status_code == 200, f"Fill failed for {md_path}: {fill_resp.text}"
            z = zipfile.ZipFile(io.BytesIO(fill_resp.content))
            doc_xml = z.read("word/document.xml").decode("utf-8")
            for val in expected.values():
                assert escape(val) in doc_xml, f"Missing filled value {val!r} in {md_path}"
            if doc_id == "FORM-ADM-091":
                assert schema["fill_mode"] == "overlay" and schema["converted_kind"] == "overlay"
                assert doc_xml.count('behindDoc="1"') == 2
                assert doc_xml.count("<w:framePr") == len(expected)
                assert "99" not in doc_xml
            if sigs:
                assert any(n.startswith("word/media/") and n.endswith(".png") for n in z.namelist())
            checked += 1
    assert checked == 12


def test_overlay_falls_back_to_fillsheet_when_map_missing(monkeypatch):
    """Hiding an overlay map causes the registry to fall back cleanly to the kept .fillsheet.docx."""
    import os

    from src.search import UUMAssistant

    real_isfile = os.path.isfile
    monkeypatch.setattr(
        os.path,
        "isfile",
        lambda p: False if str(p).endswith("Borang Permohonan Cuti Gantian.pdf.overlay.json") else real_isfile(p),
    )
    reg, _forms = UUMAssistant()._load_doc_registry()
    assert reg["FORM-ADM-091"]["converted_kind"] == "fillsheet"
    assert reg["FORM-ADM-091"]["file_path"].endswith(".fillsheet.docx")


def test_png_and_excel_pilots_and_fallback_resolution(monkeypatch):
    """PNG pilot returns original-layout .docx; Excel pilot returns original-layout .xlsx and falls back to fillsheet."""
    import io
    import os
    import zipfile

    import openpyxl

    from src.search import UUMAssistant

    client = TestClient(web_app.app)

    # 1. PNG pilot (CFORM-UNI-005) + duplicate Cuti Gantian PDF (CFORM-CAS-071)
    for did, sample_vals in (
        ("CFORM-UNI-005", {"f01_name": "Siti Aminah", "f03_matric_no": "289001", "f09_minor": "Entrepreneurship", "f11_dean_reviews": "SKIP_ME"}),
        ("CFORM-CAS-071", {"f01_nama_pemohon": "Abbas Abu Dzarr", "f02_no_kakitangan": "5659", "f07_jumlah_hari_diluluskan": "99"}),
    ):
        t_resp = client.get(f"/api/form-template/{did}")
        assert t_resp.status_code == 200 and t_resp.json()["converted_kind"] == "overlay"
        f_resp = client.post("/api/form-fill-official", json={"doc_id": did, "values": sample_vals})
        assert f_resp.status_code == 200
        doc_xml = zipfile.ZipFile(io.BytesIO(f_resp.content)).read("word/document.xml").decode("utf-8")
        assert 'behindDoc="1"' in doc_xml
        assert "SKIP_ME" not in doc_xml and "99" not in doc_xml
        assert doc_xml.count("<w:framePr") == len(sample_vals) - 1

    # 2. Excel pilot (FORM-BEN-032)
    ex_tmpl = client.get("/api/form-template/FORM-BEN-032")
    assert ex_tmpl.status_code == 200
    assert ex_tmpl.json()["converted_kind"] == "excel_cellmap"
    assert ex_tmpl.json()["fill_mode"] == "excel_cellmap"

    ex_fill = client.post(
        "/api/form-fill-official",
        json={
            "doc_id": "FORM-BEN-032",
            "values": {"f01_nama_pegawai": "Abbas Abu Dzarr", "f04_permohonan_baru": "✓", "f23_bendahari_peranan_fims": "NO"},
        },
    )
    assert ex_fill.status_code == 200
    assert ex_fill.headers["content-type"].startswith("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    assert "_filled.xlsx" in ex_fill.headers["content-disposition"]
    wb = openpyxl.load_workbook(io.BytesIO(ex_fill.content))
    assert wb["BORANG AKSES"]["D4"].value == "Abbas Abu Dzarr"
    assert wb["BORANG AKSES"]["E6"].value == "✓"
    assert wb["BORANG AKSES"]["L14"].value is None

    # 3. Type-aware fallback: hiding .cellmap.json falls back to fillsheet for FORM-BEN-032
    real_isfile = os.path.isfile
    monkeypatch.setattr(
        os.path,
        "isfile",
        lambda p: False if str(p).endswith("borang-permohonan-capaian-sistem-kewangan-8-5-2025-7.xlsx.cellmap.json") else real_isfile(p),
    )
    reg, _forms = UUMAssistant()._load_doc_registry()
    assert reg["FORM-BEN-032"]["converted_kind"] == "fillsheet"


