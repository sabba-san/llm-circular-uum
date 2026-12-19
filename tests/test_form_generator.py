"""Unit & integration tests for src/form_generator.py and src/word_mcp.py (MS Word MCP + deep .docx filling)."""

import base64
import io
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

import pytest

from src.ai_provider import AIProvider
from src.form_generator import (
    W,
    autofill_form_fields,
    compute_budget_total,
    create_word_mcp_client,
    create_word_mcp_server,
    extract_uploaded_document_text,
    extract_vote_subtotal,
    fill_official_docx,
    get_form_template_schema,
    sanitize_docx_filename,
)
from src.word_mcp import (
    XML_SPACE_ATTR,
    _inject_dotted_template_in_root,
    _inject_inline_fill_between,
    parse_docx_xml,
    serialize_docx_xml,
)

OFFICIAL_PATHS = {
    "FORM-RMC-073": "circular_forms/RMC/01_Circulars/Borang Permohonan Geran Universiti.docx",
    "FORM-RMC-060": "circular_forms/RMC/01_Forms/RMC_008_Borang_Permohonan_RA_GRA_01122022.docx",
    "FORM-BEN-036": "circular_forms/RMC/01_Forms/brgmaklumatakaun individu.docx",
    "FORM-RMC-069": "circular_forms/RMC/01_Forms/Borang_Pendaftaran_Projek_Penyelidikan_dalam_RaIIS__2_2_2026.docx",
    "CFORM-UNI-006": "circular_forms/College_documents/00_university_shared/04_forms/student_forms/HEA- BORANG PERTUKARAN MINOR- NEW FORM- BI_.docx",
}

DYNAMIC_DOCX_SAMPLE = (
    "FORM-RMC-059",
    "circular_forms/RMC/01_Forms/Borang_RMC012-Borang_Permohonan_Pindaan_Vot_Pindaan_29.12.2021.docx",
)


def _assert_zip_parts_preserved(original_path: str, filled_bytes: bytes) -> ET.Element:
    """Assert every ZIP member except word/document.xml is byte-identical, and document.xml has zero ns0: prefixes."""
    with zipfile.ZipFile(original_path, "r") as z_orig, zipfile.ZipFile(io.BytesIO(filled_bytes), "r") as z_new:
        orig_names = z_orig.namelist()
        new_names = z_new.namelist()
        assert set(orig_names) == set(new_names)
        for name in orig_names:
            if name == "word/document.xml":
                continue
            assert z_new.read(name) == z_orig.read(name), f"Non-document ZIP part altered: {name}"

        orig_xml = z_orig.read("word/document.xml").decode("utf-8", errors="ignore")
        new_xml_bytes = z_new.read("word/document.xml")
        new_xml = new_xml_bytes.decode("utf-8")

        # Safeguard 2: zero ElementTree auto-generated ns0:/ns1: prefixes
        assert not re.search(r"\bns\d+:", new_xml), "Found auto-generated ns0:/nsN: namespace prefix in word/document.xml!"

        # Verify all original xmlns:* prefixes AND mc:Ignorable on <w:document> remain declared
        orig_open = re.search(r"<w:document\b[^>]*>", orig_xml)
        new_open = re.search(r"<w:document\b[^>]*>", new_xml)
        assert orig_open and new_open
        for pfx in re.findall(r"xmlns:([A-Za-z0-9_-]+)=", orig_open.group(0)):
            assert f"xmlns:{pfx}=" in new_open.group(0), f"Missing xmlns:{pfx} in serialized document.xml"
        orig_ign = re.search(r'mc:Ignorable="([^"]*)"', orig_open.group(0))
        if orig_ign:
            assert f'mc:Ignorable="{orig_ign.group(1)}"' in new_open.group(0)

    return ET.fromstring(new_xml_bytes)


def _all_text(root: ET.Element) -> str:
    paras = ["".join(t.text or "" for t in p.iter(f"{W}t")) for p in root.iter(f"{W}p")]
    return re.sub(r"\s+", " ", " ".join(p for p in paras if p)).strip()


def _cell_text(tc: ET.Element) -> str:
    return re.sub(r"\s+", " ", "".join(t.text or "" for t in tc.iter(f"{W}t"))).strip()


def test_checklist_schemas_and_fillable_flags():
    for doc_id, path in OFFICIAL_PATHS.items():
        schema = get_form_template_schema(
            {"doc_id": doc_id, "title": "Official Form", "file_path": path, "file_format": "DOCX"}
        )
        assert schema["fillable"] is True
        assert schema["mcp_enabled"] is True
        assert schema["fill_mode"] == "curated_mcp"
        assert len(schema["steps"]) >= 3
        assert len(schema["checklist"]) >= 3
        assert len(schema["sections"]) >= 1

    # Dynamic .docx form not in curated list becomes fillable via MS Word MCP inspection
    dyn_id, dyn_path = DYNAMIC_DOCX_SAMPLE
    if os.path.isfile(dyn_path):
        dyn_schema = get_form_template_schema(
            {"doc_id": dyn_id, "title": "RMC 012", "file_path": dyn_path, "file_format": "DOCX"}
        )
        assert dyn_schema["fillable"] is True
        assert dyn_schema["fill_mode"] == "dynamic_mcp"
        assert len(dyn_schema["sections"]) == 1
        assert len(dyn_schema["sections"][0]["fields"]) >= 1

    # Non-mapped PDF form must be checklist-only (fillable=False, sections=[])
    pdf_schema = get_form_template_schema(
        {
            "doc_id": "FORM-BEN-051",
            "title": "Panduan Tuntutan Perjalanan",
            "file_path": "circular_forms/Bedahari/02_forms/PANDUAN-TUNTUTAN-PERJALANAN_terkini.pdf",
            "file_format": "PDF",
        }
    )
    assert pdf_schema["fillable"] is False
    assert pdf_schema["sections"] == []
    assert len(pdf_schema["steps"]) >= 3
    assert len(pdf_schema["checklist"]) >= 3


def test_safe_budget_auto_sum_does_not_double_count():
    # Safeguard 4: only sum the final/subtotal RM amount per vote
    assert extract_vote_subtotal("1 GRA x RM 1,800 x 12 months = RM 21,600") == 21600.0
    assert extract_vote_subtotal("2 trips x RM 500 = RM 1,000.50") == 1000.5
    assert extract_vote_subtotal("Vote 29000: Scopus publication fee RM 2,500") == 2500.0
    assert extract_vote_subtotal("RM 500 per trip, subtotal RM 1,500") == 1500.0
    assert extract_vote_subtotal("1 GRA x RM 1,800") == 1800.0  # single RM figure
    assert extract_vote_subtotal("Please specify") is None

    total = compute_budget_total(
        {
            "vote_11000": "1 GRA x RM 1,800 x 12 months = RM 21,600",
            "vote_21000": "Fieldwork travel = RM 1,400.00",
            "vote_29000": "Scopus APC RM 2,000",
        }
    )
    assert total == "RM 25,000.00"


