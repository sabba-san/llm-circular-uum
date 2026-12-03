"""Baseline Starlette TestClient tests for web_app.py API and file serving routes."""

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

    # 2. Non-mapped PDF form returns fillable=False and HTTP 400 on /api/form-fill-official
    pdf_tpl = client.get("/api/form-template/FORM-BEN-051")
    assert pdf_tpl.status_code == 200
    assert pdf_tpl.json()["fillable"] is False

    bad_fill = client.post(
        "/api/form-fill-official",
        json={"doc_id": "FORM-BEN-051", "values": {"applicant_name": "Test"}},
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
    """Verify homepage renders Form Workspace / Demo Questions / Saved Chats containers and /api/doc rejects malicious IDs."""
    client = TestClient(web_app.app)

    home = client.get("/")
    assert home.status_code == 200
    assert 'id="viewFormStudio"' in home.text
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



