"""
Fill-in sheets: clean Word (.docx) copies of forms that have no usable Word layout.

Scanned PDFs, images and Excel forms have no Word tables, so the Word MCP filler cannot use them.
This module reads the form's text (OCR or text extraction), asks an LLM to list its sections and
fields, and writes a .docx with one `label | empty cell` table per section. The Word MCP inspector
then detects those cells, so the form gets the same fill / preview / download flow as other .docx forms.
"""

import io
import logging
import os
import re
import subprocess
import zipfile
import xml.etree.ElementTree as ET
from typing import Any

from src.ai_provider import AIProvider
from src.college_extractor import extract_document_chunks
from src.ingestion import _ocr_single_pdf_page
from src.tracker_sorter import extract_text_from_doc, extract_text_from_xlsx
from src.word_mcp import (
    W,
    W_NS,
    _make_appendix_para,
    _make_appendix_rpr,
    _make_bordered_table,
    build_dynamic_docx_schema_and_mapping,
)

logger = logging.getLogger("FormFillSheet")

MAX_TEXT_CHARS = 12000
MAX_PAGES = 10
LABEL_COL_DXA, VALUE_COL_DXA = 3400, 6000

FIELD_READER_PROMPT = """You turn the text of a printed university form (OCR, may contain errors) into a fill-in field list.
Reply with one JSON object only:
{"is_fillable_form": true|false,
 "looks_filled_in": true|false,
 "title": "form title as printed",
 "sections": [{"title": "section heading as printed, or \\"\\"",
               "fields": [{"label": "short label as printed",
                           "type": "text|date|number|long_text|signature|choice",
                           "options": ["only for choice"]}]}]}
Rules:
- is_fillable_form is false for guides, circulars, letters or notices that have nothing for a person to fill in.
- looks_filled_in is true when the text contains a specific person's details (a real name, IC/staff number,
  phone, address or amounts written into the blanks) rather than blank lines.
- Keep labels in the form's own language (Malay or English) and under 80 characters; fix obvious OCR typos only.
- One field per blank the person fills in, in printed order. Include signature, name and date lines.
- Skip office-use-only parts ("Untuk Kegunaan Pejabat") and instructions.
- Use "choice" with options for tick boxes such as Lulus/Tidak Lulus."""


def _pdf_full_text(abs_path: str) -> str:
    """Whole-page PDF text; search chunks are not used because they drop short lines like "Nama :"."""
    res = subprocess.run(["pdftotext", "-layout", "-l", str(MAX_PAGES), abs_path, "-"], capture_output=True, timeout=30)
    text = res.stdout.decode("utf-8", errors="ignore")
    if len(text.strip()) >= 100:
        return text
    info = subprocess.run(["pdfinfo", abs_path], capture_output=True, timeout=15).stdout.decode("utf-8", errors="ignore")
    m = re.search(r"Pages:\s+(\d+)", info)
    pages = min(int(m.group(1)) if m else 1, MAX_PAGES)
    # Scans: same per-page OCR (and cache) as search ingestion, so already-ingested forms need no new OCR.
    return "\n".join(_ocr_single_pdf_page(abs_path, p) for p in range(1, pages + 1))


def extract_form_text(abs_path: str) -> str:
    """Return the form's text from OCR or text extraction, capped for the LLM prompt."""
    ext = os.path.splitext(abs_path)[1].lower()
    if ext == ".pdf":
        text = _pdf_full_text(abs_path)
    elif ext == ".xlsx":
        text = extract_text_from_xlsx(abs_path)
    elif ext == ".xls":
        text = extract_text_from_doc(abs_path)
    else:
        text = "\n".join(c.get("text", "") for c in extract_document_chunks(abs_path, max_pages=10))
    return text[:MAX_TEXT_CHARS]


def read_form_fields(text: str, title: str, provider: AIProvider | None = None) -> dict[str, Any] | None:
    """Ask the LLM for the form's sections and fields; None if no model answered."""
    if not text.strip():
        return None
    return (provider or AIProvider()).complete_json(FIELD_READER_PROMPT, f"File name: {title}\n\nForm text:\n{text}")


def _cell(text: str, fill: str = "", bold: bool = False) -> tuple[str, str, bool, str]:
    return (text, fill, bold, "")


def build_fillsheet_docx(spec: dict[str, Any], source_name: str) -> bytes:
    """Build a minimal .docx with a title, a re-typed notice and one label/value table per section."""
    body = ET.Element(f"{W}body")
    body.append(_make_appendix_para(str(spec.get("title") or source_name), _make_appendix_rpr(size_half_pt="28", bold=True), align="center"))
    body.append(
        _make_appendix_para(
            f"Disediakan semula daripada borang rasmi “{source_name}” untuk diisi. Sila semak dengan borang asal. "
            "/ Re-typed from the official form for filling in; check against the original.",
            _make_appendix_rpr(size_half_pt="16", color_hex="6B7280"),
        )
    )
    # The spec is LLM output: skip any section or field that is not an object instead of crashing the batch.
    for section in [s for s in spec.get("sections") or [] if isinstance(s, dict)]:
        rows = []
        for field in [f for f in section.get("fields") or [] if isinstance(f, dict)]:
            label = str(field.get("label") or "").strip()[:90]
            if not label:
                continue
            options = [str(o) for o in field.get("options") or [] if str(o).strip()]
            # Tick boxes are ticked on paper, so the value cell is pre-printed and not detected as a typed field.
            value = "   ".join(f"☐ {o}" for o in options) if field.get("type") == "choice" and options else ""
            rows.append([_cell(label, "F1F5F9", True), _cell(value)])
        if not rows:
            continue
        if section.get("title"):
            body.append(_make_appendix_para(str(section["title"]), _make_appendix_rpr(size_half_pt="20", bold=True), space_before="200"))
        body.append(_make_bordered_table([], rows, [LABEL_COL_DXA, VALUE_COL_DXA]))
    sect = ET.SubElement(body, f"{W}sectPr")
    ET.SubElement(sect, f"{W}pgSz", {f"{W}w": "11906", f"{W}h": "16838"})
    ET.SubElement(sect, f"{W}pgMar", {f"{W}{k}": "1134" for k in ("top", "right", "bottom", "left")})

    ET.register_namespace("w", W_NS)
    document = ET.Element(f"{W}document")
    document.append(body)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            "</Types>",
        )
        z.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Target="word/document.xml" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"/>'
            "</Relationships>",
        )
        z.writestr("word/document.xml", ET.tostring(document, encoding="utf-8", xml_declaration=True))
    return buf.getvalue()


def generate_fillsheet(abs_source: str, abs_target: str, provider: AIProvider | None = None) -> tuple[str, int]:
    """Write a fill-in sheet for one form. Returns (outcome, field_count); only outcome "kept" writes a file."""
    spec = read_form_fields(extract_form_text(abs_source), os.path.basename(abs_source), provider)
    if spec is None:
        return "failed", 0
    if not spec.get("is_fillable_form"):
        return "not_a_form", 0
    if spec.get("looks_filled_in"):
        return "looks_filled_in", 0
    os.makedirs(os.path.dirname(abs_target), exist_ok=True)
    with open(abs_target, "wb") as f:
        f.write(build_fillsheet_docx(spec, os.path.basename(abs_source)))
    sections, _mapping = build_dynamic_docx_schema_and_mapping(abs_target)
    fields = sum(len(s["fields"]) for s in sections)
    if not fields:
        os.remove(abs_target)
        return "no_fields", 0
    return "kept", fields
