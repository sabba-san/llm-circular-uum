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
        assert ace_coped_docs >= 17  # 19 minus two personal filled forms moved out on 2026-12-14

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
    raw = "Username: candidate@example.com\nPassword: MySecret123!\nExam Venue: SOC Lab\nPeningkatan RMO.10"
    cleaned = sanitize_ocr_text(raw)
    assert "MySecret123!" not in cleaned
    assert "Password: [REDACTED]" in cleaned
    assert "Exam Venue: SOC Lab" in cleaned
    assert "RM0.10" in cleaned


def test_pb10_2026_full_rates_and_supersession():
    """PB 10/2026 (CIRC-BEN-018) aligns WP1.4 rate tables, scopes Lampiran D vs E, and supersedes older travel circulars."""
    con = sqlite3.connect(SQLITE_DB)
    try:
        row = con.execute(
            "SELECT ref_no, title, category, effective_date, status, file_path FROM circulars WHERE id = 'CIRC-BEN-018'"
        ).fetchone()
        assert row is not None
        assert "10/2026" in row[0]
        assert "WP1.4" in row[1]
        assert row[2] == "Travel & Mileage Claims"
        assert row[3] == "17 Ogos 2026"
        assert row[4] == "Active"
        assert row[5].endswith("PB10-2026 complete set.pdf")

        # Blank fill-in grid pages (pp. 59-64, 66-73) must be excluded while Lampiran D (p.58) and E (p.65) remain
        blank_grid_cnt = con.execute(
            "SELECT count(*) FROM document_chunks WHERE circular_id = 'CIRC-BEN-018' "
            "AND ((page_number BETWEEN 59 AND 64) OR (page_number BETWEEN 66 AND 73))"
        ).fetchone()[0]
        assert blank_grid_cnt == 0

        # Domestic pages (p.13 Elaun Makan, p.16 Sewa Penginapan, p.18 Lojing) must be cleanly aligned and carry Lampiran D ONLY
        p13_rows = con.execute(
            "SELECT chunk_text, required_forms FROM document_chunks WHERE circular_id = 'CIRC-BEN-018' AND page_number = 13"
        ).fetchall()
        p13_text = "\n".join(r[0] for r in p13_rows)
        assert "Utama/Khas A dan ke atas | 115 | 165" in p13_text
        assert "9 dan 10 | 45 | 65" in p13_text
        assert "SSM 41/42 = SSPA 9" in p13_text
        assert all("Lampiran D" in r[1] and "Lampiran E" not in r[1] and "RMC 008" not in r[1] for r in p13_rows)

        p16_rows = con.execute(
            "SELECT section_heading, chunk_text, required_forms FROM document_chunks WHERE circular_id = 'CIRC-BEN-018' AND page_number = 16"
        ).fetchall()
        p16_text = "\n".join(r[1] for r in p16_rows)
        assert any("6.1.3" in r[0] for r in p16_rows)
        assert "14 dan 15 | Sebenar (Bilik Biasa)" in p16_text
        assert "9 dan 10 | 220" in p16_text
        assert "9 hingga 10 | 250" in p16_text
        assert all("Lampiran D" in r[2] and "Lampiran E" not in r[2] for r in p16_rows)

        p18_forms = [
            r[0]
            for r in con.execute(
                "SELECT required_forms FROM document_chunks WHERE circular_id = 'CIRC-BEN-018' AND page_number = 18"
            )
        ]
        assert all("RMC 008" not in rf and "Lampiran D" in rf and "Lampiran E" not in rf for rf in p18_forms)

        # Older travel / hotel / Tambang Gantian circulars must be Superseded
        for old_circ in ("CIRC-BEN-030", "CIRC-BEN-050", "CIRC-BEN-069", "CIRC-BEN-097", "CIRC-BEN-100", "CIRC-BEN-101"):
            st = con.execute("SELECT status FROM circulars WHERE id = ?", (old_circ,)).fetchone()
            assert st is not None and st[0] == "Superseded", f"{old_circ} should be Superseded by PB 10/2026"

        # PB 2/2025 (CIRC-BEN-095): cover/MOF abolition pages 1-6 Active, attached 2024 WP1.4 pages 7+ Superseded
        pb2_active_pages = [
            r[0]
            for r in con.execute(
                "SELECT DISTINCT page_number FROM document_chunks WHERE circular_id = 'CIRC-BEN-095' AND status = 'Active'"
            )
        ]
        pb2_sup_pages = [
            r[0]
            for r in con.execute(
                "SELECT DISTINCT page_number FROM document_chunks WHERE circular_id = 'CIRC-BEN-095' AND status = 'Superseded'"
            )
        ]
        assert len(pb2_active_pages) > 0 and all(p <= 6 for p in pb2_active_pages)
        assert len(pb2_sup_pages) > 0 and all(p >= 7 for p in pb2_sup_pages)

        for old_form in ("FORM-BEN-050", "FORM-BEN-051", "FORM-RMC-067"):
            sts = {
                r[0]
                for r in con.execute("SELECT DISTINCT status FROM document_chunks WHERE circular_id = ?", (old_form,))
            }
            assert sts == {"Superseded"}, f"{old_form} chunks should be Superseded, got {sts}"

        # Confirm college_documents remain untouched
        college_cnt = con.execute("SELECT count(*) FROM college_documents").fetchone()[0]
        assert college_cnt > 0
    finally:
        con.close()