def test_fill_official_docx_grant_full_sections_and_votes():
    orig_path = OFFICIAL_PATHS["FORM-RMC-073"]
    assert os.path.isfile(orig_path)

    filled_bytes, report = fill_official_docx(
        orig_path,
        "FORM-RMC-073",
        {
            "project_title": "Bilingual Governance RAG\x00\x07\nLine Two Title",
            "leader_name": "Assoc. Prof. Dr. Ahmad Faiz",
            "school": "School of Computing (SOC)",
            "employment_status": "Permanent / Tetap",
            "position": "Lecturer / Pensyarah",
            "phone": "012-3456789",
            "email": "faiz@uum.edu.my",
            "research_category": "Science and Technology",
            "niche_area": "Smart Digital Opportunities",
            "for_code": "F1020104",
            "soe_code": "S2010200",
            "duration_months": "12 Months",
            "duration_from": "01/01/2027",
            "duration_to": "31/12/2027",
            "target_journal": "IEEE Access",
            "co_researchers_rows": "Dr. Ali Ahmad | 4120 | Yes\nDr. Siti Nur | 4892 | No",
            "grant_track_rows": "Smart Campus NLP | FRGS | Ketua | 2024 | 2026 | Completed",
            "publication_rows": "Bilingual RAG for Universities | IEEE Access | 2025",
            "research_background": "University circular retrieval requires accurate bilingual grounding.",
            "research_objectives": "i) To design a hybrid RAG pipeline.\nii) To evaluate precision on UUM circulars.",
            "research_methodology": "Phase 1: Corpus curation. Phase 2: Hybrid BM25 + vector evaluation.",
            "expected_results": "2 Scopus publications and 1 MSc student.",
            "vote_11000": "1 GRA x RM 1,500 x 10 months = RM 15,000.00",
            "vote_21000": "Fieldwork travel = RM 1,500.00",
            "vote_24000": "GPU cloud rental = RM 1,000.00",
            "vote_27000": "Datasets & stationery = RM 500.00",
            "vote_28000": "Workstation repair = RM 500.00",
            "vote_29000": "Scopus APC & proofreading = RM 2,000.00",
            "vote_35000": "External SSD storage = RM 1,000.00",
        },
    )
    assert report["skipped"] == []
    assert "requested_budget" in report["auto_propagated"]

    root = _assert_zip_parts_preserved(orig_path, filled_bytes)
    full_txt = _all_text(root)

    # All original labels still present
    assert "TITLE OF PROPOSED RESEARCH" in full_txt
    assert "Handphone No./Tel. Bimbit" in full_txt

    # Sections A-E values present and sample placeholders removed
    assert "Bilingual Governance RAG" in full_txt
    assert "Line Two Title" in full_txt
    assert "Dr. Ali Ahmad" in full_txt
    assert "Smart Campus NLP" in full_txt
    assert "Bilingual RAG for Universities" in full_txt
    assert "University circular retrieval requires accurate bilingual grounding." in full_txt
    assert "To design a hybrid RAG pipeline." in full_txt
    assert "To investigate ......" not in full_txt
    assert "Phase 1: Corpus curation." in full_txt
    assert "2 Scopus publications and 1 MSc student." in full_txt

    # All 7 Votes replaced "Please specify" and auto-summed TOTAL AMOUNT = RM 21,500.00
    assert "Please specify" not in full_txt
    assert "1 GRA x RM 1,500 x 10 months = RM 15,000.00" in full_txt
    assert "Scopus APC & proofreading = RM 2,000.00" in full_txt
    assert "RM 21,500.00" in full_txt

    # Verify exact cell adjacency for phone, duration, title <w:br/>, and FOR digit boxes
    found_phone = False
    found_duration = False
    found_title_br = False
    found_for_digits = False
    for tbl in root.iter(f"{W}tbl"):
        for tr in tbl.findall(f"{W}tr"):
            tcs = tr.findall(f"{W}tc")
            texts = [_cell_text(tc) for tc in tcs]
            for idx, txt in enumerate(texts):
                if "Handphone No./Tel. Bimbit" in txt and idx + 1 < len(texts):
                    assert texts[idx + 1] == "012-3456789"
                    assert tcs[idx + 1].find(f".//{W}rPr") is not None
                    found_phone = True
                if txt == "Duration/Tempoh" and idx + 2 < len(texts):
                    assert texts[idx + 1] == ":"
                    assert texts[idx + 2] == "12 Months"
                    found_duration = True
                if "Bilingual Governance RAG" in txt and "Line Two Title" in txt:
                    assert tcs[idx].find(f".//{W}br") is not None
                    found_title_br = True
                if txt == "FOR" and len(texts) >= 10 and texts[2] == "F":
                    assert "".join(texts[3:10]) == "1020104"
                    found_for_digits = True

    assert found_phone and found_duration and found_title_br and found_for_digits


def test_fill_official_docx_rmc008_full_package_fixes_collisions_and_fills_subforms():
    orig_path = OFFICIAL_PATHS["FORM-RMC-060"]
    rmc008_bytes, rmc008_rep = fill_official_docx(
        orig_path,
        "FORM-RMC-060",
        {
            "appointment_category": "GRA - Lantikan Baru / New Appointment",
            "checklist_ticks": "1,2,3,4,5",
            "pi_name": "Dr. Arman Battuta",
            "staff_id": "1234556",
            "pi_email": "arman@uum.my",
            "project_title": "AI Agent Drive for University Governance",
            "so_code": "S/O 21999",
            "grant_type": "Geran Universiti",
            "candidate_name": "Abbas Abu Dzarr",
            "phone": "0123456789",
            "email": "abbas@soc.uum.my",
            "school": "SOC",
            "ic_no": "900101-02-5678",
            "bank_account": "1234567890 (Bank Islam)",
            "qualification": "Ijazah Sarjana Muda / Bachelor's Degree",
            "appointment_from": "01/01/2027",
            "appointment_to": "01/01/2028",
            "allowance_rate": "RM 1,800.00 sebulan",
            # Bahagian B CV extras
            "cv_dob": "01/01/2000",
            "cv_age": "26",
            "cv_gender": "Lelaki / Male",
            "cv_ethnicity": "Melayu",
            "cv_marital_status": "Bujang / Single",
            "cv_place_of_birth": "Alor Setar, Kedah",
            "cv_nationality": "Malaysia",
            "cv_address": "Inasis TM, 06010 UUM Sintok, Kedah",
            "cv_education_rows": "Universiti Utara Malaysia | 2021 | 2025 | B.Sc. Computer Science | 3.85",
            "cv_skills": "Python, SQL, NLP, Microsoft Word OpenXML",
            "cv_referee_1": "Dr. Ahmad Fauzi | SOC, UUM | Senior Lecturer, H/P: 012-1112222",
            # Konflik Kepentingan + Maklumat Akaun extras
            "declaration_date": "24/11/2026",
            "bank_address": "Cawangan UUM Sintok, 06010 Kedah",
        },
    )
    assert rmc008_rep["skipped"] == []
    # Shared fields must auto-propagate to CV, Konflik Kepentingan, and Bank Account
    assert "cv_name" in rmc008_rep["auto_propagated"]
    assert "coi_name" in rmc008_rep["auto_propagated"]
    assert "bank_holder_name" in rmc008_rep["auto_propagated"]
    assert "bank_account_no" in rmc008_rep["auto_propagated"]
    assert "bank_name_branch" in rmc008_rep["auto_propagated"]

    root = _assert_zip_parts_preserved(orig_path, rmc008_bytes)
    tbls = list(root.iter(f"{W}tbl"))

    # 1. REGRESSION CHECK: Page 1 Checklist (TBL #2) MUST NOT contain "SOC" or "Ijazah Sarjana Muda" in PEMOHON column!
    tbl2_rows = tbls[2].findall(f"{W}tr")
    assert _cell_text(tbl2_rows[2].findall(f"{W}tc")[2]) == "✔"
    assert _cell_text(tbl2_rows[3].findall(f"{W}tc")[2]) == "✔"
    assert "SOC" not in _cell_text(tbl2_rows[3].findall(f"{W}tc")[2])
    assert "Ijazah" not in _cell_text(tbl2_rows[2].findall(f"{W}tc")[2])

    # 2. BAHAGIAN A (TBL #8): School in r6 c1, Qualification in r7 c1, clean inline Dari-hingga & RM
    tbl8_rows = tbls[8].findall(f"{W}tr")
    assert _cell_text(tbl8_rows[6].findall(f"{W}tc")[1]) == "SOC"
    assert _cell_text(tbl8_rows[7].findall(f"{W}tc")[1]) == "Ijazah Sarjana Muda / Bachelor's Degree"
    r8_text = _cell_text(tbl8_rows[8].findall(f"{W}tc")[1])
    assert "Dari 01/01/2027 hingga 01/01/2028" in r8_text
    r9_text = _cell_text(tbl8_rows[9].findall(f"{W}tc")[1])
    assert "RM 1,800.00 sebulan" in r9_text

    # 3. BAHAGIAN B CV (TBL #10, #11, #13, #14)
    tbl10_txt = _cell_text(tbls[10])
    assert "ABBAS ABU DZARR" in tbl10_txt
    assert "900101-02-5678" in tbl10_txt
    assert "01/01/2000" in tbl10_txt
    assert "Telefon Bimbit/Handphone : 0123456789 Emel : abbas@soc.uum.my" in tbl10_txt
    assert "Inasis TM, 06010 UUM Sintok, Kedah" in tbl10_txt
    assert "Universiti Utara Malaysia" in _cell_text(tbls[11])
    assert "Python, SQL, NLP, Microsoft Word OpenXML" in _cell_text(tbls[13])
    assert "Dr. Ahmad Fauzi" in _cell_text(tbls[14])

    # 4. BORANG PENGISYTIHARAN KONFLIK KEPENTINGAN RA/GRA
    full_txt = _all_text(root)
    assert "Saya, Abbas Abu Dzarr No. Kad Pengenalan 900101-02-5678 dari (Pusat Pengajian/Pusat Tanggungjawab) SOC" in full_txt
    assert "bertajuk AI Agent Drive for University Governance" in full_txt
    assert "Nama GRA/RA: Abbas Abu Dzarr" in full_txt
    assert "Kod SO: S/O 21999" in full_txt
    assert "Tarikh: 24/11/2026" in full_txt

    # 5. BORANG MAKLUMAT AKAUN (INDIVIDU) (TBL #18) — preserves "(Untuk Tujuan Pembayaran)"
    tbl18_txt = _cell_text(tbls[18])
    assert "Abbas Abu Dzarr" in tbl18_txt
    assert "1234567890" in tbl18_txt
    assert "Bank Islam" in tbl18_txt
    assert "Cawangan UUM Sintok, 06010 Kedah" in tbl18_txt
    assert "(Untuk Tujuan Pembayaran)" in tbl18_txt


