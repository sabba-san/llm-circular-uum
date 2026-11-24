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
            "ic_no": "000101-02-1234",
            "bank_account": "02011020345678 (Bank Islam)",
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
    assert "000101-02-1234" in tbl10_txt
    assert "01/01/2000" in tbl10_txt
    assert "Telefon Bimbit/Handphone : 0123456789 Emel : abbas@soc.uum.my" in tbl10_txt
    assert "Inasis TM, 06010 UUM Sintok, Kedah" in tbl10_txt
    assert "Universiti Utara Malaysia" in _cell_text(tbls[11])
    assert "Python, SQL, NLP, Microsoft Word OpenXML" in _cell_text(tbls[13])
    assert "Dr. Ahmad Fauzi" in _cell_text(tbls[14])

    # 4. BORANG PENGISYTIHARAN KONFLIK KEPENTINGAN RA/GRA
    full_txt = _all_text(root)
    assert "Saya, Abbas Abu Dzarr No. Kad Pengenalan 000101-02-1234 dari (Pusat Pengajian/Pusat Tanggungjawab) SOC" in full_txt
    assert "bertajuk AI Agent Drive for University Governance" in full_txt
    assert "Nama GRA/RA: Abbas Abu Dzarr" in full_txt
    assert "Kod SO: S/O 21999" in full_txt
    assert "Tarikh: 24/11/2026" in full_txt

    # 5. BORANG MAKLUMAT AKAUN (INDIVIDU) (TBL #18) — preserves "(Untuk Tujuan Pembayaran)"
    tbl18_txt = _cell_text(tbls[18])
    assert "Abbas Abu Dzarr" in tbl18_txt
    assert "02011020345678" in tbl18_txt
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
            "bank_ic_no": "980505-02-5678",
            "bank_phone": "019-9876543",
            "bank_account_no": "162012345678",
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
    assert "162012345678" in txt_bank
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
    assert _inject_dotted_template_in_root(root, "Saya,", ["Ali Bin Abu", "990101-02-1111"])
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
    assert "990101-02-1111" in (t_nodes[0].text or "")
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
            '"ic_no": "900101-02-5555", '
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