def test_form_without_official_code_gets_file_code_or_blank_for_its_id():
    """Codeless forms no longer get a cut-off file name ("Borang Permohonan ") as their code."""
    from src.tracker_sorter import parse_form_metadata

    icc = parse_form_metadata("ICC004_Borang_Perakuan_PenerimaanBayaran_ICC.doc", "x", "", "icc")
    assert icc["form_code"] == "ICC004"
    plain = parse_form_metadata("Borang Permohonan Cuti Gantian.pdf", "x", "", "Form office admin")
    assert plain["form_code"] == ""  # the sorter then fills it with the form ID, e.g. FORM-ADM-091


def test_tracker_has_no_cut_off_form_codes():
    """Every PTJ form in the tracker has a real code or its form ID, never the first 18 chars of its file name."""
    from src.ingestion import read_excel_tracker

    _, forms = read_excel_tracker(os.path.join(find_root_dir(), "data", "trackers", "circular_Forms_tracker.xlsx"))
    for f in forms:
        stem = os.path.splitext(os.path.basename(f["file_path"].replace("\\", "/")))[0]
        assert f["form_code"] != stem[:18].replace("_", " ").title(), f["id"]
    codes = {f["id"]: f["form_code"] for f in forms}
    assert codes["FORM-ADM-091"] == "FORM-ADM-091"
    assert codes["FORM-FORM-001"] == "ICC004"


def test_college_tracker_reader_accepts_openpyxl_saved_workbooks(tmp_path):
    """openpyxl writes absolute sheet targets and inline strings; both are valid .xlsx and must read the same."""
    import openpyxl
    from src.college_ingestion import read_sheet

    path = tmp_path / "tracker.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "college_forms"
    ws.append(["Form_ID", "Form_Code", "Form_Title"])
    ws.append(["CFORM-UNI-006", "HEA-M05", "Borang Pertukaran Minor / Minor Change Application"])
    wb.save(path)

    assert read_sheet(str(path), "college_forms") == [
        ["Form_ID", "Form_Code", "Form_Title"],
        ["CFORM-UNI-006", "HEA-M05", "Borang Pertukaran Minor / Minor Change Application"],
    ]


def test_known_college_forms_get_their_printed_code_and_title():
    from src.college_tracker import clean_readable_title, infer_form_code

    fn = "HEA- BORANG PERTUKARAN MINOR- NEW FORM- BI_.docx"
    assert clean_readable_title(fn) == "Borang Pertukaran Minor / Minor Change Application"
    assert infer_form_code(fn, "shared", "student_forms") == "HEA-M05"