def test_fill_standalone_bank_account_individu_and_other_curated_forms():
    # 1. Standalone FORM-BEN-036 (brgmaklumatakaun individu.docx)
    bank_bytes, bank_rep = fill_official_docx(
        OFFICIAL_PATHS["FORM-BEN-036"],
        "FORM-BEN-036",
        {
            "bank_form_date": "24/11/2026",
            "bank_holder_name": "Nurul Aina",
            "bank_ic_no": "900101-02-5678",
            "bank_phone": "019-9876543",
            "bank_account_no": "1234567890",
            "bank_name_branch": "Maybank Cawangan Changlun",
            "bank_address": "No 12 Pekan Changlun, 06010 Kedah",
            "bank_applicant_address": "UUM Sintok, Kedah",
            "bank_email": "aina@uum.edu.my",
        },
    )
    assert bank_rep["skipped"] == []
    root_bank = _assert_zip_parts_preserved(OFFICIAL_PATHS["FORM-BEN-036"], bank_bytes)
    txt_bank = _all_text(root_bank)
    assert "Tarikh: 24/11/2026" in txt_bank
    assert "Nurul Aina" in txt_bank
    assert "1234567890" in txt_bank
    assert "Maybank Cawangan Changlun" in txt_bank
    assert "(Untuk Tujuan Pembayaran)" in txt_bank

    # 2. RMC 001 RaIIS
    rmc001_bytes, rmc001_rep = fill_official_docx(
        OFFICIAL_PATHS["FORM-RMC-069"],
        "FORM-RMC-069",
        {
            "pi_name": "Prof. Madya Dr. Karim",
            "email": "karim@uum.edu.my",
            "project_title": "Smart Analytics for UUM",
            "research_type": "Applied",
            "grant_scheme": "FRGS KPT",
            "approved_amount": "RM 55,000",
            "research_category": "S&T",
            "niche_area": "Smart Digital Opportunities",
        },
    )
    assert rmc001_rep["skipped"] == []
    root001 = _assert_zip_parts_preserved(OFFICIAL_PATHS["FORM-RMC-069"], rmc001_bytes)
    txt001 = _all_text(root001)
    assert "Prof. Madya Dr. Karim" in txt001
    assert txt001.count("karim@uum.edu.my") == 1

    # 3. HEA Minor Change (CFORM-UNI-006)
    hea_bytes, hea_rep = fill_official_docx(
        OFFICIAL_PATHS["CFORM-UNI-006"],
        "CFORM-UNI-006",
        {
            "student_name": "Siti Aisyah",
            "matric_no": "290123",
            "school": "SOC",
            "current_minor": "Multimedia",
            "target_minor": "Entrepreneurship",
            "reason": "Aligns with final year project",
        },
    )
    assert hea_rep["skipped"] == []
    root_hea = _assert_zip_parts_preserved(OFFICIAL_PATHS["CFORM-UNI-006"], hea_bytes)
    txt_hea = _all_text(root_hea)
    assert "Siti Aisyah" in txt_hea
    assert "Entrepreneurship" in txt_hea


def test_split_run_handling_strips_prooferr_and_sets_xml_space_preserve():
    # Safeguard 3: Split <w:r> runs with <w:proofErr> noise must coalesce cleanly and preserve <w:rPr> + xml:space="preserve"
    sample_xml = (
        b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        b'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        b'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" mc:Ignorable="w14">'
        b"<w:body><w:tbl><w:tr><w:tc>"
        b"<w:p>"
        b"<w:r><w:rPr><w:sz w:val=\"20\"/></w:rPr><w:t>Saya,</w:t></w:r>"
        b"<w:proofErr w:type=\"spellStart\"/>"
        b"<w:r><w:rPr><w:sz w:val=\"20\"/></w:rPr><w:t>........</w:t></w:r>"
        b"<w:proofErr w:type=\"spellEnd\"/>"
        b"<w:r><w:rPr><w:sz w:val=\"20\"/></w:rPr><w:t>..... No. KP </w:t></w:r>"
        b"<w:r><w:t>.........</w:t></w:r>"
        b"</w:p>"
        b"<w:p>"
        b"<w:r><w:rPr><w:sz w:val=\"20\"/></w:rPr><w:t>Dari </w:t></w:r>"
        b"<w:proofErr w:type=\"gramStart\"/>"
        b"<w:r><w:t>        hingga</w:t></w:r>"
        b"<w:proofErr w:type=\"gramEnd\"/>"
        b"</w:p>"
        b"</w:tc></w:tr></w:tbl></w:body></w:document>"
    )
    root, ns_pairs, attrs = parse_docx_xml(sample_xml)
    assert _inject_dotted_template_in_root(root, "Saya,", ["Ali Bin Abu", "900101-02-5678"])
    tc = root.find(f".//{W}tc")
    assert tc is not None
    assert _inject_inline_fill_between(tc, "Dari", "Dari 01/01/2027 hingga 31/12/2027")

    # Verify proofErr stripped, rPr preserved, xml:space="preserve" set, and zero ns0: on serialize
    assert root.find(f".//{W}proofErr") is None
    assert root.find(f".//{W}rPr") is not None
    t_nodes = list(root.iter(f"{W}t"))
    assert len(t_nodes) == 2
    for t_node in t_nodes:
        assert t_node.get(XML_SPACE_ATTR) == "preserve"
    assert "Ali Bin Abu" in (t_nodes[0].text or "")
    assert "900101-02-5678" in (t_nodes[0].text or "")
    assert "Dari 01/01/2027 hingga 31/12/2027" == (t_nodes[1].text or "")

    out_xml = serialize_docx_xml(root, ns_pairs, attrs).decode("utf-8")
    assert not re.search(r"\bns\d+:", out_xml)
    assert 'mc:Ignorable="w14"' in out_xml


