"""Baseline tests for PDF chunking and SQLite knowledge base metadata."""

import os
import sqlite3
from src.ingestion import chunk_document, sanitize_ocr_text
from src.ai_provider import find_root_dir

ROOT_DIR = find_root_dir()
SQLITE_DB = os.path.join(ROOT_DIR, "data", "uum_knowledge.db")
SAMPLE_PDF = os.path.join(
    ROOT_DIR,
    "circular_forms",
    "College_documents",
    "cas",
    "02_academic_handbooks",
    "central_cas",
    "panduan_akademik_sesi_2015_2016_cas_extracted",
    "Panduan Akademik Sesi 2015_2016_CAS",
    "6.UUM CAS",
    "Maklumat Umum.pdf",
)


def test_chunk_document_pdf():
    """chunk_document() extracts non-empty page/heading/text chunks from a real PDF."""
    assert os.path.isfile(SAMPLE_PDF), f"Sample PDF missing: {SAMPLE_PDF}"
    chunks = chunk_document(SAMPLE_PDF)

    assert len(chunks) > 0
    for chk in chunks:
        assert isinstance(chk["page"], int) and chk["page"] >= 1
        assert isinstance(chk["heading"], str) and len(chk["heading"].strip()) > 0
        assert isinstance(chk["text"], str) and len(chk["text"].strip()) > 30


def test_sqlite_document_chunks_metadata():
    """Verify document_chunks schema and populated metadata in data/uum_knowledge.db."""
    assert os.path.isfile(SQLITE_DB), f"SQLite DB missing: {SQLITE_DB}"
    con = sqlite3.connect(SQLITE_DB)
    try:
        cols = {row[1] for row in con.execute("PRAGMA table_info(document_chunks)")}
        expected_cols = {
            "chunk_id",
            "circular_id",
            "department",
            "status",
            "section_heading",
            "page_number",
            "chunk_text",
            "doc_type",
            "academic_session",
        }
        assert expected_cols.issubset(cols)

        null_or_bad = con.execute(
            "SELECT count(*) FROM document_chunks "
            "WHERE chunk_id IS NULL OR chunk_text IS NULL OR trim(chunk_text) = '' "
            "OR page_number IS NULL OR page_number < 1"
        ).fetchone()[0]
        assert null_or_bad == 0

        statuses = {r[0] for r in con.execute("SELECT DISTINCT status FROM document_chunks")}
        assert "Active" in statuses

        college_sessions = con.execute(
            "SELECT count(*) FROM document_chunks WHERE doc_type = 'college_doc' AND academic_session IS NOT NULL AND trim(academic_session) != ''"
        ).fetchone()[0]
        assert college_sessions > 0

        juu_chunks = con.execute(
            "SELECT count(*) FROM document_chunks WHERE circular_id LIKE 'CIRC-JUU-%'"
        ).fetchone()[0]
        assert juu_chunks > 0

        admin_form_chunks = con.execute(
            "SELECT count(*) FROM document_chunks WHERE doc_type = 'admin_form'"
        ).fetchone()[0]
        assert admin_form_chunks > 0

        # Verify Global ACE Cybersecurity & CoPED scanned documents/forms are indexed
        ace_coped_docs = con.execute(
            "SELECT count(DISTINCT circular_id) FROM document_chunks "
            "WHERE circular_id LIKE 'CIRC-ACE-%' OR circular_id LIKE 'CIRC-CPD-%' "
            "OR circular_id LIKE 'FORM-ACE-%' OR circular_id LIKE 'FORM-CPD-%'"
        ).fetchone()[0]
        assert ace_coped_docs >= 19

        # Ensure previously 0-chunk scanned circulars are now indexed
        for scanned_id in ("CIRC-BEN-079", "CIRC-RMC-151", "CIRC-JUU-188"):
            cnt = con.execute(
                "SELECT count(*) FROM document_chunks WHERE circular_id = ?", (scanned_id,)
            ).fetchone()[0]
            assert cnt > 0, f"Expected scanned document {scanned_id} to have OCR chunks"

        # Ensure zero circular_id collisions (no circular_id may mix multiple circular_ref_no or department values)
        collided = con.execute(
            "SELECT count(*) FROM ("
            "  SELECT circular_id FROM document_chunks "
            "  GROUP BY circular_id "
            "  HAVING COUNT(DISTINCT circular_ref_no) > 1 OR COUNT(DISTINCT department) > 1"
            ")"
        ).fetchone()[0]
        assert collided == 0, f"Found {collided} poisoned circular_id entries with mixed document chunks"
    finally:
        con.close()


def test_sanitize_ocr_text_redacts_password_tokens():
    """Credential tokens printed after 'Password:' on scanned slips must be redacted."""
    raw = "Username: candidate@example.com\nPassword: MySecret123!\nExam Venue: SOC Lab"
    cleaned = sanitize_ocr_text(raw)
    assert "MySecret123!" not in cleaned
    assert "Password: [REDACTED]" in cleaned
    assert "Exam Venue: SOC Lab" in cleaned