def test_word_mcp_server_security_and_stdio_hygiene(tmp_path):
    root_dir = os.getcwd()
    allowed_dir = os.path.join(root_dir, "circular_forms")
    registry = {
        "FORM-BEN-036": {
            "doc_id": "FORM-BEN-036",
            "title": "Borang Maklumat Akaun (Individu)",
            "department": "RMC",
            "file_path": OFFICIAL_PATHS["FORM-BEN-036"],
        }
    }

    # 1. Safeguard 1A: HTTP-mode MCP server rejects output_path
    http_server = create_word_mcp_server(root_dir, allowed_dir, lambda: registry, allow_disk_output=False)
    http_client = create_word_mcp_client(root_dir, allowed_dir, lambda: registry, allow_disk_output=False)
    tools = http_client.list_tools()
    assert any(t["name"] == "word_fill_uum_form" for t in tools)

    bad_http = http_server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 99,
            "method": "tools/call",
            "params": {
                "name": "word_fill_uum_form",
                "arguments": {
                    "doc_id": "FORM-BEN-036",
                    "values": {"bank_holder_name": "Test User"},
                    "output_path": str(tmp_path / "forbidden_http.docx"),
                },
            },
        }
    )
    assert bad_http is not None and "error" in bad_http
    assert bad_http["error"]["code"] == -32602
    assert not (tmp_path / "forbidden_http.docx").exists()

    # In-memory base64 works cleanly on HTTP-mode client
    mem_res = http_client.call_tool(
        "word_fill_uum_form",
        {"doc_id": "FORM-BEN-036", "values": {"bank_holder_name": "Test User"}, "return_base64": True},
    )
    decoded = base64.b64decode(mem_res["docx_base64"])
    _assert_zip_parts_preserved(OFFICIAL_PATHS["FORM-BEN-036"], decoded)

    # 2. Safeguard 1B: stdio-mode MCP server forbids writing inside circular_forms/ or overwriting source
    stdio_server = create_word_mcp_server(root_dir, allowed_dir, lambda: registry, allow_disk_output=True)
    inside_circulars = stdio_server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 100,
            "method": "tools/call",
            "params": {
                "name": "word_fill_uum_form",
                "arguments": {
                    "doc_id": "FORM-BEN-036",
                    "values": {"bank_holder_name": "Test User"},
                    "output_path": os.path.join(allowed_dir, "evil_overwrite.docx"),
                },
            },
        }
    )
    assert inside_circulars is not None and "error" in inside_circulars
    assert inside_circulars["error"]["code"] == -32602

    # Valid path outside circular_forms/ succeeds on stdio mode
    safe_out = tmp_path / "safe_filled.docx"
    ok_disk = stdio_server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 101,
            "method": "tools/call",
            "params": {
                "name": "word_fill_uum_form",
                "arguments": {
                    "doc_id": "FORM-BEN-036",
                    "values": {"bank_holder_name": "Safe Local Output"},
                    "output_path": str(safe_out),
                },
            },
        }
    )
    assert ok_disk is not None and "result" in ok_disk
    assert safe_out.is_file()

    # 3. Safeguard 5: Standalone stdio server emits ONLY valid JSON-RPC frames to stdout
    stdin_payload = (
        json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "pytest", "version": "1"}},
            }
        )
        + "\n"
        + json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        + "\n"
    )
    proc = subprocess.run(
        [sys.executable, "scripts/word_mcp_server.py"],
        input=stdin_payload,
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert proc.returncode == 0, f"stdio server failed: {proc.stderr}"
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    assert len(lines) == 2, f"Unexpected non-JSON-RPC output on stdout: {proc.stdout!r}"
    frame1 = json.loads(lines[0])
    frame2 = json.loads(lines[1])
    assert frame1["id"] == 1 and frame1["result"]["serverInfo"]["name"] == "uum-msword-mcp"
    assert frame2["id"] == 2 and len(frame2["result"]["tools"]) >= 5


def test_sanitize_docx_filename():
    safe = sanitize_docx_filename("RMC/008 Borang Lantikan (RA & GRA).docx")
    assert "/" not in safe
    assert " " not in safe
    assert safe.endswith("_filled.docx")


def test_autofill_form_fields_blocks_hallucinated_sensitive_ids(monkeypatch):
    schema = get_form_template_schema(
        {
            "doc_id": "FORM-RMC-073",
            "code": "RMC-APP-GU",
            "title": "Application Form for University Grant",
            "department": "RMC",
            "file_path": OFFICIAL_PATHS["FORM-RMC-073"],
        }
    )

    ai = AIProvider()
    ai.gemini_key = ""
    ai.groq_key = ""
    ai.openrouter_key = ""
    ai.primary_provider = "gemini"

    # 1. Offline mode returns {} cleanly without throwing
    assert autofill_form_fields(ai, schema, "My project is on AI for UUM SOC.") == {}

    # 2. If an LLM hallucinates sensitive fields not present in user context, post-filter strips them
    ai.groq_key = "dummy-test-key"
    monkeypatch.setattr(
        "src.form_generator._call_autofill_llm",
        lambda _ai, _sys, _usr: (
            '{"project_title": "AI Governance Assistant", '
            '"school": "School of Computing (SOC)", '
            '"staff_id": "99999", '
            '"ic_no": "900101-02-5678", '
            '"phone": "012-3456789", '
            '"email": "fake@uum.edu.my"}'
        ),
    )

    filtered = autofill_form_fields(
        ai,
        schema,
        "I am from School of Computing (SOC) proposing AI Governance Assistant. My email is real_user@uum.edu.my",
    )
    assert filtered.get("project_title") == "AI Governance Assistant"
    assert filtered.get("school") == "School of Computing (SOC)"
    assert "staff_id" not in filtered
    assert "ic_no" not in filtered
    assert "phone" not in filtered

    # When a sensitive value IS explicitly provided verbatim in user context, allow it
    monkeypatch.setattr(
        "src.form_generator._call_autofill_llm",
        lambda _ai, _sys, _usr: '{"project_title": "AI Governance Assistant", "email": "real_user@uum.edu.my"}',
    )
    allowed = autofill_form_fields(
        ai,
        schema,
        "Proposing AI Governance Assistant, contact real_user@uum.edu.my",
    )
    assert allowed.get("email") == "real_user@uum.edu.my"


def _rmc073_schema():
    return get_form_template_schema(
        {"doc_id": "FORM-RMC-073", "title": "University Grant", "file_path": OFFICIAL_PATHS["FORM-RMC-073"]}
    )


def test_autofill_budget_votes_keep_only_breakdowns_with_correct_maths(monkeypatch):
    ai = AIProvider()
    ai.gemini_key, ai.groq_key, ai.primary_provider = "", "dummy-test-key", "groq"
    seen: dict[str, str] = {}

    def fake_llm(_ai, _sys, usr):
        seen["usr"] = usr
        return json.dumps(
            {
                "vote_11000": "1 GRA x RM 1,000 x 12 months = RM 12,000.00",
                "vote_21000": "2 trips x RM 1,000 = RM 4,500.00",
                "vote_24000": "0.00",
                "vote_27000": "Laptop = RM 3,000.00\nSensor kit x 2 x RM 1,500 = RM 3,000.00\nTotal = RM 6,000.00",
                "vote_29000": "Proofreading and publication = RM 7,500.00",
                "vote_35000": "Laptop = RM 3,000.00\nTotal = RM 9,000.00",
            }
        )

    monkeypatch.setattr("src.form_generator._call_autofill_llm", fake_llm)
    out = autofill_form_fields(ai, _rmc073_schema(), "1 GRA at RM 1,000 a month for 12 months; travel RM 4,500.")

    assert "format: e.g., 1 GRA x RM" in seen["usr"]
    assert out["vote_11000"] == "1 GRA x RM 1,000 x 12 months = RM 12,000.00"
    assert out["vote_27000"].endswith("Total = RM 6,000.00")
    assert out["vote_29000"] == "Proofreading and publication = RM 7,500.00"
    assert "vote_21000" not in out  # 2 x 1,000 is not 4,500
    assert "vote_24000" not in out  # a zero vote the notes never mention
    assert "vote_35000" not in out  # total line does not add up


def test_autofill_with_ollama_primary_uses_only_the_local_model(monkeypatch):
    from src import form_generator

    ai = AIProvider()
    ai.gemini_key, ai.groq_key, ai.primary_provider = "g-key", "q-key", "ollama"
    called: list[str] = []

    class FakeRes:
        status_code = 200

        @staticmethod
        def json():
            return {"message": {"content": '{"project_title": "Local Model Title"}'}}

    def fake_post(url, **_kw):
        called.append(url)
        return FakeRes()

    monkeypatch.setattr(form_generator.requests, "post", fake_post)
    monkeypatch.setattr("src.uum_experts.resolve_uum_expert_identity", lambda **_kw: None)
    out = autofill_form_fields(ai, _rmc073_schema(), "Title: Local Model Title")

    assert out.get("project_title") == "Local Model Title"
    assert called and all(u.startswith(ai.ollama_url) for u in called)


def test_draft_one_field_returns_only_that_field_and_still_refuses_guessed_ids(monkeypatch):
    ai = AIProvider()
    ai.gemini_key, ai.groq_key, ai.primary_provider = "", "dummy-test-key", "groq"
    prompts: list[str] = []

    def fake_llm(_ai, _sys, usr):
        prompts.append(usr)
        return json.dumps({"research_objectives": "1. Index circulars.", "project_title": "Other", "staff_id": "4821"})

    monkeypatch.setattr("src.form_generator._call_autofill_llm", fake_llm)
    notes = "Staff ID: 5698. Objective: index UUM circulars."
    out = autofill_form_fields(ai, _rmc073_schema(), notes, only_keys=["research_objectives"])
    assert out == {"research_objectives": "1. Index circulars."}
    assert '"research_objectives"' in prompts[0] and '"project_title"' not in prompts[0]

    out = autofill_form_fields(ai, _rmc073_schema(), "Objective: index UUM circulars.", only_keys=["staff_id"])
    assert out == {}


def test_vote_rows_skip_details_that_only_repeat_the_subtotal():
    from src.form_generator import _collect_grant_vote_rows

    rows = _collect_grant_vote_rows({"vote_11000": "12000.00", "vote_21000": "Fieldwork = RM 4,500.00"})
    assert rows[0][1:] == ("-", "RM 12,000.00")
    assert rows[1][1:] == ("Fieldwork = RM 4,500.00", "RM 4,500.00")


def test_dynamic_docx_mcp_fill_on_unmapped_form():
    dyn_id, dyn_path = DYNAMIC_DOCX_SAMPLE
    if not os.path.isfile(dyn_path):
        pytest.skip("Sample dynamic .docx not present")
    schema = get_form_template_schema({"doc_id": dyn_id, "title": "RMC 012", "file_path": dyn_path})
    first_key = schema["sections"][0]["fields"][0]["key"]
    filled_bytes, report = fill_official_docx(dyn_path, dyn_id, {first_key: "Dynamic MCP Value"})
    assert report["fill_mode"] == "dynamic_mcp"
    assert first_key in report["filled"]
    root = _assert_zip_parts_preserved(dyn_path, filled_bytes)
    assert "Dynamic MCP Value" in _all_text(root)


def test_extract_uploaded_document_text_supports_txt_docx_pdf_and_rejects_bad_files():
    # 1. Plain text CV
    txt_res = extract_uploaded_document_text("my_cv.txt", b"Name: Abbas Abu Dzarr\nSchool: SOC UUM\nSkills: Python")
    assert txt_res["filename"] == "my_cv.txt"
    assert "Abbas Abu Dzarr" in txt_res["text"]

    # 2. Real .docx file (table + paragraphs)
    with open(OFFICIAL_PATHS["FORM-BEN-036"], "rb") as f:
        docx_res = extract_uploaded_document_text("resume.docx", f.read())
    assert "BORANG MAKLUMAT AKAUN" in docx_res["text"]

    # 3. Real PDF file from repository
    sample_pdf = "circular_forms/RMC/01_Forms/FORMAT_LAPORAN_AKHIR.pdf"
    if os.path.isfile(sample_pdf):
        with open(sample_pdf, "rb") as f:
            pdf_res = extract_uploaded_document_text("cv_sample.pdf", f.read())
        assert pdf_res["char_count"] > 20

    # 4. Unsupported extension & invalid PDF header rejected cleanly
    with pytest.raises(ValueError, match="Unsupported file type"):
        extract_uploaded_document_text("malware.exe", b"MZ...")
    with pytest.raises(ValueError, match="Invalid PDF"):
        extract_uploaded_document_text("fake.pdf", b"not a pdf")


def test_complete_proposal_sections_a_to_g_and_appendix_before_sectpr():
    from src.form_generator import build_complete_proposal_preview
    from src.word_mcp import parse_docx_xml

    # XML DTD / ENTITY hardening check
    with pytest.raises(ValueError, match="Unsafe XML declaration"):
        parse_docx_xml(b'<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><w:document/>')

    orig_path = OFFICIAL_PATHS["FORM-RMC-073"]
    values = {
        "project_title": "Unified Cybersecurity & Governance AI Proposal",
        "leader_name": "Dr. Syafiq Ahmad",
        "staff_id": "2822",
        "school": "School of Computing (SOC), UUM CAS",
        "fax": "04-9285067",
        "email": "syafiq@uum.edu.my",
        "proposal_executive_summary": "An integrated framework uniting institutional RAG with secure form automation.",
        "research_background": "Public universities require auditable bilingual compliance workflows.",
        "research_objectives": "i) To design a unified proposal compiler.\nii) To evaluate retrieval accuracy.",
        "research_methodology": "Design Science Research across 4 iterative phases.",
        "proposal_flowchart": "Stage 1: Requirements & Corpus Audit\nStage 2: Prototype Build & Evaluation",
        "gantt_milestones_rows": (
            "Literature Review & Ethics | Review Matrix | Q1\n"
            "Prototype & Experiments | Working System | Q2, Q3\n"
            "Journal Manuscript & Closeout | Scopus Paper | M10-M12"
        ),
        "expected_results": "2 Scopus publications and 1 MSc graduate.",
        "proposal_references": "[1] Lewis et al. (2020). Retrieval-Augmented Generation. NeurIPS.",
        "vote_11000": "1 GRA x RM 1,500 x 10 months = RM 15,000.00",
        "vote_29000": "Scopus APC = RM 2,500.00",
        "other_grants_details": "FRGS 2026 — RM 45,000.00 (Under Review)",
        "declaration_date": "02/12/2026",
    }

    filled_bytes, report = fill_official_docx(orig_path, "FORM-RMC-073", values)
    assert report["skipped"] == []
    assert report["appendix_appended"] is True
    assert "requested_budget" in report["auto_propagated"]
    assert "declaration_accurate" in report["auto_propagated"]

    root = _assert_zip_parts_preserved(orig_path, filled_bytes)
    body = root.find(f"{W}body")
    assert body is not None
    # <w:sectPr> MUST stay the final child of <w:body> for valid WordprocessingML
    assert list(body)[-1].tag == f"{W}sectPr"

    full_txt = _all_text(root)
    assert "04-9285067" in full_txt
    assert "FRGS 2026 — RM 45,000.00 (Under Review)" in full_txt
    assert "02/12/2026" in full_txt
    assert "Date/Tarikh" in full_txt
    assert "APPENDIX A / LAMPIRAN A: COMPLETE RESEARCH PROPOSAL" in full_txt
    assert "Stage 1: Requirements & Corpus Audit" in full_txt
    assert "Literature Review & Ethics" in full_txt
    assert "RM 17,500.00" in full_txt

    # Unified browser preview payload matches resolved values & Gantt structure
    schema = get_form_template_schema({"doc_id": "FORM-RMC-073", "title": "University Grant", "file_path": orig_path})
    preview_doc = build_complete_proposal_preview("FORM-RMC-073", schema, values)
    assert preview_doc["is_grant_proposal"] is True
    assert preview_doc["appendix_included"] is True
    assert preview_doc["requested_budget"] == "RM 17,500.00"
    assert len(preview_doc["tables"]["gantt_milestones"]) == 3
    assert preview_doc["tables"]["gantt_milestones"][0]["quarters"] == [True, False, False, False]
    assert preview_doc["tables"]["gantt_milestones"][1]["quarters"] == [False, True, True, False]
    assert preview_doc["tables"]["gantt_milestones"][2]["quarters"] == [False, False, False, True]
    assert len(preview_doc["tables"]["budget_votes"]) == 2


def test_placeholder_detector_flags_blanks_and_avoids_false_positives():
    from src.form_generator import find_placeholder_match

    for bad in ("xxx", "Draft XXX title", "Budget TBD", "TODO fill later", "[insert date]", ".....", "____"):
        assert find_placeholder_match(bad), f"Expected placeholder flag for {bad!r}"

    for clean in ("Tiada", "N/A", "-", "Wait...", "Data collection etc...", "Chapter XX", "Proxy server", "flexbox layout"):
        assert find_placeholder_match(clean) == "", f"Unexpected false positive for {clean!r}"


def test_validate_form_values_tracks_required_conditional_budget_and_preview():
    from src.form_generator import build_complete_proposal_preview, validate_form_values

    orig_path = OFFICIAL_PATHS["FORM-RMC-073"]
    schema = get_form_template_schema({"doc_id": "FORM-RMC-073", "title": "University Grant", "file_path": orig_path})

    assert "Vot codes 11000–35000" in schema["steps"][1]
    assert schema["budget_ceiling"] == {
        "max_rm": None,
        "min_rm": 5000.0,
        "min_ref": {"source_code": "CIRC-RMC-165", "section": "§5.1", "page": 3},
        "vot_caps": {
            "21000": {"ratio": 0.40, "source_code": "CIRC-RMC-165", "section": "§7.2(f)", "page": 3},
            "35000": {"ratio": 0.40, "source_code": "CIRC-RMC-165", "section": "§7.7", "page": 4},
        },
    }
    fax_field = next(f for f in schema["sections"][0]["fields"] if f["key"] == "fax")
    assert fax_field.get("optional_tag") is True
    budget_field = next(f for f in schema["sections"][4]["fields"] if f["key"] == "requested_budget")
    assert budget_field.get("readonly") is True

    empty_res = validate_form_values("FORM-RMC-073", schema, {})
    assert empty_res["ready"] is False
    assert empty_res["completion_pct"] == 0
    assert empty_res["required_total"] == 28
    assert sum(s["req_total"] for s in empty_res["sections"]) == empty_res["required_total"]
    missing_keys = {m["key"] for m in empty_res["missing_required"]}
    assert "project_title" in missing_keys
    assert "retirement_date" not in missing_keys
    assert "contract_expiry_date" not in missing_keys

    # Selecting Permanent or Contract keeps the required denominator identical (28)
    perm_res = validate_form_values("FORM-RMC-073", schema, {"employment_status": "Permanent / Tetap"})
    assert perm_res["required_total"] == 28
    perm_missing = {m["key"] for m in perm_res["missing_required"]}
    assert "retirement_date" in perm_missing
    assert "contract_expiry_date" not in perm_missing

    contract_res = validate_form_values("FORM-RMC-073", schema, {"employment_status": "Contract / Kontrak"})
    assert contract_res["required_total"] == 28
    contract_missing = {m["key"] for m in contract_res["missing_required"]}
    assert "contract_expiry_date" in contract_missing
    assert "retirement_date" not in contract_missing

    complete_vals = {
        "project_title": "AI-Driven Cybersecurity Circular System",
        "staff_id": "2822",
        "leader_name": "DR. SYAFIQ BIN AHMAD",
        "school": "School of Computing (SOC)",
        "ic_no": "900101-02-5678",
        "employment_status": "Permanent / Tetap",
        "retirement_date": "01/01/2045",
        "position": "Senior Lecturer / Pensyarah Kanan",
        "phone": "012-3456789",
        "email": "syafiq@uum.edu.my",
        "research_category": "Science and Technology",
        "niche_area": "Smart Digital Opportunities",
        "for_code": "F1020104",
        "soe_code": "S2010200",
        "duration_months": "12 Months",
        "duration_from": "01/01/2027",
        "duration_to": "31/12/2027",
        "grant_track_rows": "Tiada",
        "publication_rows": "None",
        "research_background": "Addresses fragmented retrieval of UUM circulars and grant forms.",
        "research_objectives": "i) Build hybrid bilingual RAG.\nii) Validate form completion accuracy.",
        "research_methodology": "Iterative corpus indexing, OpenXML mapping, and empirical evaluation.",
        "proposal_flowchart": "Stage 1: Review\nStage 2: Prototype",
        "gantt_milestones_rows": "Literature Review | Review Matrix | Q1",
        "expected_results": "2 Scopus journal articles and 1 MSc student trained.",
        "vote_11000": "1 GRA x RM 1,500 x 10 months = RM 15,000.00",
        "declaration_accurate": "Yes — Tick (√) Accurate Information Declaration",
        "declaration_date": "02/12/2026",
    }
    ok_res = validate_form_values("FORM-RMC-073", schema, complete_vals)
    assert ok_res["ready"] is True
    assert ok_res["completion_pct"] == 100
    assert ok_res["required_filled"] == 28
    assert ok_res["required_total"] == 28
    assert ok_res["missing_required"] == []
    assert ok_res["placeholder_warnings"] == []

    # Typed requested_budget with zero vot lines leaves Section F incomplete
    no_vot_vals = dict(complete_vals, vote_11000="", requested_budget="RM 22,500.00")
    no_vot_res = validate_form_values("FORM-RMC-073", schema, no_vot_vals)
    assert no_vot_res["ready"] is False
    assert no_vot_res["sections"][4]["status"] != "complete"

    # Below RM 5,000 minimum cites CIRC-RMC-165 §5.1, PDF p. 3
    low_vals = dict(complete_vals, vote_11000="1 GRA x RM 1,000 x 4 months = RM 4,000.00")
    low_res = validate_form_values("FORM-RMC-073", schema, low_vals)
    assert low_res["ready"] is False
    assert any("CIRC-RMC-165 §5.1, PDF p. 3" in w["message"] for w in low_res["placeholder_warnings"])

    # Vot 21000 at 50% cites CIRC-RMC-165 §7.2(f), PDF p. 3; Vot 35000 at 50% cites §7.7, PDF p. 4
    cap21_vals = dict(
        complete_vals,
        vote_11000="1 GRA x RM 1,000 x 10 months = RM 10,000.00",
        vote_21000="Fieldwork travel = RM 10,000.00",
    )
    cap21_res = validate_form_values("FORM-RMC-073", schema, cap21_vals)
    assert cap21_res["ready"] is False
    assert any("CIRC-RMC-165 §7.2(f), PDF p. 3" in w["message"] for w in cap21_res["placeholder_warnings"])

    cap35_vals = dict(
        complete_vals,
        vote_11000="1 GRA x RM 1,000 x 10 months = RM 10,000.00",
        vote_35000="GPU workstation = RM 10,000.00",
    )
    cap35_res = validate_form_values("FORM-RMC-073", schema, cap35_vals)
    assert cap35_res["ready"] is False
    assert any("CIRC-RMC-165 §7.7, PDF p. 4" in w["message"] for w in cap35_res["placeholder_warnings"])

    # Introducing an "xxx" placeholder marks form not ready and flags warning
    flagged_vals = dict(complete_vals, project_title="AI Governance xxx")
    flagged_res = validate_form_values("FORM-RMC-073", schema, flagged_vals)
    assert flagged_res["ready"] is False
    assert len(flagged_res["placeholder_warnings"]) == 1
    assert flagged_res["placeholder_warnings"][0]["key"] == "project_title"

    preview = build_complete_proposal_preview("FORM-RMC-073", schema, complete_vals)
    assert preview["validation"]["ready"] is True
    assert preview["validation"]["completion_pct"] == 100


def test_grant_package_steps_are_ordered_and_carry_only_the_right_person():
    from src.form_generator import _related_forms_for

    forms = _related_forms_for("FORM-RMC-069")
    assert [(f["step"], f["doc_id"], f["stage"]) for f in forms] == [
        (1, "FORM-RMC-073", "now"),
        (2, "FORM-RMC-069", "approved"),
        (3, "FORM-RMC-060", "hiring"),
    ]
    # RMC 008 already embeds the bank form, so the standalone one stays out of the package
    assert _related_forms_for("FORM-BEN-036") == []
    by_id = {f["doc_id"]: f for f in forms}
    assert by_id["FORM-RMC-069"]["current"] is True
    # RMC 001 takes the leader from RMC-073
    assert by_id["FORM-RMC-069"]["carry"]["FORM-RMC-073"]["pi_name"] == "leader_name"
    # RMC 008's own phone/email are the candidate's: only the PI block comes from RMC-073
    rmc008 = by_id["FORM-RMC-060"]["carry"]["FORM-RMC-073"]
    assert rmc008["pi_email"] == "email" and "email" not in rmc008 and "phone" not in rmc008
    # Every carried key exists in both forms' schemas
    for f in forms:
        target_keys = _schema_keys(f["doc_id"])
        for src_id, mapping in f["carry"].items():
            src_keys = _schema_keys(src_id)
            assert set(mapping) <= target_keys, (f["doc_id"], set(mapping) - target_keys)
            assert set(mapping.values()) <= src_keys, (src_id, set(mapping.values()) - src_keys)


def _schema_keys(doc_id):
    schema = get_form_template_schema({"doc_id": doc_id, "title": doc_id, "file_path": OFFICIAL_PATHS[doc_id]})
    return {f["key"] for sec in schema["sections"] for f in sec["fields"]}


def test_rmc_073_keeps_subtables_together_strips_journal_italic_and_lists_related_forms():
    orig_path = OFFICIAL_PATHS["FORM-RMC-073"]
    schema = get_form_template_schema({"doc_id": "FORM-RMC-073", "title": "University Grant", "file_path": orig_path})
    rel_ids = [r["doc_id"] for r in schema.get("related_forms", [])]
    assert rel_ids == ["FORM-RMC-073", "FORM-RMC-069", "FORM-RMC-060"]
    assert schema["related_forms"][0]["current"] is True

    # Even with co_researchers_rows empty, C(vi) R06..R12 must stay unsplittable and the heading rows must stay
    # with the first data row; later rows may flow to the next page like the blank, so filling adds no page.
    filled_bytes, _report = fill_official_docx(
        orig_path,
        "FORM-RMC-073",
        {
            "project_title": "Test Pagination Stability",
            "target_journal": "Journal of Systems and Software",
        },
    )
    root = _assert_zip_parts_preserved(orig_path, filled_bytes)
    tbls = list(root.iter(f"{W}tbl"))
    main_tbl = next(t for t in tbls if "Other Researchers (Maximum of five researchers)" in _all_text(t))
    rows = main_tbl.findall(f"{W}tr")

    # C(v) Proposed journal appended run must not inherit italic (<w:i/>)
    journal_row_text_runs = [
        r for r in rows[5].iter(f"{W}r") if "Journal of Systems and Software" in "".join(t.text or "" for t in r.iter(f"{W}t"))
    ]
    assert journal_row_text_runs
    for run in journal_row_text_runs:
        r_pr = run.find(f"{W}rPr")
        assert r_pr is None or r_pr.find(f"{W}i") is None

    # C(vi) R06..R12: cantSplit on all 7 rows; keepNext only on the heading rows R06..R07
    def has_keep_next(r_idx):
        paras = [p for tc in rows[r_idx].findall(f"{W}tc") for p in tc.findall(f"{W}p")]
        return bool(paras) and all(p.find(f"{W}pPr") is not None and p.find(f"{W}pPr").find(f"{W}keepNext") is not None for p in paras)

    for r_idx in range(6, 13):
        tr_pr = rows[r_idx].find(f"{W}trPr")
        assert tr_pr is not None and tr_pr.find(f"{W}cantSplit") is not None
    assert has_keep_next(6) and has_keep_next(7)
    assert not any(has_keep_next(r_idx) for r_idx in range(8, 13))


def test_rmc_073_co_researcher_rows_keep_word_list_numbering_without_duplicate_number():
    orig_path = OFFICIAL_PATHS["FORM-RMC-073"]
    filled_bytes, _report = fill_official_docx(
        orig_path, "FORM-RMC-073", {"co_researchers_rows": "Dr. Ali Ahmad | 4120 | Yes"}
    )
    root = _assert_zip_parts_preserved(orig_path, filled_bytes)
    main_tbl = next(t for t in root.iter(f"{W}tbl") if "Other Researchers (Maximum of five researchers)" in _all_text(t))
    row = next(r for r in main_tbl.findall(f"{W}tr") if "Dr. Ali Ahmad" in _all_text(r))
    tcs = row.findall(f"{W}tc")
    # BIL cell numbers itself via w:numPr; the filler must not add a second "1."
    assert tcs[1].find(f".//{W}numPr") is not None
    assert _all_text(tcs[1]).strip() == ""
    assert "Dr. Ali Ahmad" in _all_text(tcs[2])


def test_autofill_detects_4digit_staff_id_offline_and_enriches_from_uum_experts(monkeypatch):
    from src.form_generator import _verify_sensitive_value_in_context

    assert _verify_sensitive_value_in_context("5698", "Project Leader Staff ID: 5698") is True
    assert _verify_sensitive_value_in_context("No.Per. 5698", "Staff ID: 5698") is True
    assert _verify_sensitive_value_in_context("9999", "Staff ID: 5698") is False
    # A bare short number is not evidence of a Staff ID.
    assert _verify_sensitive_value_in_context("3", "I have 3 years of experience") is False
    assert _verify_sensitive_value_in_context("No.Per. 3", "I have 3 years of experience") is False
    # IC digits scattered across unrelated numbers must not pass.
    assert _verify_sensitive_value_in_context("900101-02-5678", "Born 900101, room 02, code 5678") is False
    assert _verify_sensitive_value_in_context("900101025678", "IC: 900101-02-5678") is True
    assert _verify_sensitive_value_in_context("900101-02-5678", "IC: 900101-02-5678") is True
    assert _verify_sensitive_value_in_context("ahmad@uum.edu.my", "Email ahmad@uum.edu.my") is True

    orig_path = OFFICIAL_PATHS["FORM-RMC-073"]
    schema = get_form_template_schema({"doc_id": "FORM-RMC-073", "title": "University Grant", "file_path": orig_path})

    # 1. Offline mode still extracts explicit Staff ID & UUM email deterministically via regex
    ai_offline = AIProvider()
    ai_offline.gemini_key = ""
    ai_offline.groq_key = ""
    ai_offline.openrouter_key = ""
    monkeypatch.setattr("src.uum_experts.resolve_uum_expert_identity", lambda **_kw: None)
    offline_vals = autofill_form_fields(
        ai_offline,
        schema,
        "No.Per: 5698 | Email: syafiq.pozi@uum.edu.my | Mobile: 012-3456789",
    )
    assert offline_vals["staff_id"] == "5698"
    assert offline_vals["email"] == "syafiq.pozi@uum.edu.my"
    assert offline_vals["phone"] == "012-3456789"

    # 2. Uploaded CV with Name + Email (no Staff ID written) auto-resolves Staff ID via UUM Experts
    monkeypatch.setattr(
        "src.uum_experts.resolve_uum_expert_identity",
        lambda staff_id="", email="", name="", **_kw: (
            {
                "staff_id": "5698",
                "form_values": {
                    "staff_id": "5698",
                    "leader_name": "Dr. Muhammad Syafiq bin Mohd Pozi",
                    "school": "Pengkomputeran, UUM College of Arts and Sciences",
                    "position": "Lecturer / Pensyarah",
                    "email": "syafiq.pozi@uum.edu.my",
                },
            }
            if email == "syafiq.pozi@uum.edu.my"
            else None
        ),
    )
    cv_vals = autofill_form_fields(
        ai_offline,
        schema,
        "CURRICULUM VITAE\nDr. Muhammad Syafiq bin Mohd Pozi\nsyafiq.pozi@uum.edu.my\nSchool of Computing, UUM",
    )
    assert cv_vals["staff_id"] == "5698"
    assert cv_vals["leader_name"] == "Dr. Muhammad Syafiq bin Mohd Pozi"
    assert cv_vals["position"] == "Lecturer / Pensyarah"


def test_bank_account_individu_and_rmc008_coi_layout_compaction():
    # 1. FORM-BEN-036: 3 aligned footer rows, no leftover Alamat Bank underlines, left-aligned values, short Tandatangan line
    ben_path = OFFICIAL_PATHS["FORM-BEN-036"]
    ben_vals = {
        "bank_form_date": "03/12/2026",
        "bank_holder_name": "NURUL IZZATI BINTI KAMARULZAMAN",
        "bank_ic_no": "900101-02-5678",
        "bank_phone": "017-9004411",
        "bank_account_no": "1234567890",
        "bank_name_branch": "Bank Islam Malaysia Berhad, Cawangan Changlun",
        "bank_address": "No. 12 & 13, Pusat Perniagaan Pekan Changlun, 06010 Changlun, Kedah Darul Aman",
        "bank_applicant_address": "Inasis Tradewinds, Universiti Utara Malaysia, 06010 UUM Sintok, Kedah Darul Aman",
        "bank_email": "izzati.kamarul@student.uum.edu.my",
    }
    ben_bytes, _rep = fill_official_docx(ben_path, "FORM-BEN-036", ben_vals)
    ben_root = _assert_zip_parts_preserved(ben_path, ben_bytes)
    tbl = next(t for t in ben_root.iter(f"{W}tbl") if "nama bank/cawangan" in _all_text(t).lower())
    rows = tbl.findall(f"{W}tr")

    # Footer Alamat, No.Telefon/Fax, and Email must live in 3 distinct aligned rows
    footer_rows = [
        [_all_text(tc).strip() for tc in tr.findall(f"{W}tc")]
        for tr in rows[-3:]
    ]
    assert "Alamat" in footer_rows[0][2] and "Inasis Tradewinds" in footer_rows[0][4]
    assert "No.Telefon/Fax" in footer_rows[1][2] and "017-9004411" in footer_rows[1][4]
    assert "Email" in footer_rows[2][2] and "izzati.kamarul@student.uum.edu.my" in footer_rows[2][4]

    # No leftover long Alamat Bank underline rows (> 30 underscores) and Tandatangan underline <= 22 chars
    for tr in rows:
        tcs = tr.findall(f"{W}tc")
        row_txt = _all_text(tr)
        if "Tandatangan" in row_txt and len(tcs) >= 5:
            ul = _all_text(tcs[4]).strip()
            assert ul and len(ul) <= 22
        else:
            assert "______________________________" not in row_txt
        for ci, tc in enumerate(tcs):
            if ci >= 2:
                for p in tc.findall(f"{W}p"):
                    jc = p.find(f"{W}pPr/{W}jc")
                    assert jc is None or jc.get(f"{W}val") != "both"
    assert "(Untuk Tujuan Pembayaran)" in _all_text(tbl)

    # 2. FORM-RMC-060 (RMC 008): COI page keeps the template's spacer paragraphs and no dangling dots after Saya,
    rmc_path = OFFICIAL_PATHS["FORM-RMC-060"]
    rmc_vals = {
        "candidate_name": "AHMAD DANIAL BIN HAKIM",
        "ic_no": "900101-02-5678",
        "school": "Pusat Pengajian Pengkomputeran (SOC)",
        "grant_type": "Kementerian Pendidikan Tinggi (FRGS)",
        "project_title": "Data-Augmented Agentic LLM Routing Framework for Edge-Cloud Institutional Computing",
        "declaration_date": "03/12/2026",
        "bank_address": "No. 12 & 13, Pekan Changlun, Kedah",
        "bank_applicant_address": "Inasis Tradewinds, UUM Sintok",
        "phone": "017-9004411",
        "email": "danial@student.uum.edu.my",
    }
    rmc_bytes, _rep2 = fill_official_docx(rmc_path, "FORM-RMC-060", rmc_vals)
    rmc_root = _assert_zip_parts_preserved(rmc_path, rmc_bytes)
    parent_map = {child: par for par in rmc_root.iter() for child in par}

    coi_heading = next(
        p for p in rmc_root.iter(f"{W}p") if "borang pengisytiharan konflik kepentingan ra/gra" in _all_text(p).lower()
    )
    container = parent_map[coi_heading]
    sibs = list(container)
    h_idx = sibs.index(coi_heading)
    logo_idx = next(
        i for i in range(h_idx - 1, max(-1, h_idx - 6), -1)
        if sibs[i].find(f".//{W}drawing") is not None or sibs[i].find(f".//{W}pict") is not None
    )
    # The COI page lives in a table cell, where Word ignores page breaks: the template's blank
    # spacer paragraphs are what push it to a new page, so they must all survive filling.
    def spacers_before_logo(paras, idx):
        count = 0
        while idx - 1 - count >= 0 and not _all_text(paras[idx - 1 - count]).strip():
            count += 1
        return count

    blank_root = _assert_zip_parts_preserved(rmc_path, open(rmc_path, "rb").read())
    blank_heading = next(
        p for p in blank_root.iter(f"{W}p") if "borang pengisytiharan konflik kepentingan ra/gra" in _all_text(p).lower()
    )
    blank_sibs = list({c: par for par in blank_root.iter() for c in par}[blank_heading])
    blank_logo_idx = next(
        i for i in range(blank_sibs.index(blank_heading) - 1, -1, -1)
        if blank_sibs[i].find(f".//{W}drawing") is not None or blank_sibs[i].find(f".//{W}pict") is not None
    )
    assert spacers_before_logo(sibs, logo_idx) == spacers_before_logo(blank_sibs, blank_logo_idx) >= 18
    assert all(sib.find(f".//{W}br[@{W}type='page']") is None for sib in sibs[:logo_idx])

    # No standalone all-dots continuation paragraph right after Saya,...
    saya_p = next(p for p in container.findall(f"{W}p") if _all_text(p).strip().startswith("Saya,"))
    saya_idx = sibs.index(saya_p)
    next_txt = _all_text(sibs[saya_idx + 1]).strip()
    assert not (next_txt and set(next_txt) <= {".", " ", "…"})


def test_autofill_markdown_test_pack_fills_all_fields_in_one_shot(monkeypatch):
    import pathlib
    import re
    from src.form_generator import _curated_schemas, find_placeholder_match

    ai_offline = AIProvider()
    ai_offline.gemini_key = None
    ai_offline.groq_key = None
    ai_offline.openrouter_key = None
    ai_offline.primary_provider = "gemini"

    def _forbid_llm(*_a, **_kw):
        raise AssertionError("Structured Auto-Fill block must fill deterministically without calling LLM")

    monkeypatch.setattr("src.form_generator._call_autofill_llm", _forbid_llm)
    monkeypatch.setattr("src.uum_experts.resolve_uum_expert_identity", lambda **_kw: None)

    schemas = _curated_schemas()
    file_map = {
        "01_RMC-APP-GU.md": ("grant_gu", 40),
        "02_RMC-001.md": ("rmc_001", 13),
        "03_RMC-008.md": ("rmc_008", 41),
        "04_BEN-EFT-IND.md": ("ben_eft_individu", 9),
    }

    repo_root = pathlib.Path(__file__).resolve().parents[1]
    md_files = sorted((repo_root / "test").glob("variation_*/*.md"))
    assert len(md_files) == 12

    fence_re = re.compile(r"```json\s*(\{[\s\S]*?\})\s*```")
    for p in md_files:
        schema_key, min_expected = file_map[p.name]
        schema = schemas[schema_key]
        uploaded = extract_uploaded_document_text(p.name, p.read_bytes())
        assert uploaded["truncated"] is False

        m = fence_re.search(uploaded["text"])
        assert m is not None, f"Missing fenced Auto-Fill JSON block in {p}"
        json_only = m.group(1)

        for mode_name, ctx in (("full_upload", uploaded["text"]), ("pasted_block", json_only)):
            filled = autofill_form_fields(ai_offline, schema, ctx)
            assert len(filled) >= min_expected, f"{p} ({mode_name}): got {len(filled)} < {min_expected}"
            assert "requested_budget" not in filled
            for val in filled.values():
                assert find_placeholder_match(val) == ""
            for sec in schema["sections"]:
                for fld in sec["fields"]:
                    if fld.get("readonly"):
                        continue
                    req_if = fld.get("required_if")
                    if isinstance(req_if, dict):
                        active = filled.get(req_if["key"]) in req_if["in"]
                        if active:
                            assert filled.get(fld["key"]), f"{p} ({mode_name}): missing active conditional {fld['key']}"
                    elif fld.get("required"):
                        assert filled.get(fld["key"]), f"{p} ({mode_name}): missing required {fld['key']}"







def _test_pack_values(md_name):
    """Auto-Fill JSON blocks from the committed test/ pack, one dict per variation."""
    import pathlib
    import re

    out = []
    for var_dir in sorted(pathlib.Path("test").glob("variation_*")):
        text = (var_dir / md_name).read_text(encoding="utf-8")
        block = re.search(r"## Auto-Fill Form.*?```json\s*(\{.*?\})\s*```", text, re.S)
        out.append((var_dir.name, json.loads(block.group(1))))
    return out


def _office_use_regions(root, doc_id):
    """Serialized XML of every region RMC fills in by hand, keyed by a readable name."""
    body = root.find(f"{W}body")
    regions = {}
    if doc_id == "FORM-RMC-060":
        kids = list(body)
        start = next(i for i, k in enumerate(kids) if k.tag == f"{W}p" and _all_text(k).strip() == "SEMAKAN DI PERINGKAT RMC")
        regions["SEMAKAN DI PERINGKAT RMC"] = kids[start : start + 2]
        for heading in ("BAHAGIAN D", "BAHAGIAN E"):  # the Bahagian E table also holds Bahagian F
            regions[heading] = [t for t in body.findall(f"{W}tbl") if _all_text(t.find(f"{W}tr")).strip().startswith(heading)]
    elif doc_id == "FORM-RMC-069":
        tables = list(body.iter(f"{W}tbl"))
        regions["Kod S/O (Untuk kegunaan RMC)"] = [
            tr for t in tables for tr in t.findall(f"{W}tr") if _all_text(tr).strip().startswith("Kod S/O (Untuk kegunaan RMC)")
        ]
        regions["UNTUK KEGUNAAN PEJABAT RMC"] = [
            t for t in tables if _all_text(t.find(f"{W}tr")).strip().upper().startswith("UNTUK KEGUNAAN PEJABAT RMC")
        ]
    for name, els in regions.items():
        assert els, f"office-use region not found: {name}"
    return {name: b"".join(ET.tostring(e) for e in els) for name, els in regions.items()}


@pytest.mark.parametrize(
    "doc_id,md_name",
    [("FORM-RMC-060", "03_RMC-008.md"), ("FORM-RMC-069", "02_RMC-001.md")],
)
def test_office_use_regions_stay_identical_to_blank_template(doc_id, md_name):
    orig_path = OFFICIAL_PATHS[doc_id]
    blank_root = ET.fromstring(zipfile.ZipFile(orig_path).read("word/document.xml"))
    blank_regions = _office_use_regions(blank_root, doc_id)
    for variation, values in _test_pack_values(md_name):
        filled_bytes, _report = fill_official_docx(orig_path, doc_id, values)
        filled_root = ET.fromstring(zipfile.ZipFile(io.BytesIO(filled_bytes)).read("word/document.xml"))
        filled_regions = _office_use_regions(filled_root, doc_id)
        for name, blank_xml in blank_regions.items():
            assert filled_regions[name] == blank_xml, f"{variation}: filler wrote into office-use region {name!r}"


def test_summarise_for_form_keeps_whole_sentences_and_points_to_appendix():
    from src.form_generator import APPENDIX_A_POINTER, summarise_for_form

    assert summarise_for_form("Short background.") == "Short background."
    one_long_sentence = "A " + "very " * 60 + "long single sentence."
    assert summarise_for_form(one_long_sentence) == one_long_sentence  # nothing left out, no pointer

    prose = "First sentence about the problem. " + "Second sentence with much more detail. " * 6
    summary = summarise_for_form(prose)
    assert summary.startswith("First sentence about the problem.")
    assert summary.endswith(APPENDIX_A_POINTER)
    assert all(s.strip() in prose for s in summary.replace(APPENDIX_A_POINTER, "").split(". ") if s.strip())

    objectives = "\n".join(f"{n}) To deliver objective number {n} with a full description of scope." for n in ("i", "ii", "iii"))
    listed = summarise_for_form(objectives)
    assert listed.splitlines()[0] == "i) To deliver objective number i with a full description of scope."
    assert listed.splitlines()[-1] == APPENDIX_A_POINTER


def test_rmc_073_section_e_shows_summary_in_form_and_full_text_in_appendix():
    from src.form_generator import APPENDIX_A_POINTER

    background = "Circulars mix scanned covers with rate tables. " + "Supersession notices make answers stale over time. " * 6
    values = {"project_title": "Summary Check", "research_background": background}
    filled_bytes, report = fill_official_docx(OFFICIAL_PATHS["FORM-RMC-073"], "FORM-RMC-073", values)
    assert report["appendix_appended"] is True
    text = _all_text(ET.fromstring(zipfile.ZipFile(io.BytesIO(filled_bytes)).read("word/document.xml")))
    form_part, appendix_part = text.split("APPENDIX A / LAMPIRAN A", 1)
    assert APPENDIX_A_POINTER in form_part
    assert background.strip() not in form_part
    assert background.strip() in appendix_part

    # Form Only has no appendix, so the form keeps the full text.
    only_bytes, only_report = fill_official_docx(
        OFFICIAL_PATHS["FORM-RMC-073"], "FORM-RMC-073", {**values, "include_full_appendix": "Form Only (Sections A–H)"}
    )
    assert only_report["appendix_appended"] is False
    only_text = _all_text(ET.fromstring(zipfile.ZipFile(io.BytesIO(only_bytes)).read("word/document.xml")))
    assert background.strip() in only_text and APPENDIX_A_POINTER not in only_text


def _section_e_paragraph_count(docx_bytes):
    root = ET.fromstring(zipfile.ZipFile(io.BytesIO(docx_bytes)).read("word/document.xml"))
    tc = next(tc for tc in root.iter(f"{W}tc") if "Research background including" in _all_text(tc))
    return len(tc.findall(f"{W}p"))


def test_section_e_text_takes_the_place_of_trailing_spacers():
    """Inserted Section E lines replace the cell's empty spacer paragraphs, so the cell keeps its blank height."""
    path = OFFICIAL_PATHS["FORM-RMC-073"]
    with open(path, "rb") as f:
        blank_paras = _section_e_paragraph_count(f.read())
    values = {"research_background": "One short background line.", "expected_results": "One short result line."}
    filled_bytes, _report = fill_official_docx(path, "FORM-RMC-073", values)
    # Two one-line inserts, two spacers removed: same paragraph count as the blank.
    assert _section_e_paragraph_count(filled_bytes) == blank_paras


def test_minor_change_form_asks_for_date_and_takes_an_e_signature():
    from src.form_generator import form_signature_keys

    path = OFFICIAL_PATHS["CFORM-UNI-006"]
    schema = get_form_template_schema({"doc_id": "CFORM-UNI-006", "title": "Minor Change", "file_path": path})
    fields = {f["key"]: f for sec in schema["sections"] for f in sec["fields"]}
    assert fields["sign_date"]["type"] == "date"
    assert fields["t1_r4_signature"]["signature"] is True
    assert form_signature_keys("CFORM-UNI-006", path) == {"t1_r4_signature"}
    # The date lands in the cell next to "Date", kept as typed (DD/MM/YYYY)
    filled, _report = fill_official_docx(path, "CFORM-UNI-006", {"sign_date": "21/12/2026"})
    assert "21/12/2026" in zipfile.ZipFile(io.BytesIO(filled)).read("word/document.xml").decode()
