#!/usr/bin/env python3
"""
UI-Agnostic Checklist, Submission Steps & MS Word MCP Official (.docx) Form Filler for UUM Forms.

Design:
1. Checklist-first schemas (`steps` + `checklist`) for all UUM forms, with curated deep schemas
   for core RMC/Bendahari/HEA workflows and dynamic MS Word MCP fallback for other `.docx` forms.
2. Official-format filler (`fill_official_docx`) backed by `src/word_mcp.py`:
   - Preserves every logo, embedded font (`ArialNarrow-*.ttf`), header, footer, style, and
     `xmlns:*` / `mc:Ignorable` attribute byte-for-byte.
   - Fixes Page 1 vs Section A anchor collisions via `table_anchor` scoping.
   - Deep-fills multi-page UUM packages:
     * `FORM-RMC-060` (RMC 008): Page 1 Checklist + Bahagian A + Bahagian B CV + Embedded
       Borang Pengisytiharan Konflik Kepentingan RA/GRA + Embedded Borang Maklumat Akaun (Individu).
     * `FORM-RMC-073` (University Grant): Sections A–B, C(i–vi) incl. FOR/SOE boxes & Co-Researchers,
       D(i–ii) 3-Year Track Record & Publications, E(a–d) Research Proposal, F Votes 11000–35000 +
       Safe Budget Auto-Sum.
     * `FORM-BEN-036`: Standalone Borang Maklumat Akaun (Individu).
     * `FORM-RMC-069` (RaIIS) & `CFORM-UNI-006` (HEA Minor) + Dynamic MCP `.docx` filling.
3. Shared-field auto-propagation (`propagate_shared_form_values`) and Safe AI Auto-Fill
   (`autofill_form_fields`) with deterministic sensitive-ID guard.
"""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import tempfile
import zipfile
from typing import Any, Callable

import requests

from src.ai_provider import AIProvider, _strip_reasoning_tags
from src.docx_images import insert_signatures
from src.form_excel import EXCEL_CELLMAP_SUFFIX, excel_sections, excel_signature_keys, load_cellmap_spec
from src.form_overlay import OVERLAY_SUFFIX, load_overlay_spec, overlay_sections, signature_keys
from src.word_mcp import (
    W,
    W_NS,
    XML_NS,
    XML_SPACE_ATTR,
    WordMCPClient,
    WordMCPServer,
    append_proposal_appendix_to_docx,
    apply_mapping_specs,
    build_dynamic_docx_schema_and_mapping,
    clean_xml_text,
    compact_bank_account_individu_layout,
    keep_heading_rows_with_next,
    extract_docx_sections_preview,
    parse_docx_xml,
    parse_gantt_milestones,
    rebuild_docx_zip,
    serialize_docx_xml,
)

__all__ = [
    "W",
    "W_NS",
    "XML_NS",
    "XML_SPACE_ATTR",
    "OFFICIAL_DOCX_MAPPINGS",
    "sanitize_docx_filename",
    "is_official_docx_fillable",
    "get_form_template_schema",
    "extract_vote_subtotal",
    "compute_budget_total",
    "propagate_shared_form_values",
    "PLACEHOLDER_VALUE_RE",
    "find_placeholder_match",
    "validate_form_values",
    "build_complete_proposal_preview",
    "fill_official_docx",
    "autofill_form_fields",
    "extract_uploaded_document_text",
    "create_word_mcp_server",
    "create_word_mcp_client",
    "extract_docx_sections_preview",
]

logger = logging.getLogger("FormGenerator")

_SENSITIVE_KEY_RE = re.compile(
    r"(?:staff_id|ic_no|passport|matric|phone|handphone|tel|email|bank|account|akaun|so_code)",
    re.IGNORECASE,
)

_GRANT_VOTE_KEYS = (
    "vote_11000",
    "vote_21000",
    "vote_24000",
    "vote_27000",
    "vote_28000",
    "vote_29000",
    "vote_35000",
)

_GRANT_VOTE_LABELS: dict[str, str] = {
    "vote_11000": "Vote 11000 — Salary & Wages",
    "vote_21000": "Vote 21000 — Travelling & Transportation",
    "vote_24000": "Vote 24000 — Rental",
    "vote_27000": "Vote 27000 — Research Materials & Supplies",
    "vote_28000": "Vote 28000 — Maintenance & Minor Repair",
    "vote_29000": "Vote 29000 — Other Services (Publication / Training)",
    "vote_35000": "Vote 35000 — Accessories & Equipment",
}

_RM_AMOUNT_RE = re.compile(
    r"(?:RM|MYR)\s*([0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]{1,2})?|[0-9]+(?:\.[0-9]{1,2})?)",
    re.IGNORECASE,
)
_PLAIN_NUM_RE = re.compile(r"\b([0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]{1,2})?|[0-9]+(?:\.[0-9]{1,2})?)\b")


def sanitize_docx_filename(raw_name: str, suffix: str = "_filled.docx") -> str:
    """Sanitize an official form name or code into a safe ASCII .docx filename without slashes or spaces."""
    base = os.path.basename((raw_name or "UUM_Form").strip())
    stem, _ext = os.path.splitext(base)
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", stem)
    cleaned = re.sub(r"_+", "_", cleaned).strip("._-")
    if not cleaned:
        cleaned = "UUM_Form"
    cleaned = cleaned[:64]
    if not cleaned.lower().endswith(".docx"):
        cleaned = f"{cleaned}{suffix}"
    return cleaned


def _parse_money_token(token: str) -> float | None:
    try:
        val = float(token.replace(",", "").strip())
        return val if val >= 0 else None
    except ValueError:
        return None


def extract_vote_subtotal(text: str) -> float | None:
    """
    Safely extract ONLY the final/subtotal RM amount from a budget vote breakdown string.

    Avoids double-counting unit rates such as "RM 1,800 x 12 months = RM 21,600":
    1. If '=' is present, inspects only the text after the LAST '='.
    2. Otherwise takes the LAST explicit RM/MYR amount.
    3. Otherwise takes the LAST standalone numeric amount (ignoring 'Vote 11000' prefixes).
    """
    raw = (text or "").strip()
    if not raw:
        return None

    # Strip explicit vote code labels like "Vote 11000" / "Vot 29000"
    cleaned = re.sub(r"\b(?:vote|vot)\s*\d{5}\b", "", raw, flags=re.IGNORECASE).strip()
    if not cleaned:
        return None

    if "=" in cleaned:
        rhs = cleaned.rsplit("=", 1)[1].strip()
        rm_rhs = _RM_AMOUNT_RE.findall(rhs)
        if rm_rhs:
            return _parse_money_token(rm_rhs[-1])
        plain_rhs = _PLAIN_NUM_RE.findall(rhs)
        if plain_rhs:
            return _parse_money_token(plain_rhs[-1])

    rm_matches = _RM_AMOUNT_RE.findall(cleaned)
    if rm_matches:
        return _parse_money_token(rm_matches[-1])

    # Avoid parsing multiplication expressions without '=' as sum; only accept pure numbers or last number
    if re.search(r"[xX×*]", cleaned):
        return None

    plain_matches = _PLAIN_NUM_RE.findall(cleaned)
    if plain_matches:
        return _parse_money_token(plain_matches[-1])
    return None


def _money_in(text: str) -> float | None:
    found = _RM_AMOUNT_RE.findall(text) or _PLAIN_NUM_RE.findall(text)
    return _parse_money_token(found[-1]) if found else None


def _vote_arithmetic_ok(text: str) -> bool:
    """True when every `a x b x c = RM d` line multiplies out and a closing total equals the item lines."""
    item_totals: list[float] = []
    lines = [ln for ln in (text or "").splitlines() if "=" in ln]
    for idx, line in enumerate(lines):
        lhs, rhs = line.rsplit("=", 1)
        rhs_val = _money_in(rhs)
        if rhs_val is None:
            return False
        factors = re.split(r"\s+[xX×*]\s+|[×*]", lhs)
        if len(factors) > 1:
            # The item name ("Sensor kit x 2 x RM 1,500") carries no number; every other factor must.
            nums = [_money_in(re.sub(r"\b(?:vote|vot)\s*\d{5}\b", "", f, flags=re.IGNORECASE)) for f in factors]
            known = [n for n in nums if n is not None]
            if len(known) < 2 or None in nums[1:]:
                return False
            product = 1.0
            for num in known:
                product *= num
            if abs(product - rhs_val) > 0.01:
                return False
        is_total_line = idx == len(lines) - 1 and len(lines) > 1 and re.match(r"\s*(?:total|jumlah)\b", lhs, re.IGNORECASE)
        if is_total_line and abs(sum(item_totals) - rhs_val) > 0.01:
            return False
        item_totals.append(rhs_val)
    return True


def compute_budget_total(values: dict[str, str]) -> str:
    """Sum safe per-vote subtotals across Votes 11000–35000 and format as 'RM X,XXX.XX'."""
    total = 0.0
    found_any = False
    for key in _GRANT_VOTE_KEYS:
        sub = extract_vote_subtotal(str(values.get(key) or ""))
        if sub is not None and sub > 0:
            total += sub
            found_any = True
    if not found_any:
        return ""
    return f"RM {total:,.2f}"


# Shared mapping fragment for Borang Maklumat Akaun (Individu) (used in both RMC 008 Page 11 and FORM-BEN-036)
_BANK_ACCOUNT_INDIVIDU_MAPPINGS: list[dict[str, Any]] = [
    {
        "key": "bank_form_date",
        "mode": "body_para_append",
        "para_anchor": "Tarikh:",
        "match": "exact",
        "occurrence": 0,
    },
    {
        "key": "bank_holder_name",
        "table_anchor": "Nama Bank/Cawangan",
        "anchor": "Nama",
        "match": "exact",
        "occurrence": 0,
        "col_offset": 2,
        "mode": "replace_placeholder_para",
    },
    {
        "key": "bank_ic_no",
        "table_anchor": "Nama Bank/Cawangan",
        "anchor": "No. Kad Pengenalan",
        "col_offset": 2,
        "mode": "replace_placeholder_para",
    },
    {
        "key": "bank_phone",
        "table_anchor": "Nama Bank/Cawangan",
        "anchor": "No. Telefon",
        "col_offset": 2,
        "mode": "replace_placeholder_para",
    },
    {
        "key": "bank_account_no",
        "table_anchor": "Nama Bank/Cawangan",
        "anchor": "No. Akaun Bank",
        "col_offset": 2,
        "mode": "replace_placeholder_para",
        "keep_patterns": ["Untuk Tujuan Pembayaran"],
    },
    {
        "key": "bank_name_branch",
        "table_anchor": "Nama Bank/Cawangan",
        "anchor": "Nama Bank/Cawangan",
        "col_offset": 2,
        "mode": "replace_placeholder_para",
        "keep_patterns": ["Untuk Tujuan Pembayaran"],
    },
    {
        "key": "bank_address",
        "table_anchor": "Nama Bank/Cawangan",
        "anchor": "Alamat Bank",
        "col_offset": 2,
        "mode": "replace_placeholder_para",
    },
    {
        "key": "bank_holder_name",
        "table_anchor": "Nama Bank/Cawangan",
        "anchor": "Nama",
        "match": "exact",
        "occurrence": 1,
        "col_offset": 2,
        "mode": "replace",
    },
]


# Explicit cell & paragraph mappings verified against official UUM .docx files on disk.
OFFICIAL_DOCX_MAPPINGS: dict[str, list[dict[str, Any]]] = {
    "FORM-RMC-073": [
        {
            "key": "project_title",
            "anchor": "TITLE OF PROPOSED RESEARCH",
            "row_offset": 1,
            "col_offset": 0,
            "mode": "replace",
        },
        {
            "key": "leader_name",
            "anchor": "Name of Project Leader",
            "col_offset": 0,
            "mode": "append_para",
        },
        {
            "key": "staff_id",
            "anchor": "Staff ID/No.Per.",
            "col_offset": 0,
            "mode": "append_para",
        },
        {
            "key": "school",
            "anchor": "School/Pusat Pengajian",
            "col_offset": 0,
            "mode": "append_para",
            # Page 1 has room for 2 lines here; more pushes Fax/Email onto an extra page.
            "fit_lines": 2,
        },
        {
            "key": "ic_no",
            "anchor": "I/C No./No. Kad Pengenalan",
            "col_offset": 0,
            "mode": "append_para",
        },
        {
            "key": "employment_status",
            "mode": "tick_map",
            "options": {
                "Permanent / Tetap": {"anchor": "Permanent/Tetap", "col_offset": 1, "match": "exact"},
                "Contract / Kontrak": {"anchor": "Contract/Kontrak", "col_offset": 1, "match": "exact"},
            },
        },
        {
            "key": "retirement_date",
            "anchor": "Tarikh Jangka Pencen:",
            "col_offset": 0,
            "mode": "append_after_label",
            "para_match": "Tarikh Jangka Pencen:",
        },
        {
            "key": "contract_expiry_date",
            "anchor": "Tarikh tamat kontrak:",
            "col_offset": 0,
            "mode": "append_after_label",
            "para_match": "Tarikh tamat kontrak:",
        },
        {
            "key": "position",
            "mode": "tick_map",
            "options": {
                "Professor / Profesor": {"anchor": "Professor/Profesor", "col_offset": -1, "match": "exact"},
                "Associate Professor / Prof. Madya": {"anchor": "Associate. Prof./Prof. Madya", "col_offset": -1, "match": "exact"},
                "Senior Lecturer / Pensyarah Kanan": {"anchor": "Senior Lecturer/Pensyarah Kanan", "col_offset": -1, "match": "exact"},
                "Lecturer / Pensyarah": {"anchor": "Lecturer/Pensyarah", "col_offset": -1, "match": "exact"},
            },
        },
        {
            "key": "phone",
            "anchor": "Handphone No./Tel. Bimbit",
            "col_offset": 1,
            "occurrence": 0,
        },
        {
            "key": "office_phone",
            "anchor": "Office no./Tel. Pej.",
            "col_offset": 1,
            "occurrence": 0,
        },
        {
            "key": "fax",
            "anchor": "Fax/Faks",
            "col_offset": 1,
            "occurrence": 0,
        },
        {
            "key": "email",
            "anchor": "Email/E-mel",
            "col_offset": 1,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "research_category",
            "mode": "tick_map",
            "options": {
                "Science and Technology": {"anchor": "Science and Technology", "col_offset": -1, "match": "exact"},
                "Non-Science and Technology": {"anchor": "Non Science and Technology", "col_offset": -1, "match": "exact"},
            },
        },
        {
            "key": "niche_area",
            "mode": "tick_map",
            "options": {
                "Leadership and Institutional Building": {"anchor": "Leadership and Institutional Building", "col_offset": -1, "match": "exact"},
                "Law and Governance": {"anchor": "Law and Governance", "col_offset": -1, "match": "exact"},
                "Business Innovation and Entrepreneurship": {"anchor": "Business Innovation and Entrepreneurship", "col_offset": -1, "match": "exact"},
                "International Relations, Security and Regional Cooperation": {"anchor": "International Relations, Security and Regional Cooperation", "col_offset": -1, "match": "exact"},
                "Creative and Media Management": {"anchor": "Creative and Media Management", "col_offset": -1, "match": "exact"},
                "Smart Digital Opportunities": {"anchor": "Smart Digital Opportunities", "col_offset": -1, "match": "exact"},
                "Economic and Financial Analysis and Policy": {"anchor": "Economic and Financial Analysis and Policy", "col_offset": -1, "match": "exact"},
                "Community Development and Social-Cultural": {"anchor": "Community Development and Social-Cultural", "col_offset": -1, "match": "exact"},
            },
        },
        {
            "key": "for_code",
            "table_anchor": "e.g/cth",
            "anchor": "FOR",
            "match": "exact",
            "row_offset": 0,
            "col_offset": 3,
            "mode": "digit_boxes",
            "box_count": 7,
            "strip_prefix": "F",
        },
        {
            "key": "soe_code",
            "table_anchor": "e.g/cth",
            "anchor": "SOE",
            "match": "exact",
            "row_offset": 0,
            "col_offset": 3,
            "mode": "digit_boxes",
            "box_count": 7,
            "strip_prefix": "S",
        },
        {
            "key": "duration_months",
            "anchor": "Duration/Tempoh",
            "col_offset": 2,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "duration_from",
            "anchor": "From/Dari",
            "col_offset": 2,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "duration_to",
            "anchor": "To/Hingga",
            "col_offset": 2,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "target_journal",
            "anchor": "Proposed journal (Scopus/WOS)",
            "col_offset": 0,
            "mode": "append_para",
        },
        # Section C(vi) Other Researchers (5 rows)
        {
            "key": "co_researchers_rows",
            "anchor": "Other Researchers (Maximum of five researchers)",
            "row_offset": 2,
            "col_offset": 0,
            "mode": "table_rows_fill",
            "max_rows": 5,
            "auto_number_col": 1,
            "col_indices": [2, 3, 4],
            "tick_cols": [4],
            "keep_rows_together": True,
            "header_rows_above": 2,
        },
        # Section D(i) 3-Year Research Projects (7 rows)
        {
            "key": "grant_track_rows",
            "anchor": "Research projects that have been completed or ongoing",
            "row_offset": 2,
            "col_offset": 0,
            "mode": "table_rows_fill",
            "max_rows": 7,
            "auto_number_col": 1,
            "col_indices": [2, 3, 4, 5, 6, 7],
            "keep_rows_together": True,
            "header_rows_above": 2,
        },
        # Section D(ii) 3-Year Academic Publications (5 rows)
        {
            "key": "publication_rows",
            "anchor": "Please furnish information on academic publications",
            "row_offset": 2,
            "col_offset": 0,
            "mode": "table_rows_fill",
            "max_rows": 5,
            "auto_number_col": 1,
            "col_indices": [2, 3, 4],
            "keep_rows_together": True,
            "header_rows_above": 2,
        },
        # Section E Detailed Research Project (a, b, c, d)
        {
            "key": "research_background",
            "anchor": "Research background including",
            "col_offset": 0,
            "mode": "section_heading_insert",
            "heading_anchor": "Research background including",
        },
        {
            "key": "research_objectives",
            "anchor": "Research background including",
            "col_offset": 0,
            "mode": "section_heading_insert",
            "heading_anchor": "Objective (s) of the Research",
            "clear_until_anchor": "Research Methodology",
        },
        {
            "key": "research_methodology",
            "anchor": "Research background including",
            "col_offset": 0,
            "mode": "section_heading_insert",
            "heading_anchor": "Description of Methodology",
            "skip_bilingual": False,
        },
        {
            "key": "_flowchart_ref",
            "anchor": "Research background including",
            "col_offset": 0,
            "mode": "section_heading_insert",
            "heading_anchor": "Flow Chart of Research Activities",
            "skip_bilingual": False,
        },
        {
            "key": "_gantt_ref",
            "anchor": "Research background including",
            "col_offset": 0,
            "mode": "section_heading_insert",
            "heading_anchor": "Gantt Chart of Research Activities",
            "skip_bilingual": False,
        },
        {
            "key": "_milestones_inline",
            "anchor": "Research background including",
            "col_offset": 0,
            "mode": "section_heading_insert",
            "heading_anchor": "Milestones and Dates",
            "skip_bilingual": False,
        },
        {
            "key": "expected_results",
            "anchor": "Research background including",
            "col_offset": 0,
            "mode": "section_heading_insert",
            "heading_anchor": "Expected Results/Benefits",
        },
        # Section F Budget Details (Votes 11000–35000 + Total Amount)
        {
            "key": "vote_11000",
            "anchor": "Vote 11000",
            "col_offset": 1,
            "mode": "replace_placeholder_para",
        },
        {
            "key": "vote_21000",
            "anchor": "Vote 21000",
            "col_offset": 1,
            "mode": "replace_placeholder_para",
        },
        {
            "key": "vote_24000",
            "anchor": "Vote 24000",
            "col_offset": 1,
            "mode": "replace_placeholder_para",
        },
        {
            "key": "vote_27000",
            "anchor": "Vote 27000",
            "col_offset": 1,
            "mode": "replace_placeholder_para",
        },
        {
            "key": "vote_28000",
            "anchor": "Vote 28000",
            "col_offset": 1,
            "mode": "replace_placeholder_para",
        },
        {
            "key": "vote_29000",
            "anchor": "Vote 29000",
            "col_offset": 1,
            "mode": "replace_placeholder_para",
        },
        {
            "key": "vote_35000",
            "anchor": "Vote 35000",
            "col_offset": 1,
            "mode": "replace_placeholder_para",
        },
        {
            "key": "requested_budget",
            "anchor": "TOTAL AMOUNT",
            "col_offset": 1,
            "occurrence": 0,
        },
        # Section G Declaration by Project Leader (TBL #10 & #11)
        {
            "key": "declaration_accurate",
            "mode": "tick_map",
            "options": {
                "Yes — Tick (√) Accurate Information Declaration": {
                    "table_anchor": "All information stated here are accurate",
                    "anchor": "All information stated here are accurate",
                    "col_offset": -1,
                    "mark": "√",
                },
            },
        },
        {
            "key": "_other_grants_tick",
            "mode": "tick_map",
            "options": {
                "Yes": {
                    "table_anchor": "All information stated here are accurate",
                    "anchor": "Application of this research is also presented",
                    "col_offset": -1,
                    "mark": "√",
                },
            },
        },
        {
            "key": "other_grants_details",
            "table_anchor": "All information stated here are accurate",
            "anchor": "Application of this research is also presented",
            "row_offset": 1,
            "col_offset": 0,
            "mode": "replace",
        },
        {
            "key": "declaration_date",
            "table_anchor": "Project Leader",
            "anchor": "Date/Tarikh",
            "col_offset": 0,
            "mode": "replace_placeholder_para",
            "keep_patterns": ["Date/Tarikh"],
        },
    ],
    "FORM-RMC-060": [
        # Page 1 & Page 2 RA/GRA New vs Extension Tick Boxes
        {
            "key": "appointment_category",
            "mode": "tick_map",
            "options": {
                "RA - Lantikan Baru / New Appointment": [
                    {"table_index": 1, "anchor": "Lantikan Baru", "occurrence": 0, "col_offset": -1, "mark": "✔"},
                    {"table_index": 6, "anchor": "Lantikan Baru", "occurrence": 0, "col_offset": -1, "mark": "✔"},
                ],
                "GRA - Lantikan Baru / New Appointment": [
                    {"table_index": 1, "anchor": "Lantikan Baru", "occurrence": 1, "col_offset": -1, "mark": "✔"},
                    {"table_index": 6, "anchor": "Lantikan Baru", "occurrence": 1, "col_offset": -1, "mark": "✔"},
                ],
                "RA - Pelanjutan / Extension": [
                    {"table_index": 3, "anchor": "Pelanjutan", "occurrence": 0, "col_offset": -1, "mark": "✔"},
                    {"table_index": 6, "anchor": "Pelanjutan", "occurrence": 0, "col_offset": -1, "mark": "✔"},
                ],
                "GRA - Pelanjutan / Extension": [
                    {"table_index": 3, "anchor": "Pelanjutan", "occurrence": 1, "col_offset": -1, "mark": "✔"},
                    {"table_index": 6, "anchor": "Pelanjutan", "occurrence": 1, "col_offset": -1, "mark": "✔"},
                ],
            },
        },
        # Page 1 Senarai Semak Applicant Ticks (PEMOHON ✔ column)
        {
            "key": "checklist_ticks",
            "mode": "multi_tick",
            "items": [
                {"tag": "ic", "table_index": 2, "anchor": "Salinan Kad Pengenalan", "col_offset": 1, "mark": "✔"},
                {"tag": "cert", "table_index": 2, "anchor": "Sijil Kelayakan Tertinggi", "col_offset": 1, "mark": "✔"},
                {"tag": "offer", "table_index": 2, "anchor": "Surat Tawaran Pengajian", "col_offset": 1, "mark": "✔"},
                {"tag": "bank", "table_index": 2, "anchor": "Borang Maklumat Akaun Bank", "col_offset": 1, "mark": "✔"},
                {"tag": "coi", "table_index": 2, "anchor": "Borang Pengisytiharan Konflik", "col_offset": 1, "mark": "✔"},
                {"tag": "sponsor", "table_index": 2, "anchor": "Surat tawaran tajaan", "col_offset": 1, "mark": "✔"},
                {"tag": "other", "table_index": 2, "anchor": "Dokumen Sokongan Lain", "col_offset": 1, "mark": "✔"},
                {"tag": "prev_letter", "table_index": 4, "anchor": "Salinan Surat Lantikan", "col_offset": 1, "mark": "✔"},
            ],
        },
        # BAHAGIAN A — strictly scoped to `table_anchor: "BAHAGIAN A"` so Page 1 Checklist is never touched
        {
            "key": "pi_name",
            "table_anchor": "BAHAGIAN A",
            "anchor": "Ketua Penyelidik Principal Investigator (PI)",
            "col_offset": 1,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "staff_id",
            "table_anchor": "BAHAGIAN A",
            "anchor": "No staf:",
            "col_offset": 0,
            "occurrence": 0,
            "mode": "append_after_label",
            "para_match": "No staf:",
        },
        {
            "key": "pi_email",
            "table_anchor": "BAHAGIAN A",
            "anchor": "Emel Ketua Penyelidik:",
            "col_offset": 0,
            "occurrence": 0,
            "mode": "append_after_label",
            "para_match": "Emel Ketua Penyelidik:",
        },
        {
            "key": "project_title",
            "table_anchor": "BAHAGIAN A",
            "anchor": "Tajuk Projek",
            "col_offset": 1,
            "occurrence": 0,
        },
        {
            "key": "so_code",
            "table_anchor": "BAHAGIAN A",
            "anchor": "Kod S/O",
            "col_offset": 1,
            "occurrence": 0,
        },
        {
            "key": "grant_type",
            "table_anchor": "BAHAGIAN A",
            "anchor": "Jenis Geran",
            "col_offset": 1,
            "occurrence": 0,
        },
        {
            "key": "candidate_name",
            "table_anchor": "BAHAGIAN A",
            "anchor": "Nama RA/GRA",
            "col_offset": 1,
            "occurrence": 0,
        },
        {
            "key": "phone",
            "table_anchor": "BAHAGIAN A",
            "anchor": "No telefon:",
            "col_offset": 0,
            "occurrence": 0,
            "mode": "append_after_label",
            "para_match": "No telefon:",
        },
        {
            "key": "email",
            "table_anchor": "BAHAGIAN A",
            "anchor": "No telefon:",
            "col_offset": 0,
            "occurrence": 0,
            "mode": "append_after_label",
            "para_match": "Emel:",
        },
        {
            "key": "school",
            "table_anchor": "BAHAGIAN A",
            "anchor": "Pusat Pengajian",
            "col_offset": 1,
            "occurrence": 0,
        },
        {
            "key": "ic_no",
            "table_anchor": "BAHAGIAN A",
            "anchor": "No IC:",
            "col_offset": 0,
            "occurrence": 0,
            "mode": "append_after_label",
            "para_match": "No IC:",
        },
        {
            "key": "bank_account",
            "table_anchor": "BAHAGIAN A",
            "anchor": "No akaun&bank:",
            "col_offset": 0,
            "occurrence": 0,
            "mode": "append_after_label",
            "para_match": "No akaun&bank:",
        },
        {
            "key": "qualification",
            "table_anchor": "BAHAGIAN A",
            "anchor": "Sijil Kelayakan Tertinggi",
            "col_offset": 1,
            "occurrence": 0,
        },
        # Row 8: Inline Dari <from> hingga <to> (New Appointment vs Extension)
        {
            "key": "appointment_period_new",
            "table_anchor": "BAHAGIAN A",
            "anchor": "Tempoh Pelantikan",
            "col_offset": 1,
            "mode": "inline_composite",
            "keys": ["appointment_from", "appointment_to"],
            "para_match": "Dari",
            "para_occurrence": 0,
            "when_key": "appointment_category",
            "when_not_contains": "pelanjutan",
            "template": "Dari  {appointment_from}   hingga  {appointment_to}",
        },
        {
            "key": "appointment_period_ext",
            "table_anchor": "BAHAGIAN A",
            "anchor": "Tempoh Pelantikan",
            "col_offset": 1,
            "mode": "inline_composite",
            "keys": ["appointment_from", "appointment_to"],
            "para_match": "Dari",
            "para_occurrence": 1,
            "when_key": "appointment_category",
            "when_contains": "pelanjutan",
            "template": "Dari  {appointment_from}   hingga  {appointment_to}",
        },
        # Row 9: Inline RM <amount> sehari/sebulan
        {
            "key": "_allowance_inline",
            "table_anchor": "BAHAGIAN A",
            "anchor": "Bayaran adalah sebanyak",
            "col_offset": 1,
            "mode": "inline_fill_between",
            "para_match": "sehari/sebulan",
            "template": "{value}",
        },
        # BAHAGIAN B — CURRICULUM VITAE (Nested tables TBL #10–#14)
        {
            "key": "cv_name",
            "table_anchor": "BUTIRAN DIRI PEMOHON",
            "anchor": "Nama (Huruf Besar)",
            "col_offset": 0,
            "mode": "append_para",
            "uppercase": True,
        },
        {
            "key": "cv_ic_no",
            "table_anchor": "BUTIRAN DIRI PEMOHON",
            "anchor": "No. Kad Pengenalan/No. Passport",
            "col_offset": 0,
            "mode": "append_para",
        },
        {
            "key": "cv_dob",
            "table_anchor": "BUTIRAN DIRI PEMOHON",
            "anchor": "Tarikh Lahir",
            "col_offset": 0,
            "mode": "append_para",
        },
        {
            "key": "cv_age",
            "table_anchor": "BUTIRAN DIRI PEMOHON",
            "anchor": "Umur",
            "col_offset": 0,
            "mode": "append_para",
        },
        {
            "key": "cv_gender",
            "table_anchor": "BUTIRAN DIRI PEMOHON",
            "anchor": "Jantina",
            "col_offset": 0,
            "mode": "append_para",
        },
        {
            "key": "cv_ethnicity",
            "table_anchor": "BUTIRAN DIRI PEMOHON",
            # Plain "Bangsa" also matches "Antarabangsa" in the COI page's cell.
            "anchor": "Bangsa Ethnicity",
            "col_offset": 0,
            "mode": "append_para",
        },
        {
            "key": "cv_marital_status",
            "table_anchor": "BUTIRAN DIRI PEMOHON",
            "anchor": "Taraf Perkahwinan",
            "col_offset": 0,
            "mode": "append_para",
        },
        {
            "key": "cv_place_of_birth",
            "table_anchor": "BUTIRAN DIRI PEMOHON",
            "anchor": "Tempat Lahir",
            "col_offset": 0,
            "mode": "append_para",
        },
        {
            "key": "cv_nationality",
            "table_anchor": "BUTIRAN DIRI PEMOHON",
            "anchor": "Kewarganegaraan",
            "col_offset": 0,
            "mode": "append_para",
        },
        {
            "key": "cv_contact_inline",
            "table_anchor": "BUTIRAN DIRI PEMOHON",
            "anchor": "Telefon Bimbit/Handphone",
            "col_offset": 0,
            "mode": "inline_composite",
            "keys": ["cv_phone", "cv_email"],
            "para_match": "Telefon Bimbit",
            "template": "Telefon Bimbit/Handphone : {cv_phone}     Emel : {cv_email}",
        },
        {
            "key": "cv_spouse_name",
            "table_anchor": "BUTIRAN DIRI PEMOHON",
            "anchor": "Nama Suami/Isteri",
            "col_offset": 0,
            "mode": "append_para",
        },
        {
            "key": "cv_spouse_occupation",
            "table_anchor": "BUTIRAN DIRI PEMOHON",
            "anchor": "Pekerjaan & Majikan Suami/Isteri",
            "col_offset": 0,
            "mode": "append_para",
        },
        {
            "key": "cv_children_count",
            "table_anchor": "BUTIRAN DIRI PEMOHON",
            "anchor": "Bil. Anak/Tanggungan",
            "col_offset": 0,
            "mode": "append_para",
        },
        {
            "key": "cv_address",
            "table_anchor": "BUTIRAN DIRI PEMOHON",
            "anchor": "Alamat Surat Menyurat",
            "col_offset": 0,
            "mode": "append_para",
        },
        {
            "key": "cv_education_rows",
            "table_anchor": "LATAR PENDIDIKAN",
            "anchor": "Mulai",
            "row_offset": 1,
            "col_offset": 0,
            "mode": "table_rows_fill",
            "max_rows": 1,
            "col_indices": [0, 1, 2, 3, 4],
        },
        {
            "key": "cv_present_employment",
            "table_anchor": "LATAR PENDIDIKAN",
            "anchor": "PEKERJAAN SEKARANG",
            "row_offset": 2,
            "col_offset": 0,
            "mode": "table_rows_fill",
            "max_rows": 1,
            "col_indices": [0, 1, 2, 3],
        },
        {
            "key": "cv_previous_employment",
            "table_anchor": "LATAR PENDIDIKAN",
            "anchor": "PEKERJAAN DAHULU",
            "row_offset": 2,
            "col_offset": 0,
            "mode": "table_rows_fill",
            "max_rows": 1,
            "col_indices": [0, 1, 2, 3],
        },
        {
            "key": "cv_courses",
            "table_anchor": "MAKLUMAT KURSUS",
            "anchor": "Nama Kursus",
            "row_offset": 1,
            "col_offset": 0,
            "mode": "table_rows_fill",
            "max_rows": 1,
            "col_indices": [0, 1, 2],
        },
        {
            "key": "cv_skills",
            "table_anchor": "Kemahiran Komputer",
            "anchor": "Kemahiran Komputer",
            "row_offset": 1,
            "col_offset": 0,
            "mode": "replace",
        },
        {
            "key": "cv_referee_1",
            "table_anchor": "PENYOKONG (2 orang)",
            "anchor": "1.",
            "row_offset": 0,
            "col_offset": 0,
            "mode": "table_rows_fill",
            "max_rows": 1,
            "col_indices": [1, 2, 3],
        },
        {
            "key": "cv_referee_2",
            "table_anchor": "PENYOKONG (2 orang)",
            "anchor": "2.",
            "row_offset": 0,
            "col_offset": 0,
            "mode": "table_rows_fill",
            "max_rows": 1,
            "col_indices": [1, 2, 3],
        },
        # BORANG PENGISYTIHARAN KONFLIK KEPENTINGAN RA/GRA (Embedded inside RMC 008)
        {
            "key": "coi_declaration_body",
            "mode": "dotted_template_fill",
            "para_anchor": "Saya,",
            "slot_keys": ["coi_name", "coi_ic_no", "coi_school", "coi_grant_provider", "coi_project_title"],
        },
        {
            "key": "coi_name_line",
            "mode": "dotted_template_fill",
            "para_anchor": "Nama GRA/RA:",
            "slot_keys": ["coi_name"],
        },
        {
            "key": "coi_so_line",
            "mode": "dotted_template_fill",
            "para_anchor": "Kod SO:",
            "slot_keys": ["coi_so_code"],
        },
        {
            "key": "coi_ic_line",
            "mode": "dotted_template_fill",
            "para_anchor": "No. Kad Pengenalan:",
            "slot_keys": ["coi_ic_no"],
        },
        {
            "key": "coi_school_line",
            "mode": "dotted_template_fill",
            "para_anchor": "Pusat Pengajian:",
            "slot_keys": ["coi_school"],
        },
        {
            "key": "coi_date_line",
            "mode": "dotted_template_fill",
            "para_anchor": "Tarikh: ..",
            "slot_keys": ["declaration_date"],
        },
        # BORANG MAKLUMAT AKAUN (INDIVIDU) (Embedded Page 11 of RMC 008)
        *_BANK_ACCOUNT_INDIVIDU_MAPPINGS,
    ],
    "FORM-BEN-036": [
        *_BANK_ACCOUNT_INDIVIDU_MAPPINGS,
    ],
    "FORM-RMC-069": [
        {
            "key": "pi_name",
            "anchor": "Nama Penyelidik",
            "col_offset": 1,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "staff_id",
            "anchor": "No. Pekerja",
            "col_offset": 1,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "phone",
            "anchor": "No. Telefon Bimbit",
            "col_offset": 1,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "email",
            "anchor": "E-mel",
            "col_offset": 1,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "project_title",
            "anchor": "Tajuk Penyelidikan",
            "col_offset": 1,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "research_type",
            "mode": "tick_map",
            "options": {
                "Fundamental": {"anchor": "Fundamental", "col_offset": -1, "match": "exact"},
                "Applied": {"anchor": "Applied", "col_offset": -1, "match": "exact"},
            },
        },
        {
            "key": "grant_scheme",
            "anchor": "Geran",
            "col_offset": 1,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "approved_amount",
            "anchor": "Jumlah Peruntukan (RM)",
            "col_offset": 1,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "duration_months",
            "anchor": "Tempoh (Bulan)",
            "col_offset": 1,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "start_date",
            "anchor": "Tarikh Mula",
            "col_offset": 1,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "end_date",
            "anchor": "Tarikh Jangka Tamat",
            "col_offset": 1,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "research_category",
            "mode": "tick_map",
            "options": {
                "S&T": {"anchor": "S&T", "col_offset": -1, "occurrence": 0, "match": "exact"},
                "Non S&T": {"anchor": "Non S&T", "col_offset": -1, "occurrence": 0, "match": "exact"},
            },
        },
        {
            "key": "niche_area",
            "mode": "tick_map",
            "options": {
                "Leadership & Institutional Building": {"anchor": "Leadership & Institutional Building", "col_offset": 1, "match": "exact"},
                "Creative & Media Management": {"anchor": "Creative & Media Management", "col_offset": 1, "match": "exact"},
                "Law & Governance": {"anchor": "Law & Governance", "col_offset": 1, "match": "exact"},
                "Smart Digital Opportunities": {"anchor": "Smart Digital Opportunities", "col_offset": 1, "match": "exact"},
                "Business Innovation & Entrepreneurship": {"anchor": "Business Innovation & Entrepreneurship", "col_offset": 1, "match": "exact"},
                "Economic & Financial Analysis and Policy": {"anchor": "Economic & Financial Analysis and Policy", "col_offset": 1, "match": "exact"},
                "International Relations, Security & Regional Cooperation": {"anchor": "International Relations, Security & Regional Cooperation", "col_offset": 1, "match": "exact"},
                "Community Development & Socio-Cultural": {"anchor": "Community Development & Socio-Cultural", "col_offset": 1, "match": "exact"},
            },
        },
    ],
    "CFORM-UNI-006": [
        {
            "key": "student_name",
            "anchor": "Name",
            "col_offset": 1,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "phone",
            "anchor": "Phone No",
            "col_offset": 1,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "matric_no",
            "anchor": "Matric No",
            "col_offset": 1,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "email",
            "anchor": "e-mail",
            "col_offset": 1,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "school",
            "anchor": "School",
            "col_offset": 1,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "intake_session",
            "anchor": "Intake session",
            "col_offset": 1,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "current_minor",
            "anchor": "Current Minor",
            "col_offset": 1,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "target_minor",
            "anchor": "New Minor",
            "col_offset": 1,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "reason",
            "anchor": "Reason of exchange",
            "col_offset": 1,
            "occurrence": 0,
            "match": "exact",
        },
        {
            "key": "sign_date",
            "anchor": "Date",
            "col_offset": 1,
            "occurrence": 0,
            "match": "exact",
        },
    ],
}


def is_official_docx_fillable(doc_id: str, file_path: str = "") -> bool:
    """Return True for curated mapped .docx forms, dynamic .docx forms, overlays, and Excel cellmaps."""
    did = (doc_id or "").strip().upper()
    fillable_file = file_path.lower().endswith((".docx", OVERLAY_SUFFIX, EXCEL_CELLMAP_SUFFIX))
    if did in OFFICIAL_DOCX_MAPPINGS:
        return not file_path or fillable_file
    return bool(file_path) and fillable_file


def form_signature_keys(doc_id: str, abs_path: str) -> set[str]:
    """Signature field keys a user may attach an e-signature image to."""
    if abs_path.lower().endswith(OVERLAY_SUFFIX):
        return signature_keys(overlay_sections(load_overlay_spec(abs_path)))
    if abs_path.lower().endswith(EXCEL_CELLMAP_SUFFIX):
        return excel_signature_keys(load_cellmap_spec(abs_path))
    if (doc_id or "").strip().upper() in OFFICIAL_DOCX_MAPPINGS:
        # Curated forms take an e-signature only where their schema asks for one and the Word table has that cell.
        curated = _curated_schemas().get(_match_curated_key(doc_id, "", "") or "")
        if not curated:
            return set()
        _sections, mapping = build_dynamic_docx_schema_and_mapping(abs_path)
        return signature_keys(curated["sections"]) & {m["key"] for m in mapping}
    sections, _mapping = build_dynamic_docx_schema_and_mapping(abs_path)
    return signature_keys(sections)


def add_word_signatures(docx_bytes: bytes, abs_path: str, signatures: dict[str, bytes]) -> bytes:
    """Insert validated signature PNGs into the dynamic-mapped cells of a filled Word form."""
    if not signatures:
        return docx_bytes
    _sections, mapping = build_dynamic_docx_schema_and_mapping(abs_path)
    return insert_signatures(docx_bytes, mapping, signatures)


def _curated_schemas() -> dict[str, dict[str, Any]]:
    """Return curated steps, checklists, and official-aligned multi-section fields for core UUM forms."""
    return {
        "grant_gu": {
            "form_code": "RMC-APP-GU",
            "subtitle": "Research and Innovation Management Centre (RMC) • University Grant Application",
            "steps": [
                "Enter Project Leader Staff ID (No.Per.) in Section B for instant 1-step autofill, or paste/upload notes for Quick Auto-Fill.",
                "Complete Sections A–G (including Research Proposal, Flow Chart, Milestone Gantt Chart & Vot codes 11000–35000).",
                "Click Preview Complete Proposal to inspect the unified document, then download one complete .docx (Form A–H + Enclosed Appendix A).",
                "Obtain Dean of School / Director of CoE / Head of Department endorsement and submit the single complete proposal package to RMC.",
            ],
            "budget_ceiling": {
                "max_rm": None,
                "min_rm": 5000.0,
                "min_ref": {"source_code": "CIRC-RMC-165", "section": "§5.1", "page": 3},
                "vot_caps": {
                    "21000": {"ratio": 0.40, "source_code": "CIRC-RMC-165", "section": "§7.2(f)", "page": 3},
                    "35000": {"ratio": 0.40, "source_code": "CIRC-RMC-165", "section": "§7.7", "page": 4},
                },
            },
            "checklist": [
                "Completed official University Grant Application Form (Borang Permohonan Geran Universiti — Sections A–G)",
                "Enclosed Appendix A: Full Research Proposal, Flow Chart & Milestone Gantt Chart (auto-combined into the single .docx)",
                "Detailed Budget Breakdown by Vot — Vot 11000, 21000, 24000, 27000, 28000, 29000, 35000 (auto-summed)",
                "3-Year Track Record of Grants & Indexed Publications (auto-retrieved by Staff ID from UUM Experts)",
                "Dean / Director of CoE Endorsement & Official Stamp (Sokongan Dekan / Pengarah — Section H)",
            ],
            "checklist_meta": [
                {"index": 0, "mode": "computed", "rule": "sections_a_to_g"},
                {"index": 1, "mode": "computed", "rule": "appendix_a"},
                {"index": 2, "mode": "computed", "rule": "budget_rules"},
                {"index": 3, "mode": "computed", "rule": "section_d"},
                {"index": 4, "mode": "manual", "after_download": True, "tag": "After download — signature & stamp"},
            ],
            "sections": [
                {
                    "title": "Section A & B: Project Title & Researcher Details",
                    "fields": [
                        {"key": "project_title", "label": "Title of Proposed Research / Tajuk Penyelidikan", "type": "textarea", "placeholder": "e.g., AI-Driven Document Intelligence for University Governance", "required": True},
                        {"key": "leader_name", "label": "Name of Project Leader / Nama Ketua Projek", "type": "text", "placeholder": "Auto-filled from UUM Experts above, or type full name", "expert_lookup": "grant_leader", "required": True},
                        {"key": "staff_id", "label": "Staff ID / No.Per.", "type": "text", "placeholder": "Auto-filled (or type Staff ID & press Enter)", "sensitive": True, "required": True},
                        {"key": "school", "label": "School / Pusat Pengajian", "type": "text", "placeholder": "e.g., School of Computing (SOC), UUM CAS", "required": True},
                        {"key": "ic_no", "label": "I/C No. / No. Kad Pengenalan", "type": "text", "placeholder": "Leave blank to fill in Word", "sensitive": True, "required": True},
                        {"key": "employment_status", "label": "Status / Taraf Perkhidmatan", "type": "select", "options": ["", "Permanent / Tetap", "Contract / Kontrak"], "required": True},
                        {"key": "retirement_date", "label": "Expected Retirement Date / Tarikh Jangka Pencen", "type": "date", "placeholder": "Required if Permanent", "required_if": {"key": "employment_status", "in": ["Permanent / Tetap"]}, "conditional_group": {"id": "employment_date", "label": "Retirement / contract date", "jump_key": "employment_status"}},
                        {"key": "contract_expiry_date", "label": "Contract Expiry Date / Tarikh Tamat Kontrak", "type": "date", "placeholder": "Required if Contract", "required_if": {"key": "employment_status", "in": ["Contract / Kontrak"]}, "conditional_group": {"id": "employment_date", "label": "Retirement / contract date", "jump_key": "employment_status"}},
                        {"key": "position", "label": "Position / Jawatan", "type": "select", "options": ["", "Professor / Profesor", "Associate Professor / Prof. Madya", "Senior Lecturer / Pensyarah Kanan", "Lecturer / Pensyarah"], "required": True},
                        {"key": "phone", "label": "Handphone No. / Tel. Bimbit", "type": "text", "placeholder": "01X-XXXXXXX", "sensitive": True, "required": True},
                        {"key": "office_phone", "label": "Office No. / Tel. Pej.", "type": "text", "placeholder": "04-928XXXX", "sensitive": True},
                        {"key": "fax", "label": "Fax / Faks", "type": "text", "placeholder": "e.g., 04-9285067", "optional_tag": True},
                        {"key": "email", "label": "Email / E-mel", "type": "text", "placeholder": "name@uum.edu.my", "sensitive": True, "required": True},
                    ],
                },
                {
                    "title": "Section C: Research Info, FOR/SOE Codes & Co-Researchers",
                    "fields": [
                        {"key": "research_category", "label": "Research Category / Kategori Penyelidikan", "type": "select", "options": ["", "Science and Technology", "Non-Science and Technology"], "required": True},
                        {"key": "niche_area", "label": "Niche Area / Bidang Tujahan", "type": "select", "options": ["", "Smart Digital Opportunities", "Business Innovation and Entrepreneurship", "Economic and Financial Analysis and Policy", "Leadership and Institutional Building", "Law and Governance", "International Relations, Security and Regional Cooperation", "Creative and Media Management", "Community Development and Social-Cultural"], "required": True},
                        {"key": "for_code", "label": "FOR Code (7 digits, e.g., F1020104)", "type": "text", "placeholder": "e.g., F1020104", "required": True},
                        {"key": "soe_code", "label": "SOE / SEO Code (7 digits, e.g., S2010200)", "type": "text", "placeholder": "e.g., S2010200", "required": True},
                        {"key": "duration_months", "label": "Duration (Max 12 Months) / Tempoh", "type": "text", "placeholder": "e.g., 12 Months", "required": True},
                        {"key": "duration_from", "label": "From / Dari", "type": "text", "placeholder": "e.g., 01/01/2027", "required": True},
                        {"key": "duration_to", "label": "To / Hingga", "type": "text", "placeholder": "e.g., 31/12/2027", "required": True},
                        {"key": "target_journal", "label": "Proposed Scopus / WoS Journal", "type": "text", "placeholder": "Target indexed journal title"},
                        {"key": "co_researchers_rows", "label": "C(vi) Other Researchers (Max 5 — Retrieve Name & Staff ID from UUM Experts)", "type": "textarea", "widget": "co_researchers_picker", "max_rows": 5, "placeholder": "Dr. Ali Ahmad | 4120 | Yes\nDr. Siti Nur | 4892 | No"},
                    ],
                },
                {
                    "title": "Section D: 3-Year Track Record (Grants & Publications)",
                    "hint": "Auto-retrieved when you select the Project Leader from UUM Experts above (last 3 years). Verify Grant End Date & Status before downloading.",
                    "expert_track_record": True,
                    "fields": [
                        {"key": "grant_track_rows", "label": "D(i) Research Projects (1 per line: Title | Grant | Role | Start | End | Status)", "type": "textarea", "placeholder": "Smart Campus NLP | FRGS | Ketua | 2024 | 2026 | Completed (or type Tiada / None)", "required": True},
                        {"key": "publication_rows", "label": "D(ii) Academic Publications (1 per line: Title | Journal/Book | Year)", "type": "textarea", "placeholder": "Bilingual RAG for Universities | IEEE Access | 2025 (or type Tiada / None)", "required": True},
                    ],
                },
                {
                    "title": "Section E: Detailed Research Project Proposal, Flow & Gantt Chart",
                    "hint": "All sections below populate Section E in the official form AND auto-compile into Enclosed Appendix A (Kertas Cadangan & Gantt Table) inside the same .docx.",
                    "fields": [
                        {"key": "proposal_executive_summary", "label": "Executive Summary / Ringkasan Eksekutif (Appendix A)", "type": "textarea", "placeholder": "Concise 1-paragraph overview of the proposed research, novelty, and expected impact"},
                        {"key": "research_background", "label": "E(a) Research Background, Hypothesis / Questions & Literature Review", "type": "textarea", "placeholder": "Summarize research gap, problem statement, hypothesis, and key literature", "required": True},
                        {"key": "research_objectives", "label": "E(b) Objective(s) of the Research", "type": "textarea", "placeholder": "i) To design...\nii) To develop...\niii) To evaluate...", "required": True},
                        {"key": "research_methodology", "label": "E(c) Research Methodology / Description of Methodology", "type": "textarea", "placeholder": "Describe research design, dataset/instruments, experimental evaluation, and validation metrics", "required": True},
                        {"key": "proposal_flowchart", "label": "E(c) Flow Chart of Research Activities (1 stage per line — Appendix A)", "type": "textarea", "placeholder": "Stage 1: Problem Formulation & Systematic Literature Review\nStage 2: Data Collection & Pre-processing\nStage 3: Prototype Architecture & Model Development\nStage 4: Experimental Evaluation, Journal Submission & Final Report", "required": True},
                        {"key": "gantt_milestones_rows", "label": "E(c) Milestone & Gantt Chart (1 per line: Activity | Deliverable | Q1-Q4 or M1-M12)", "type": "textarea", "placeholder": "Literature Review & Ethics Clearance | Review Matrix & Approved Protocol | Q1\nData Collection & System Design | Curated Dataset & Architecture Spec | Q1, Q2\nImplementation & Experiments | Working Prototype & Benchmark Results | Q2, Q3\nValidation, Scopus Manuscript & Closeout | Submitted Paper & Final Report | Q4", "required": True},
                        {"key": "expected_results", "label": "E(d) Expected Results / Benefits, Publications & PG Students", "type": "textarea", "placeholder": "Novel framework/findings, 2 Scopus/WoS articles, potential applications, and 1 MSc/PhD student", "required": True},
                        {"key": "proposal_references", "label": "Key Academic References / Rujukan Utama (Appendix A)", "type": "textarea", "placeholder": "[1] Author (2025). Title. Journal, Vol(Issue), pp.\n[2] Author (2024). Title. Conference Proceedings."},
                    ],
                },
                {
                    "title": "Section F: Detailed Budget Breakdown by Vot (Auto-Sums Total)",
                    "hint": "Include breakdown & final subtotal per Vot (e.g., '1 GRA x RM 1,800 x 12 months = RM 21,600.00'). Total auto-sums below (min. RM 5,000.00 per CIRC-RMC-165 §5.1).",
                    "fields": [
                        {"key": "vote_11000", "label": "Vote 11000 — Salary & Wages / Upah dan Elaun", "type": "textarea", "placeholder": "e.g., 1 GRA x RM 1,500 x 10 months = RM 15,000.00"},
                        {"key": "vote_21000", "label": "Vote 21000 — Travelling & Transportation / Perjalanan", "type": "textarea", "placeholder": "e.g., Fieldwork travel & accommodation = RM 1,500.00"},
                        {"key": "vote_24000", "label": "Vote 24000 — Rental / Sewaan", "type": "textarea", "placeholder": "e.g., Cloud GPU server rental = RM 1,000.00"},
                        {"key": "vote_27000", "label": "Vote 27000 — Research Materials & Supplies / Bekalan", "type": "textarea", "placeholder": "e.g., Stationery, storage media & datasets = RM 800.00"},
                        {"key": "vote_28000", "label": "Vote 28000 — Maintenance & Minor Repair / Baik Pulih", "type": "textarea", "placeholder": "e.g., Lab workstation maintenance = RM 500.00"},
                        {"key": "vote_29000", "label": "Vote 29000 — Other Services (Publication, Proofreading, Training)", "type": "textarea", "placeholder": "e.g., Scopus APC & proofreading = RM 2,500.00"},
                        {"key": "vote_35000", "label": "Vote 35000 — Accessories & Equipment / Aksesori & Peralatan", "type": "textarea", "placeholder": "e.g., External SSD / sensor kit = RM 1,200.00"},
                        {"key": "requested_budget", "label": "TOTAL AMOUNT / JUMLAH BESAR (auto-summed from Vot codes)", "type": "text", "placeholder": "Auto-summed from Vot codes above (min. RM 5,000.00)", "readonly": True, "auto_sum_votes": True, "required": True},
                    ],
                },
                {
                    "title": "Section G: Project Leader Declaration & Complete Proposal Output",
                    "hint": "Completes Section G (Akuan Ketua Projek) and combines the official RMC form + Appendix A (Full Proposal, Flow Chart, Gantt Table & Budget Summary) into a single .docx document.",
                    "fields": [
                        {"key": "declaration_accurate", "label": "Section G Accuracy Declaration / Perakuan Maklumat Benar", "type": "select", "options": ["", "Yes — Tick (√) Accurate Information Declaration", "No"], "required": True},
                        {"key": "other_grants_details", "label": "Other Research Grants Applied For (Grant Name & Amount, if any)", "type": "textarea", "placeholder": "Leave blank if not submitted elsewhere; entering details automatically ticks the second declaration box"},
                        {"key": "declaration_date", "label": "Declaration Date / Tarikh Akuan Ketua Projek", "type": "date", "placeholder": "e.g., 02/12/2026", "required": True},
                        {"key": "include_full_appendix", "label": "Single-Document Output Mode", "type": "select", "options": ["", "Yes — Combine Form + Full Proposal & Gantt Appendix into Single .docx", "Form Only (Sections A–H)"]},
                    ],
                },
            ],
        },
        "rmc_008": {
            "form_code": "RMC 008",
            "subtitle": "Research Management Centre (RMC) • Full RA / GRA Package (Checklist, Section A, CV, COI & Bank Form)",
            "steps": [
                "Complete Checklist & Bahagian A below — shared details (Name, IC, Phone, Email, School, S/O Code, Project Title) automatically flow into CV, Conflict of Interest, and Bank Account pages.",
                "Expand Bahagian B (CV) and Bank Account sections to complete candidate personal, education, and bank details.",
                "Preview filled Word sections via MS Word MCP, then download the complete official RMC 008 .docx.",
                "Attach certified IC/certificate/offer letter, obtain PI & Graduate School Dean signatures, and submit to RMC.",
            ],
            "checklist": [
                "Certified copy of IC / Passport front page (Salinan Kad Pengenalan / Pasport disahkan)",
                "Certified highest academic certificate — SPM/Diploma/Degree/Master (Sijil kelayakan tertinggi disahkan)",
                "Postgraduate Offer Letter from Graduate School — for GRA (Surat Tawaran Pengajian Siswazah)",
                "Individual Bank Account Information Form (Borang Maklumat Akaun Bank Individu RA/GRA)",
                "RA/GRA Conflict of Interest Declaration Form (Borang Pengisytiharan Konflik Kepentingan)",
                "Sponsorship / Scholarship status confirmation if any (Surat tawaran tajaan/biasiswa)",
                "Previous RA/GRA Appointment Letter — for Extension only (Salinan Surat Lantikan terdahulu)",
            ],
            # Items 3 and 4 are pages of this same .docx, so they are ready once their section is filled in.
            "checklist_meta": [
                {"index": 3, "mode": "computed", "rule": "section", "section_title": "Borang Maklumat Akaun (Individu) — Page 11 Bank Details"},
                {"index": 4, "mode": "computed", "rule": "section", "section_title": "Borang Pengisytiharan Konflik Kepentingan RA/GRA"},
            ],
            "sections": [
                {
                    "title": "Page 1 & Bahagian A: Principal Investigator, Grant & Candidate Core Details",
                    "fields": [
                        {"key": "appointment_category", "label": "Appointment Type / Jenis Lantikan (Ticks Page 1 & Page 2)", "type": "select", "options": ["", "RA - Lantikan Baru / New Appointment", "GRA - Lantikan Baru / New Appointment", "RA - Pelanjutan / Extension", "GRA - Pelanjutan / Extension"], "required": True},
                        {"key": "checklist_ticks", "label": "Page 1 Senarai Semak Items Attached (e.g., 1,2,3,4,5 or 'all')", "type": "text", "placeholder": "e.g., 1,2,3,4,5"},
                        {"key": "pi_name", "label": "Ketua Penyelidik / Principal Investigator (PI)", "type": "text", "placeholder": "Auto-filled from UUM Experts above, or type full name", "expert_lookup": "rmc008_pi", "required": True},
                        {"key": "staff_id", "label": "No. Staf Ketua Penyelidik / Staff ID", "type": "text", "placeholder": "Auto-filled (or type Staff ID & press Enter)", "sensitive": True, "required": True},
                        {"key": "pi_email", "label": "Emel Ketua Penyelidik", "type": "text", "placeholder": "pi@uum.edu.my", "sensitive": True, "required": True},
                        {"key": "project_title", "label": "Tajuk Projek / Project Title", "type": "textarea", "placeholder": "Active registered project title", "required": True},
                        {"key": "so_code", "label": "Kod S/O / S/O Code", "type": "text", "placeholder": "e.g., S/O 21XXX", "sensitive": True, "required": True},
                        {"key": "grant_type", "label": "Jenis Geran / Type of Grants", "type": "text", "placeholder": "e.g., FRGS / Geran Universiti", "required": True},
                        {"key": "candidate_name", "label": "Nama RA/GRA / Name of RA/GRA", "type": "text", "placeholder": "Candidate full name", "required": True},
                        {"key": "phone", "label": "No. Telefon Calon", "type": "text", "placeholder": "01X-XXXXXXX", "sensitive": True, "required": True},
                        {"key": "email", "label": "Emel Calon", "type": "text", "placeholder": "student@ahsgs.uum.edu.my", "sensitive": True, "required": True},
                        {"key": "school", "label": "Pusat Pengajian / School", "type": "text", "placeholder": "e.g., SOC / OYAGSB / AHSGS", "required": True},
                        {"key": "ic_no", "label": "No. IC / Passport Calon", "type": "text", "placeholder": "Leave blank to fill in Word", "sensitive": True, "required": True},
                        {"key": "bank_account", "label": "No. Akaun & Bank (Ringkasan Bahagian A)", "type": "text", "placeholder": "e.g., 1234567890 (Bank Islam)", "sensitive": True},
                        {"key": "qualification", "label": "Sijil Kelayakan Tertinggi (SPM/Diploma/Ijazah/Master/PhD)", "type": "select", "options": ["", "Ijazah Sarjana Muda / Bachelor's Degree", "Sarjana / Master's Degree", "PhD / Doktor Falsafah", "Diploma / SPM"], "required": True},
                        {"key": "appointment_from", "label": "Tempoh Dari / Start Date", "type": "date", "placeholder": "e.g., 01/02/2027", "required": True},
                        {"key": "appointment_to", "label": "Tempoh Hingga / End Date", "type": "date", "placeholder": "e.g., 31/01/2028", "required": True},
                        {"key": "allowance_rate", "label": "Bayaran / Payment Rate (RM)", "type": "text", "placeholder": "e.g., RM 1,800.00 sebulan", "required": True},
                    ],
                },
                {
                    "title": "Bahagian B: Curriculum Vitae (CV) — Personal Particulars & Background",
                    "hint": "Auto-reuses Candidate Name (UPPERCASE), IC/Passport, Phone & Email from Bahagian A.",
                    "fields": [
                        {"key": "cv_dob", "label": "Tarikh Lahir / Date of Birth", "type": "date", "placeholder": "e.g., 15/06/2001"},
                        {"key": "cv_age", "label": "Umur / Age", "type": "text", "placeholder": "e.g., 25"},
                        {"key": "cv_gender", "label": "Jantina / Gender", "type": "select", "options": ["", "Lelaki / Male", "Perempuan / Female"]},
                        {"key": "cv_ethnicity", "label": "Bangsa / Ethnicity", "type": "text", "placeholder": "e.g., Melayu / Chinese / Indian / Others"},
                        {"key": "cv_marital_status", "label": "Taraf Perkahwinan / Marital Status", "type": "select", "options": ["", "Bujang / Single", "Berkahwin / Married"]},
                        {"key": "cv_place_of_birth", "label": "Tempat Lahir / Place of Birth", "type": "text", "placeholder": "e.g., Alor Setar, Kedah"},
                        {"key": "cv_nationality", "label": "Kewarganegaraan / Nationality", "type": "text", "placeholder": "e.g., Malaysia"},
                        {"key": "cv_address", "label": "Alamat Surat Menyurat / Correspondence Address", "type": "textarea", "placeholder": "Full mailing address (also reused in Bank Account Form)"},
                        {"key": "cv_spouse_name", "label": "Nama Suami/Isteri (jika berkahwin)", "type": "text", "placeholder": "Optional"},
                        {"key": "cv_spouse_occupation", "label": "Pekerjaan & Majikan Suami/Isteri", "type": "text", "placeholder": "Optional"},
                        {"key": "cv_children_count", "label": "Bil. Anak / Tanggungan", "type": "text", "placeholder": "Optional"},
                    ],
                },
                {
                    "title": "Bahagian B: CV — Education, Experience, Skills & Referees",
                    "fields": [
                        {"key": "cv_education_rows", "label": "Latar Pendidikan (Institution | From | Until | Qualification | Grade)", "type": "textarea", "placeholder": "Universiti Utara Malaysia | 2021 | 2025 | B.Sc. Computer Science (Hons) | CGPA 3.78"},
                        {"key": "cv_present_employment", "label": "Pekerjaan Sekarang (Position | Employer | Salary & Grade | Start Date)", "type": "textarea", "placeholder": "Optional — leave blank if full-time student"},
                        {"key": "cv_previous_employment", "label": "Pekerjaan Dahulu (Position | Employer | Salary & Grade | Reason)", "type": "textarea", "placeholder": "Software Intern | Tech Sdn Bhd | RM 1,200 | Completed internship"},
                        {"key": "cv_courses", "label": "Kursus Dihadiri (Course | Place & Date | Sponsor)", "type": "textarea", "placeholder": "AI & Machine Learning Workshop | UUM Sintok, 2025 | SOC UUM"},
                        {"key": "cv_skills", "label": "Kemahiran Komputer & Lain-lain / Computer Skills", "type": "textarea", "placeholder": "Python, SQL, LaTeX, SPSS, Microsoft Office, Data Analysis"},
                        {"key": "cv_referee_1", "label": "Penyokong 1 / Referee 1 (Name | Address | Position & Tel/HP)", "type": "textarea", "placeholder": "Dr. Ahmad Fauzi | SOC, UUM Sintok | Senior Lecturer, H/P: 012-XXXXXXX"},
                        {"key": "cv_referee_2", "label": "Penyokong 2 / Referee 2 (Name | Address | Position & Tel/HP)", "type": "textarea", "placeholder": "Prof. Madya Dr. Salma | SOC, UUM Sintok | Assoc. Prof., H/P: 019-XXXXXXX"},
                    ],
                },
                {
                    "title": "Borang Pengisytiharan Konflik Kepentingan RA/GRA",
                    "hint": "Automatically populated from Bahagian A (Name, IC, School, Project Title, S/O Code). Override below only if needed.",
                    "fields": [
                        {"key": "coi_grant_provider", "label": "Penyelidikan / Agensi / Ketua Projek (fills 'yang diperoleh ...')", "type": "text", "placeholder": "Auto-uses Grant Type & PI Name from Bahagian A"},
                        {"key": "declaration_date", "label": "Tarikh Pengisytiharan & Borang Akaun / Declaration Date", "type": "date", "placeholder": "e.g., 24/11/2026"},
                    ],
                },
                {
                    "title": "Borang Maklumat Akaun (Individu) — Page 11 Bank Details",
                    "hint": "Auto-reuses Candidate Name, IC, Phone, Email & Correspondence Address from Bahagian A / CV.",
                    "fields": [
                        {"key": "bank_account_no", "label": "No. Akaun Bank (Untuk Tujuan Pembayaran)", "type": "text", "placeholder": "e.g., 02011020345678", "sensitive": True},
                        {"key": "bank_name_branch", "label": "Nama Bank / Cawangan", "type": "text", "placeholder": "e.g., Bank Islam Malaysia Berhad, Cawangan UUM Sintok", "sensitive": True},
                        {"key": "bank_address", "label": "Alamat Bank / Bank Branch Address", "type": "textarea", "placeholder": "e.g., Universiti Utara Malaysia, 06010 UUM Sintok, Kedah"},
                    ],
                },
            ],
        },
        "ben_eft_individu": {
            "form_code": "BEN-EFT-IND-RMC",
            "subtitle": "Jabatan Bendahari (Unit Perolehan) • Borang Maklumat Akaun (Individu)",
            "steps": [
                "Fill in your personal and bank account details below via MS Word MCP.",
                "Download the filled official .docx, print and sign on the Tandatangan line.",
                "Attach a copy of your bank savings book or latest active bank statement and submit to Bendahari / RMC.",
            ],
            "checklist": [
                "Completed and signed Borang Maklumat Akaun (Individu)",
                "Copy of front page of Bank Savings Book or Bank Statement (Salinan buku bank / penyata bank)",
                "Copy of Identity Card / Passport (Salinan Kad Pengenalan / Pasport)",
            ],
            "sections": [
                {
                    "title": "Maklumat Akaun Bank Individu (Bendahari UUM)",
                    "fields": [
                        {"key": "bank_form_date", "label": "Tarikh / Date", "type": "date", "placeholder": "e.g., 24/11/2026", "required": True},
                        {"key": "bank_holder_name", "label": "Nama Penuh / Full Name", "type": "text", "placeholder": "Full name as per IC / Bank Account", "required": True},
                        {"key": "bank_ic_no", "label": "No. Kad Pengenalan / IC No.", "type": "text", "placeholder": "Leave blank to fill in Word", "sensitive": True, "required": True},
                        {"key": "bank_phone", "label": "No. Telefon / Phone No.", "type": "text", "placeholder": "01X-XXXXXXX", "sensitive": True, "required": True},
                        {"key": "bank_account_no", "label": "No. Akaun Bank / Bank Account Number", "type": "text", "placeholder": "Leave blank to fill in Word", "sensitive": True, "required": True},
                        {"key": "bank_name_branch", "label": "Nama Bank / Cawangan", "type": "text", "placeholder": "e.g., Maybank / Bank Islam Cawangan Sintok", "sensitive": True, "required": True},
                        {"key": "bank_address", "label": "Alamat Bank / Bank Address", "type": "textarea", "placeholder": "Branch street address, postcode, state"},
                        {"key": "bank_applicant_address", "label": "Alamat Pemohon / Applicant Address", "type": "textarea", "placeholder": "Correspondence address"},
                        {"key": "bank_email", "label": "Emel / Email", "type": "text", "placeholder": "name@uum.edu.my", "sensitive": True, "required": True},
                    ],
                },
            ],
        },
        "rmc_001": {
            "form_code": "RMC 001",
            "subtitle": "Research Management Centre (RMC) • Project Registration in RaIIS System",
            "steps": [
                "Download the official RaIIS Registration Form (or pre-fill project details into the official .docx below via MS Word MCP).",
                "Complete FOR/SEO codes, SDG selection, co-researcher details, and the Vot budget table inside the official document.",
                "Obtain Deputy Dean (Research & Innovation) review and Dean / CoE Director verification stamps.",
                "Submit the signed form with the Grant Offer Letter, Proposal, Agreement, and Conflict of Interest Form to RMC.",
            ],
            "checklist": [
                "Completed official RaIIS Project Registration Form (Borang Pendaftaran Projek Penyelidikan Dalam RaIIS)",
                "Official Grant Offer / Appointment Letter (Surat Tawaran / Surat Lantikan)",
                "Approved Research Proposal (Kertas Cadangan Penyelidikan)",
                "Detailed Budget Breakdown by Vot (Perincian Bajet Mengikut Vot Penyelidikan)",
                "Signed Agreement Document — ToR / LoE / RA (Dokumen Perjanjian berkaitan)",
                "Proof of Fund Disbursement if applicable (Bukti Penyaluran Dana)",
                "Conflict of Interest Declaration Form (Borang Pengisytiharaan Konflik)",
            ],
            "sections": [
                {
                    "title": "Maklumat Projek Penyelidikan (RaIIS)",
                    "fields": [
                        {"key": "pi_name", "label": "Nama Penyelidik / Principal Investigator", "type": "text", "placeholder": "Auto-filled from UUM Experts above, or type full name", "expert_lookup": "rmc001_pi", "required": True},
                        {"key": "staff_id", "label": "No. Pekerja / Staff ID", "type": "text", "placeholder": "Auto-filled (or type Staff ID & press Enter)", "sensitive": True, "required": True},
                        {"key": "phone", "label": "No. Telefon Bimbit", "type": "text", "placeholder": "01X-XXXXXXX", "sensitive": True, "required": True},
                        {"key": "email", "label": "E-mel Rasmi", "type": "text", "placeholder": "name@uum.edu.my", "sensitive": True, "required": True},
                        {"key": "project_title", "label": "Tajuk Penyelidikan / Research Title", "type": "textarea", "placeholder": "Approved grant project title", "required": True},
                        {"key": "research_type", "label": "Jenis Penyelidikan", "type": "select", "options": ["", "Fundamental", "Applied"], "required": True},
                        {"key": "grant_scheme", "label": "Geran / Grant Scheme", "type": "text", "placeholder": "e.g., FRGS KPT / Geran Universiti / Industry", "required": True},
                        {"key": "approved_amount", "label": "Jumlah Peruntukan (RM)", "type": "text", "placeholder": "e.g., RM 50,000.00", "required": True},
                        {"key": "duration_months", "label": "Tempoh (Bulan)", "type": "text", "placeholder": "e.g., 24", "required": True},
                        {"key": "start_date", "label": "Tarikh Mula", "type": "date", "placeholder": "e.g., 01/03/2027", "required": True},
                        {"key": "end_date", "label": "Tarikh Jangka Tamat", "type": "date", "placeholder": "e.g., 28/02/2029", "required": True},
                        {"key": "research_category", "label": "Kategori Penyelidikan (i)", "type": "select", "options": ["", "S&T", "Non S&T"], "required": True},
                        {"key": "niche_area", "label": "Niche Area (Pilih SATU)", "type": "select", "options": ["", "Leadership & Institutional Building", "Creative & Media Management", "Law & Governance", "Smart Digital Opportunities", "Business Innovation & Entrepreneurship", "Economic & Financial Analysis and Policy", "International Relations, Security & Regional Cooperation", "Community Development & Socio-Cultural"], "required": True},
                    ],
                },
            ],
        },
        "ben_lupus": {
            "form_code": "BEN-LUPUS-NOID",
            "subtitle": "Jabatan Bendahari (Unit Pengurusan Aset) • Pelupusan Aset Alih Tiada Kod ID",
            "steps": [
                "Download the official Excel form (BEN-LUPUS-NOID) from Jabatan Bendahari.",
                "List all damaged/obsolete assets without ID codes, attach color photos, and arrange technical inspection (JPP / UUMIT).",
                "Obtain verification from the Head of PTJ (Dean / Director) and submit to Unit Pengurusan Aset, Jabatan Bendahari.",
            ],
            "checklist": [
                "Official BEN-LUPUS-NOID Application Form completed (Borang Permohonan Pelupusan Aset Alih Tiada Kod ID)",
                "Technical Inspection Certificate KEW.PA-19 for ICT/technical equipment if applicable (Perakuan Pelupusan PEP)",
                "Color photographs of assets to be disposed (Gambar berwarna aset)",
                "Technical Inspector verification & signature — JPP / UUMIT (Pengesahan Pemeriksa Teknikal)",
                "Head of PTJ endorsement & official stamp (Perakuan Ketua PTJ / Dekan)",
            ],
            "sections": [],
        },
        "hea_minor": {
            "form_code": "HEA-M05",
            "subtitle": "Jabatan Hal Ehwal Akademik (HEA) • Minor Registration / Change Application",
            "steps": [
                "Download the official HEA Minor form (or fill your details into the official HEA-M05 .docx below via MS Word MCP).",
                "Attach your latest academic transcript / course registration slip.",
                "Obtain approval and official stamp from the Dean / Head of Department of the School offering the Minor.",
                "Submit the endorsed form to the Department of Academic Affairs (JHEA) for record update.",
            ],
            "checklist": [
                "Completed official HEA Minor Registration / Change Application Form",
                "Latest Academic Transcript / Course Registration Slip (Slip Pendaftaran Kursus)",
                "Approval & Stamp from Dean / Head of Department offering the Minor",
                "Submission to Department of Academic Affairs (JHEA) before the semester deadline",
            ],
            "sections": [
                {
                    "title": "Student & Minor Change Information (HEA-M05)",
                    "fields": [
                        {"key": "student_name", "label": "Name / Nama Pelajar", "type": "text", "placeholder": "Full name as per Matric Card", "required": True},
                        {"key": "phone", "label": "Phone No / No. Telefon", "type": "text", "placeholder": "01X-XXXXXXX", "sensitive": True, "required": True},
                        {"key": "matric_no", "label": "Matric No / No. Matrik", "type": "text", "placeholder": "Leave blank to fill in Word", "sensitive": True, "required": True},
                        {"key": "email", "label": "e-mail", "type": "text", "placeholder": "student@student.uum.edu.my", "sensitive": True, "required": True},
                        {"key": "school", "label": "School / Pusat Pengajian", "type": "text", "placeholder": "e.g., SOC — B.Sc. IT (Hons)", "required": True},
                        {"key": "intake_session", "label": "Intake session / Sesi Kemasukan", "type": "text", "placeholder": "e.g., A261 (2026/2027)", "required": True},
                        # Same key as the dynamic Word mapping, so an uploaded e-signature lands in the Signature cell.
                        {"key": "t1_r4_signature", "label": "Signature / Tandatangan", "type": "text", "signature": True},
                        {"key": "sign_date", "label": "Date / Tarikh", "type": "date"},
                        {"key": "current_minor", "label": "Current Minor", "type": "text", "placeholder": "Current registered minor", "required": True},
                        {"key": "target_minor", "label": "New Minor", "type": "text", "placeholder": "e.g., Minor in Entrepreneurship", "required": True},
                        {"key": "reason", "label": "Reason of exchange", "type": "textarea", "placeholder": "Briefly state reason for changing minor", "required": True},
                    ],
                },
            ],
        },
        "ben_honorarium": {
            "form_code": "BEN-SAGUHATI-WP1.8",
            "subtitle": "Jabatan Bendahari • Tuntutan Bayaran Saguhati Pensyarah / Penceramah Sambilan",
            "steps": [
                "Download the official Bendahari Honorarium Claim Form and check WP1.8 hourly rate caps.",
                "Attach the official speaker invitation letter, program schedule, IC copy, and active bank statement.",
                "Obtain organizing PTJ Head verification and submit to Jabatan Bendahari for payment processing.",
            ],
            "checklist": [
                "Completed and signed Honorarium Claim Form (Borang Tuntutan Bayaran Saguhati)",
                "Copy of Official Invitation Letter as Speaker / Facilitator (Surat Jemputan Rasmi)",
                "Official Program / Workshop Schedule (Jadual / Atur Cara Program)",
                "Copy of active Bank Account Statement & Identity Card (Penyata Bank & Salinan KP)",
                "Head of Organizing PTJ Verification & Stamp (Pengesahan Ketua PTJ Penganjur)",
            ],
            "sections": [],
        },
    }


def _match_curated_key(doc_id: str, code: str, title: str) -> str | None:
    """Match a document/form record to one of the curated UUM checklists/schemas."""
    did = (doc_id or "").upper()
    hay = f"{code} {title}".lower()
    if did == "FORM-RMC-073" or "rmc-app-gu" in hay or "geran universiti" in hay or "university grant" in hay:
        return "grant_gu"
    if did == "FORM-RMC-060" or "rmc 008" in hay or "rmc/008" in hay or ("lantikan" in hay and "gra" in hay):
        return "rmc_008"
    if did == "FORM-BEN-036" or "ben-eft-ind" in hay or ("maklumat akaun" in hay and "individu" in hay):
        return "ben_eft_individu"
    if did == "FORM-RMC-069" or "rmc 001" in hay or "raiis" in hay:
        return "rmc_001"
    if did == "FORM-BEN-017" or "ben-lupus" in hay or ("pelupusan" in hay and "aset" in hay):
        return "ben_lupus"
    if did in ("CFORM-UNI-005", "CFORM-UNI-006") or ("minor" in hay and ("hea" in hay or "borang" in hay or "registration" in hay or "pertukaran" in hay)):
        return "hea_minor"
    if did in ("FORM-BEN-051", "CIRC-BEN-080") or ("saguhati" in hay and ("penceramah" in hay or "pensyarah" in hay)):
        return "ben_honorarium"
    return None


# Grant package in the order a project leader does it (order confirmed by the project owner 2026-12-12).
# No separate bank form step: RMC 008 already embeds Borang Maklumat Akaun (Individu); FORM-BEN-036 stays standalone.
# `stage` is translated in static/i18n.js (package.when.*). `carry` maps target key -> source key per source form:
# the same key can mean different people (RMC 008's phone/email are the RA/GRA candidate's), so nothing is matched by name.
_GRANT_PACKAGE_FORMS: list[dict[str, Any]] = [
    {"step": 1, "doc_id": "FORM-RMC-073", "code": "RMC-APP-GU", "label": "University Grant Application", "stage": "now", "carry": {}},
    {
        "step": 2,
        "doc_id": "FORM-RMC-069",
        "code": "RMC 001",
        "label": "RaIIS Project Registration",
        "stage": "approved",
        "carry": {
            "FORM-RMC-073": {
                "pi_name": "leader_name",
                "staff_id": "staff_id",
                "phone": "phone",
                "email": "email",
                "project_title": "project_title",
                "duration_months": "duration_months",
                "start_date": "duration_from",
                "end_date": "duration_to",
                "research_category": "research_category",
                "niche_area": "niche_area",
            }
        },
    },
    {
        "step": 3,
        "doc_id": "FORM-RMC-060",
        "code": "RMC 008",
        "label": "RA / GRA Appointment",
        "stage": "hiring",
        "carry": {
            "FORM-RMC-073": {
                "pi_name": "leader_name",
                "staff_id": "staff_id",
                "pi_email": "email",
                "project_title": "project_title",
            }
        },
    },
]


def _related_forms_for(doc_id: str) -> list[dict[str, Any]]:
    did = doc_id.strip().upper()
    if did not in {f["doc_id"] for f in _GRANT_PACKAGE_FORMS}:
        return []
    return [dict(f, current=f["doc_id"] == did) for f in _GRANT_PACKAGE_FORMS]


def get_form_template_schema(
    doc_meta: dict[str, Any],
    sections: list[dict[str, Any]] | None = None,
    root_dir: str = "",
) -> dict[str, Any]:
    """Build a checklist-first schema for any UUM form, supporting curated & dynamic MS Word MCP forms."""
    doc_id = str(doc_meta.get("doc_id") or doc_meta.get("id") or "")
    code = str(doc_meta.get("code") or doc_meta.get("form_code") or doc_meta.get("circular_ref_no") or doc_id)
    title = str(doc_meta.get("title") or doc_meta.get("form_title") or code)
    dept = str(doc_meta.get("department") or doc_meta.get("college") or "Universiti Utara Malaysia")
    file_path = str(doc_meta.get("file_path") or "")
    file_format = str(doc_meta.get("file_format") or os.path.splitext(file_path)[1].lstrip(".") or "PDF").upper()

    did_up = doc_id.strip().upper()
    curated_key = _match_curated_key(doc_id, code, title)
    is_curated_docx = did_up in OFFICIAL_DOCX_MAPPINGS and (not file_path or file_path.lower().endswith(".docx"))

    # Dynamic MS Word MCP schema synthesis for any other .docx file present on disk
    dynamic_sections: list[dict[str, Any]] = []
    candidate_path = file_path if os.path.isabs(file_path) else os.path.join(root_dir, file_path) if root_dir else file_path
    is_overlay = file_path.lower().endswith(OVERLAY_SUFFIX)
    is_excel_cellmap = file_path.lower().endswith(EXCEL_CELLMAP_SUFFIX)
    dynamic_mode = "excel_cellmap" if is_excel_cellmap else "overlay" if is_overlay else "dynamic_mcp"
    if file_path.lower().endswith(".docx") and os.path.isfile(candidate_path):
        try:
            dynamic_sections, _dyn_map = build_dynamic_docx_schema_and_mapping(candidate_path)
        except (OSError, zipfile.BadZipFile, ValueError) as exc:
            logger.debug(f"Dynamic MCP inspection skipped for {doc_id}: {exc}")
    elif is_overlay and os.path.isfile(candidate_path):
        try:
            dynamic_sections = overlay_sections(load_overlay_spec(candidate_path))
        except (OSError, ValueError, KeyError) as exc:
            logger.warning(f"Overlay map unreadable for {doc_id}: {exc}")
    elif is_excel_cellmap and os.path.isfile(candidate_path):
        try:
            dynamic_sections = excel_sections(load_cellmap_spec(candidate_path))
        except (OSError, ValueError, KeyError) as exc:
            logger.warning(f"Excel cellmap unreadable for {doc_id}: {exc}")

    if curated_key:
        base = _curated_schemas()[curated_key]
        # Not a mapped official .docx: fill from the detected cells of its .docx (e.g. a Word copy of a scan).
        curated_sections = base["sections"] if is_curated_docx else dynamic_sections
        return {
            "doc_id": doc_id,
            "form_code": base["form_code"],
            "title": title,
            "department": dept,
            "file_format": file_format,
            "subtitle": base["subtitle"],
            "is_curated": True,
            "fillable": len(curated_sections) > 0,
            "fill_mode": ("curated_mcp" if is_curated_docx else dynamic_mode) if curated_sections else "download_only",
            "mcp_enabled": len(curated_sections) > 0,
            "converted_from": doc_meta.get("converted_from"),
            "converted_kind": doc_meta.get("converted_kind"),
            "steps": base["steps"],
            "checklist": base["checklist"],
            "checklist_meta": base.get("checklist_meta", []),
            "budget_ceiling": base.get("budget_ceiling"),
            "sections": curated_sections,
            "related_forms": _related_forms_for(doc_id),
        }

    is_dyn_fillable = len(dynamic_sections) > 0
    return {
        "doc_id": doc_id,
        "form_code": code,
        "title": title,
        "department": dept,
        "file_format": file_format,
        "subtitle": f"{dept} • Official UUM Submission Checklist",
        "is_curated": False,
        "fillable": is_dyn_fillable,
        "fill_mode": dynamic_mode if is_dyn_fillable else "download_only",
        "mcp_enabled": is_dyn_fillable,
        "converted_from": doc_meta.get("converted_from"),
        "converted_kind": doc_meta.get("converted_kind"),
        "steps": [
            f"Download the official {file_format} file ({title}) directly using the button below."
            + (" Or expand 'Help me fill' to populate detected Word cells via MS Word MCP." if is_dyn_fillable else ""),
            "Fill in all mandatory fields and prepare the required supporting documents.",
            f"Obtain required signatures/stamps and submit the official form to {dept}.",
        ],
        "checklist": [
            f"Completed official {title} ({code})",
            "Supporting Academic / Administrative Documents (Dokumen Sokongan Berkaitan)",
            "Verification & Approval from Supervisor / Head of Department / Dean",
        ],
        "checklist_meta": [],
        "budget_ceiling": None,
        "sections": dynamic_sections,
        "related_forms": [],
    }


def _split_period_range(period_str: str) -> tuple[str, str]:
    """Split legacy combined period string ('01/01/27 - 01/01/28' or '01/02/2027 hingga 31/01/2028')."""
    s = (period_str or "").strip()
    if not s:
        return "", ""
    parts = re.split(r"\s+(?:hingga|until|to|-|–|—)\s+", s, maxsplit=1, flags=re.IGNORECASE)
    if len(parts) == 2:
        return parts[0].strip(), parts[1].strip()
    return s, ""


def _format_inline_allowance(raw_rate: str) -> str:
    """Format allowance rate cleanly for the 'RM ... sehari/sebulan' inline row in RMC 008."""
    s = (raw_rate or "").strip()
    if not s:
        return ""
    if not re.match(r"^RM\b", s, flags=re.IGNORECASE):
        s = f"RM {s}"
    if not re.search(r"(?:sehari|sebulan|per\s*day|per\s*month)", s, flags=re.IGNORECASE):
        s = f"{s}   sehari/sebulan"
    return s


def propagate_shared_form_values(
    doc_id: str,
    field_values: dict[str, str] | None,
) -> tuple[dict[str, str], list[str]]:
    """
    Derive shared/computed values across multi-section UUM forms without mutating caller input.

    Returns `(resolved_values, auto_propagated_keys)`.
    """
    did = (doc_id or "").strip().upper()
    vals: dict[str, str] = {str(k): clean_xml_text(str(v)).strip() for k, v in (field_values or {}).items() if v is not None}
    auto_keys: list[str] = []

    def _fill_default(target_key: str, value: str) -> None:
        if not vals.get(target_key) and value.strip():
            vals[target_key] = value.strip()
            auto_keys.append(target_key)

    if did == "FORM-RMC-060":
        # 1. Legacy appointment_period -> appointment_from & appointment_to
        if vals.get("appointment_period") and not (vals.get("appointment_from") or vals.get("appointment_to")):
            start_dt, end_dt = _split_period_range(vals["appointment_period"])
            _fill_default("appointment_from", start_dt)
            _fill_default("appointment_to", end_dt)

        # 2. Inline RM allowance formatting
        if vals.get("allowance_rate"):
            vals["_allowance_inline"] = _format_inline_allowance(vals["allowance_rate"])

        # 3. Parse bank_account ("123456 (Bank Islam)") into bank_account_no & bank_name_branch if blank
        raw_bank = vals.get("bank_account", "")
        if raw_bank and not (vals.get("bank_account_no") and vals.get("bank_name_branch")):
            m_paren = re.match(r"^([0-9\- ]{6,})\s*[\(\-\/,]\s*([^\)]+)\)?$", raw_bank)
            if m_paren:
                _fill_default("bank_account_no", m_paren.group(1).strip())
                _fill_default("bank_name_branch", m_paren.group(2).strip())
            else:
                _fill_default("bank_account_no", raw_bank)
        elif vals.get("bank_account_no") and not raw_bank:
            combined = vals["bank_account_no"]
            if vals.get("bank_name_branch"):
                combined = f"{combined} ({vals['bank_name_branch']})"
            _fill_default("bank_account", combined)

        # 4. Auto-reuse Bahagian A -> Bahagian B (CV)
        _fill_default("cv_name", vals.get("candidate_name", ""))
        _fill_default("cv_ic_no", vals.get("ic_no", ""))
        _fill_default("cv_phone", vals.get("phone", ""))
        _fill_default("cv_email", vals.get("email", ""))

        # 5. Auto-reuse Bahagian A -> Borang Pengisytiharan Konflik Kepentingan RA/GRA
        _fill_default("coi_name", vals.get("candidate_name", ""))
        _fill_default("coi_ic_no", vals.get("ic_no", ""))
        _fill_default("coi_school", vals.get("school", ""))
        _fill_default("coi_so_code", vals.get("so_code", ""))
        _fill_default("coi_project_title", vals.get("project_title", ""))
        if not vals.get("coi_grant_provider"):
            provider_parts = [p for p in (vals.get("grant_type", ""), vals.get("pi_name", "")) if p]
            if provider_parts:
                _fill_default("coi_grant_provider", " / ".join(provider_parts))

        # 6. Auto-reuse Bahagian A & CV -> Borang Maklumat Akaun (Individu) Page 11
        _fill_default("bank_form_date", vals.get("declaration_date", ""))
        _fill_default("bank_holder_name", vals.get("candidate_name", ""))
        _fill_default("bank_ic_no", vals.get("ic_no", ""))
        _fill_default("bank_phone", vals.get("phone", ""))
        _fill_default("bank_email", vals.get("email", ""))
        _fill_default("bank_applicant_address", vals.get("cv_address", ""))
        vals["_empty_line"] = ""

    elif did == "FORM-BEN-036":
        vals["_empty_line"] = ""

    elif did == "FORM-RMC-073":
        # 1. Section F single source of truth: requested_budget is always derived from Vot lines
        auto_total = compute_budget_total(vals)
        if auto_total:
            vals["requested_budget"] = auto_total
            auto_keys.append("requested_budget")
        else:
            vals["requested_budget"] = ""

        # 2. Section G Declaration defaults (auto-tick Accuracy when generating a filled proposal unless explicitly "No")
        if vals.get("declaration_accurate", "").lower() == "no":
            vals["declaration_accurate"] = ""
        elif not vals.get("declaration_accurate") and any(
            vals.get(k) for k in ("project_title", "leader_name", "research_background", "requested_budget")
        ):
            _fill_default("declaration_accurate", "Yes — Tick (√) Accurate Information Declaration")

        if vals.get("other_grants_details"):
            vals["_other_grants_tick"] = "Yes"

        # 3. Section E cross-references to Enclosed Appendix A when combined output mode is active
        appendix_enabled = vals.get("include_full_appendix", "") != "Form Only (Sections A–H)"
        if appendix_enabled:
            if vals.get("proposal_flowchart"):
                _fill_default("_flowchart_ref", "Enclosed in Appendix A / Dilampirkan di Lampiran A")
            if vals.get("gantt_milestones_rows"):
                _fill_default("_gantt_ref", "Enclosed in Appendix A / Dilampirkan di Lampiran A")
                gantt_items = parse_gantt_milestones(vals["gantt_milestones_rows"])
                if gantt_items:
                    compact_lines = [
                        f"{it['no']}. {it['activity']}"
                        + (f" — {it['deliverable']}" if it["deliverable"] else "")
                        + (f" ({it['timeline']})" if it["timeline"] else "")
                        for it in gantt_items
                    ]
                    _fill_default("_milestones_inline", "\n".join(compact_lines))

    return vals, auto_keys


def _collect_grant_vote_rows(values: dict[str, str]) -> list[tuple[str, str, str]]:
    """Build `(vote_label, detail_text, formatted_subtotal)` rows for non-empty Grant Budget Votes."""
    rows: list[tuple[str, str, str]] = []
    for key in _GRANT_VOTE_KEYS:
        detail = str(values.get(key) or "").strip()
        if not detail:
            continue
        sub = extract_vote_subtotal(detail)
        sub_str = f"RM {sub:,.2f}" if sub is not None else "-"
        bare_amount = re.fullmatch(r"(?:RM|MYR)?\s*[0-9][0-9,]*(?:\.[0-9]{1,2})?", detail, re.IGNORECASE)
        rows.append((_GRANT_VOTE_LABELS.get(key, key), "-" if bare_amount else detail, sub_str))
    return rows


def _parse_pipe_table_rows(raw_val: str, expected_cols: int) -> list[list[str]]:
    """Parse newline + pipe-delimited form textareas into uniform row lists for unified preview."""
    rows: list[list[str]] = []
    for line in str(raw_val or "").splitlines():
        cleaned = line.strip()
        if not cleaned:
            continue
        parts = [p.strip() for p in cleaned.split("|")]
        while len(parts) < expected_cols:
            parts.append("")
        rows.append(parts[:expected_cols])
    return rows


PLACEHOLDER_VALUE_RE = re.compile(
    r"(?:\b(?:xxx+|tbd|todo|fixme|lorem\s+ipsum)\b"
    r"|\[\s*(?:insert|fill|tbd|todo|xxx+|enter|replace)[^\]]*\]"
    r"|(?<!\w)(?:\.{5,}|_{4,})(?!\w))",
    re.IGNORECASE,
)


def find_placeholder_match(value: str) -> str:
    """Return the matched placeholder snippet if a field contains an unfilled marker, else ''."""
    cleaned = str(value or "").strip()
    if not cleaned:
        return ""
    match = PLACEHOLDER_VALUE_RE.search(cleaned)
    return match.group(0) if match else ""


def _is_field_required(field: dict[str, Any], resolved: dict[str, str]) -> bool:
    if bool(field.get("required")):
        return True
    cond = field.get("required_if")
    if not isinstance(cond, dict):
        return False
    dep_key = str(cond.get("key") or "")
    if not dep_key:
        return False
    dep_val = str(resolved.get(dep_key) or "").strip()
    in_list = cond.get("in")
    if isinstance(in_list, list):
        return dep_val in [str(x).strip() for x in in_list]
    not_in_list = cond.get("not_in")
    if isinstance(not_in_list, list):
        return dep_val not in [str(x).strip() for x in not_in_list]
    return False


def _is_field_visible(field: dict[str, Any], resolved: dict[str, str]) -> bool:
    """Conditional `required_if` fields show only when their condition matches."""
    if not isinstance(field.get("required_if"), dict):
        return True
    return _is_field_required(field, resolved)


def validate_form_values(
    doc_id: str,
    schema: dict[str, Any],
    field_values: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Evaluate completion progress, missing mandatory fields, and budget/placeholder warnings."""
    did = (doc_id or "").strip().upper()
    resolved, _auto = propagate_shared_form_values(did, field_values)
    is_grant = did == "FORM-RMC-073"
    budget_cfg = schema.get("budget_ceiling") if isinstance(schema.get("budget_ceiling"), dict) else None

    vote_subtotals: dict[str, float] = {}
    vote_sum = 0.0
    filled_vote_count = 0
    if is_grant:
        for vk in _GRANT_VOTE_KEYS:
            raw_v = str(resolved.get(vk) or "").strip()
            if not raw_v:
                continue
            sub = extract_vote_subtotal(raw_v)
            if sub is not None and sub > 0:
                vote_subtotals[vk] = sub
                vote_sum += sub
                filled_vote_count += 1

    required_total = 0
    required_filled = 0
    optional_total = 0
    optional_filled = 0
    total_fields = 0
    total_filled = 0
    missing_required: list[dict[str, Any]] = []
    placeholder_warnings: list[dict[str, Any]] = []
    sections_summary: list[dict[str, Any]] = []

    for sec_idx, sec in enumerate(schema.get("sections", [])):
        sec_title = str(sec.get("title") or f"Section {sec_idx + 1}")
        sec_req_total = 0
        sec_req_filled = 0
        sec_opt_total = 0
        sec_opt_filled = 0
        sec_filled = 0
        sec_total = 0
        sec_warnings = 0

        # Track conditional_group slots so mutually exclusive conditional fields count as 1 slot always
        cond_groups_seen: dict[str, dict[str, Any]] = {}
        cond_group_matched: set[str] = set()

        for fld in sec.get("fields", []):
            key = str(fld.get("key") or "")
            if not key:
                continue
            grp = fld.get("conditional_group")
            if isinstance(grp, dict) and grp.get("id"):
                gid = str(grp["id"])
                cond_groups_seen.setdefault(gid, grp)
                if _is_field_visible(fld, resolved):
                    cond_group_matched.add(gid)

        for fld in sec.get("fields", []):
            key = str(fld.get("key") or "")
            if not key:
                continue
            if not _is_field_visible(fld, resolved):
                continue

            label = str(fld.get("label") or key)
            val = str(resolved.get(key) or "").strip()
            if is_grant and key == "requested_budget":
                val = f"RM {vote_sum:,.2f}" if (filled_vote_count > 0 and vote_sum > 0) else ""

            is_req = _is_field_required(fld, resolved)
            matched = find_placeholder_match(val) if val else ""
            warn_msg = f"Contains placeholder '{matched}'" if matched else ""

            if not warn_msg and is_grant and key in _GRANT_VOTE_KEYS and val:
                if not ((extract_vote_subtotal(val) or 0) > 0 and _vote_arithmetic_ok(val)):
                    warn_msg = "Check calculation on this Vot line"
                elif budget_cfg and isinstance(budget_cfg.get("vot_caps"), dict) and vote_sum > 0:
                    vot_code = key.removeprefix("vote_")
                    cap_info = budget_cfg["vot_caps"].get(vot_code)
                    sub = vote_subtotals.get(key, 0.0)
                    if isinstance(cap_info, dict) and sub > 0:
                        max_ratio = float(cap_info.get("ratio") or 0)
                        if max_ratio > 0 and (sub / vote_sum) > max_ratio + 1e-9:
                            pct = round((sub / vote_sum) * 100)
                            cap_pct = round(max_ratio * 100)
                            src_code = str(cap_info.get("source_code") or "CIRC-RMC-165")
                            src_sec = str(cap_info.get("section") or "")
                            src_pg = cap_info.get("page")
                            warn_msg = f"Vot {vot_code} is {pct}% of the total; {src_code} {src_sec}, PDF p. {src_pg} caps it at {cap_pct}%."

            if not warn_msg and is_grant and key == "requested_budget" and budget_cfg and vote_sum > 0:
                min_rm = budget_cfg.get("min_rm")
                if min_rm is not None and vote_sum < float(min_rm):
                    mref = budget_cfg.get("min_ref") if isinstance(budget_cfg.get("min_ref"), dict) else {}
                    src_code = str(mref.get("source_code") or "CIRC-RMC-165")
                    src_sec = str(mref.get("section") or "§5.1")
                    src_pg = mref.get("page", 3)
                    warn_msg = f"Budget total RM {vote_sum:,.2f} is below the RM {float(min_rm):,.2f} minimum ({src_code} {src_sec}, PDF p. {src_pg})."

            total_fields += 1
            sec_total += 1
            if val:
                total_filled += 1
                sec_filled += 1
            if warn_msg:
                sec_warnings += 1
                placeholder_warnings.append(
                    {
                        "key": key,
                        "label": label,
                        "section_index": sec_idx,
                        "section_title": sec_title,
                        "matched": matched or warn_msg,
                        "message": warn_msg,
                    }
                )

            if is_req:
                required_total += 1
                sec_req_total += 1
                sec_f_has_vot_err = is_grant and key == "requested_budget" and sec_warnings > 0
                if val and not warn_msg and not sec_f_has_vot_err:
                    required_filled += 1
                    sec_req_filled += 1
                elif not val:
                    missing_required.append(
                        {
                            "key": key,
                            "label": label,
                            "section_index": sec_idx,
                            "section_title": sec_title,
                        }
                    )
            else:
                optional_total += 1
                sec_opt_total += 1
                if val:
                    optional_filled += 1
                    sec_opt_filled += 1

        # Count any unmatched conditional_group as 1 unsatisfied required slot
        for gid, grp in cond_groups_seen.items():
            if gid not in cond_group_matched:
                required_total += 1
                sec_req_total += 1
                missing_required.append(
                    {
                        "key": str(grp.get("jump_key") or ""),
                        "label": str(grp.get("label") or gid),
                        "section_index": sec_idx,
                        "section_title": sec_title,
                    }
                )

        if sec_req_total > 0:
            if sec_req_filled == sec_req_total and sec_warnings == 0:
                sec_status = "complete"
            elif sec_filled > 0 or sec_warnings > 0:
                sec_status = "in_progress"
            else:
                sec_status = "empty"
        else:
            if sec_filled > 0 and sec_warnings == 0:
                sec_status = "complete"
            elif sec_filled > 0 or sec_warnings > 0:
                sec_status = "in_progress"
            else:
                sec_status = "empty"

        sections_summary.append(
            {
                "index": sec_idx,
                "title": sec_title,
                "status": sec_status,
                "req_filled": sec_req_filled,
                "req_total": sec_req_total,
                "opt_filled": sec_opt_filled,
                "opt_total": sec_opt_total,
                "filled": sec_filled,
                "total": sec_total,
                "warning_count": sec_warnings,
            }
        )

    if required_total > 0:
        completion_pct = round((required_filled / required_total) * 100)
    elif total_fields > 0:
        completion_pct = round((total_filled / total_fields) * 100)
    else:
        completion_pct = 100

    return {
        "ready": len(missing_required) == 0 and len(placeholder_warnings) == 0,
        "completion_pct": completion_pct,
        "required_filled": required_filled,
        "required_total": required_total,
        "optional_filled": optional_filled,
        "optional_total": optional_total,
        "total_filled": total_filled,
        "total_fields": total_fields,
        "missing_required": missing_required,
        "placeholder_warnings": placeholder_warnings,
        "sections": sections_summary,
    }


def build_complete_proposal_preview(
    doc_id: str,
    schema: dict[str, Any],
    field_values: dict[str, str] | None = None,
) -> dict[str, Any]:
    """
    Build a unified, UI-agnostic complete document model combining all filled & auto-propagated
    sections, structured tables (Co-Researchers, 3-Year Track Record, Gantt Chart, Budget Votes),
    and Appendix A status so the web workspace renders one complete inspectable proposal document.
    """
    did = (doc_id or "").strip().upper()
    resolved, auto_propagated = propagate_shared_form_values(did, field_values)
    validation = validate_form_values(did, schema, resolved)

    sections_out: list[dict[str, Any]] = []
    total_fields = 0
    filled_count = 0
    for sec in schema.get("sections", []):
        sec_fields_out: list[dict[str, Any]] = []
        for fld in sec.get("fields", []):
            key = str(fld.get("key") or "")
            if not key:
                continue
            total_fields += 1
            val = str(resolved.get(key) or "").strip()
            if val:
                filled_count += 1
            sec_fields_out.append(
                {
                    "key": key,
                    "label": str(fld.get("label") or key),
                    "value": val,
                    "type": str(fld.get("type") or "text"),
                    "auto_propagated": key in auto_propagated,
                }
            )
        sections_out.append(
            {
                "title": str(sec.get("title") or "Section"),
                "filled_count": sum(1 for f in sec_fields_out if f["value"]),
                "total_count": len(sec_fields_out),
                "fields": sec_fields_out,
            }
        )

    vote_rows = _collect_grant_vote_rows(resolved) if did == "FORM-RMC-073" else []
    gantt_items = parse_gantt_milestones(resolved.get("gantt_milestones_rows", "")) if did == "FORM-RMC-073" else []
    co_researchers = _parse_pipe_table_rows(resolved.get("co_researchers_rows", ""), 3) if did == "FORM-RMC-073" else []
    grant_track = _parse_pipe_table_rows(resolved.get("grant_track_rows", ""), 6) if did == "FORM-RMC-073" else []
    publications = _parse_pipe_table_rows(resolved.get("publication_rows", ""), 3) if did == "FORM-RMC-073" else []

    appendix_included = did == "FORM-RMC-073" and resolved.get("include_full_appendix", "") != "Form Only (Sections A–H)"

    return {
        "doc_id": did,
        "form_code": str(schema.get("form_code") or did),
        "title": str(schema.get("title") or did),
        "subtitle": str(schema.get("subtitle") or ""),
        "department": str(schema.get("department") or "Universiti Utara Malaysia"),
        "is_grant_proposal": did == "FORM-RMC-073",
        "appendix_included": appendix_included,
        "filled_count": filled_count,
        "total_fields": total_fields,
        "auto_propagated": auto_propagated,
        "requested_budget": str(resolved.get("requested_budget") or ""),
        "sections": sections_out,
        "tables": {
            "co_researchers": [
                {"no": i, "name": r[0], "staff_id": r[1], "next_leader": r[2]}
                for i, r in enumerate(co_researchers, start=1)
            ],
            "grant_track": [
                {"no": i, "title": r[0], "grant": r[1], "role": r[2], "start": r[3], "end": r[4], "status": r[5]}
                for i, r in enumerate(grant_track, start=1)
            ],
            "publications": [
                {"no": i, "title": r[0], "venue": r[1], "year": r[2]}
                for i, r in enumerate(publications, start=1)
            ],
            "gantt_milestones": gantt_items,
            "budget_votes": [
                {"vote": v_lbl, "details": v_det, "subtotal": v_sub}
                for v_lbl, v_det, v_sub in vote_rows
            ],
        },
        "resolved_values": resolved,
        "validation": validation,
    }


# Section E prose that Appendix A carries in full; with the appendix included, the form shows a summary.
SECTION_E_SUMMARY_KEYS = ("research_background", "research_objectives", "research_methodology", "expected_results")
SECTION_E_SUMMARY_CHARS = 160  # about 2 lines in the Section E box at 10pt
APPENDIX_A_POINTER = "(Full text in Appendix A / Teks penuh di Lampiran A)"


def summarise_for_form(text: str, max_chars: int = SECTION_E_SUMMARY_CHARS) -> str:
    """Opening sentences (or list items) up to max_chars plus a pointer to Appendix A.

    Never cuts inside a sentence or list item: the first one is kept whole even when longer.
    """
    text = text.strip()
    if len(text) <= max_chars:
        return text
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    is_list = len(lines) > 1
    units = lines if is_list else re.split(r"(?<=[.!?])\s+", text)
    joiner = "\n" if is_list else " "
    kept = [units[0]]
    for unit in units[1:]:
        if len(joiner.join([*kept, unit])) > max_chars:
            break
        kept.append(unit)
    if len(kept) == len(units):
        return text
    return f"{joiner.join(kept)}{joiner}{APPENDIX_A_POINTER}"


def fill_official_docx(
    original_path: str,
    doc_id: str,
    field_values: dict[str, str] | None = None,
) -> tuple[bytes, dict[str, Any]]:
    """Fill mapped (or dynamic MCP) fields directly into the official UUM .docx without altering its layout."""
    did = (doc_id or "").strip().upper()
    if not os.path.isfile(original_path) or not original_path.lower().endswith(".docx"):
        raise FileNotFoundError(f"Official .docx template not found: {original_path}")

    mapping = OFFICIAL_DOCX_MAPPINGS.get(did)
    fill_mode = "curated_mcp"
    if not mapping:
        _dyn_sections, dyn_mapping = build_dynamic_docx_schema_and_mapping(original_path)
        if not dyn_mapping:
            raise ValueError(f"Form {doc_id} has no fillable Word fields detected.")
        mapping = dyn_mapping
        fill_mode = "dynamic_mcp"

    resolved_values, auto_propagated = propagate_shared_form_values(did, field_values)

    with zipfile.ZipFile(original_path, "r") as zin:
        orig_doc_xml = zin.read("word/document.xml")

    root, ns_pairs, root_attrs = parse_docx_xml(orig_doc_xml)
    include_appendix = did == "FORM-RMC-073" and resolved_values.get("include_full_appendix", "") != "Form Only (Sections A–H)"
    form_values = resolved_values
    if include_appendix:
        form_values = {
            **resolved_values,
            **{
                k: summarise_for_form(str(resolved_values[k]))
                for k in SECTION_E_SUMMARY_KEYS
                if str(resolved_values.get(k) or "").strip()
            },
        }
    exec_report = apply_mapping_specs(root, mapping, form_values)

    if did in ("FORM-BEN-036", "FORM-RMC-060"):
        compact_bank_account_individu_layout(root, resolved_values)
    if did == "FORM-RMC-060":
        keep_heading_rows_with_next(
            root,
            # Not Bahagian D/E/F: those are RMC office-use regions and must stay byte-identical to the template.
            ("BAHAGIAN C", "PENGALAMAN KERJA", "KETERANGAN LAIN", "PENYOKONG", "MAKLUMAT KURSUS"),
        )

    appendix_appended = False
    if include_appendix:
        vote_rows = _collect_grant_vote_rows(resolved_values)
        appendix_appended = append_proposal_appendix_to_docx(root, resolved_values, vote_rows)

    new_doc_xml = serialize_docx_xml(root, ns_pairs, root_attrs)
    filled_bytes = rebuild_docx_zip(original_path, new_doc_xml)

    report: dict[str, Any] = {
        "filled": exec_report["filled"],
        "skipped": exec_report["skipped"],
        "fit_notices": exec_report.get("fit_notices", []),
        "auto_propagated": auto_propagated,
        "fill_mode": fill_mode,
        "appendix_appended": appendix_appended,
    }
    return filled_bytes, report


def create_word_mcp_server(
    root_dir: str,
    allowed_docs_dir: str,
    doc_registry_getter: Callable[[], dict[str, dict[str, Any]]],
    allow_disk_output: bool = False,
) -> WordMCPServer:
    """Factory creating a configured `WordMCPServer` wired to UUM's form schemas and OpenXML filler."""
    return WordMCPServer(
        root_dir=root_dir,
        allowed_docs_dir=allowed_docs_dir,
        doc_registry_getter=doc_registry_getter,
        schema_getter=lambda meta: get_form_template_schema(meta, root_dir=root_dir),
        fill_executor=fill_official_docx,
        allow_disk_output=allow_disk_output,
    )


def create_word_mcp_client(
    root_dir: str,
    allowed_docs_dir: str,
    doc_registry_getter: Callable[[], dict[str, dict[str, Any]]],
    allow_disk_output: bool = False,
) -> WordMCPClient:
    """Factory creating an in-process `WordMCPClient` backed by `WordMCPServer`."""
    server = create_word_mcp_server(
        root_dir=root_dir,
        allowed_docs_dir=allowed_docs_dir,
        doc_registry_getter=doc_registry_getter,
        allow_disk_output=allow_disk_output,
    )
    return WordMCPClient(server)


# ==============================================================================
# Safe AI Auto-Fill with Sensitive-ID Verification Guard
# ==============================================================================


def _is_sensitive_field(field: dict[str, Any]) -> bool:
    return bool(field.get("sensitive")) or bool(_SENSITIVE_KEY_RE.search(str(field.get("key") or "")))


def _verify_sensitive_value_in_context(val: str, context_text: str) -> bool:
    """Return True ONLY if the sensitive identifier literally appears in user's context_text."""
    v = (val or "").strip()
    ctx = context_text or ""
    if not v:
        return False
    digits = re.sub(r"\D+", "", v)
    is_number = bool(digits) and (re.sub(r"[^a-z0-9]", "", v.lower()) == digits or bool(_EXPLICIT_STAFF_ID_RE.match(v)))
    if is_number and len(digits) < 5:
        # A short bare number ("3 years") is no evidence of an ID: it must follow a Staff ID label.
        return any(m.group(1).lstrip("0") == digits.lstrip("0") for m in _EXPLICIT_STAFF_ID_RE.finditer(ctx))
    if re.search(rf"(?<!\w){re.escape(v)}(?!\w)", ctx, re.IGNORECASE):
        return True
    # Same digits written with or without hyphens (900101-02-1234), never digits scattered across the text.
    return is_number and any(run.replace("-", "") == digits for run in re.findall(r"\d(?:-?\d)*", ctx))


_EXPLICIT_STAFF_ID_RE = re.compile(
    r"""["']?(?:staff[\s_]*id|id[\s_]*staf|(?:no\.?|nombor)[\s_]*(?:pekerja|perkerja|per\.?|staf|kakitangan)|nopkj)["']?\s*[:=#-]?\s*["']?(\d{1,10})\b""",
    re.IGNORECASE,
)
_EXPLICIT_UUM_EMAIL_RE = re.compile(r"\b([A-Za-z0-9._%+-]+@(?:[A-Za-z0-9-]+\.)*uum\.edu\.my)\b", re.IGNORECASE)
_EXPLICIT_IC_RE = re.compile(r"\b(\d{6}-\d{2}-\d{4})\b")
_EXPLICIT_OFFICE_PHONE_RE = re.compile(r"\b(04-?928\d{4})\b")
_EXPLICIT_MOBILE_PHONE_RE = re.compile(r"\b(01\d-?\d{7,8})\b")


def _extract_explicit_fields_regex(field_by_key: dict[str, dict[str, Any]], context_text: str) -> dict[str, str]:
    """Deterministically extract explicit labeled identifiers (Staff ID, UUM email, phone, IC)."""
    out: dict[str, str] = {}
    sid_m = _EXPLICIT_STAFF_ID_RE.search(context_text)
    if sid_m:
        sid_val = sid_m.group(1).strip()
        if "staff_id" in field_by_key:
            out["staff_id"] = sid_val
        else:
            for k, fld in field_by_key.items():
                if fld.get("staff_id_lookup"):
                    out[k] = sid_val
                    break

    email_m = _EXPLICIT_UUM_EMAIL_RE.search(context_text)
    if email_m:
        em = email_m.group(1).strip()
        if "email" in field_by_key:
            out["email"] = em
        elif "pi_email" in field_by_key:
            out["pi_email"] = em

    ic_m = _EXPLICIT_IC_RE.search(context_text)
    if ic_m:
        if "ic_no" in field_by_key:
            out["ic_no"] = ic_m.group(1)
        elif "bank_ic_no" in field_by_key:
            out["bank_ic_no"] = ic_m.group(1)

    off_m = _EXPLICIT_OFFICE_PHONE_RE.search(context_text)
    if off_m and "office_phone" in field_by_key:
        out["office_phone"] = off_m.group(1)

    mob_m = _EXPLICIT_MOBILE_PHONE_RE.search(context_text)
    if mob_m and "phone" in field_by_key:
        out["phone"] = mob_m.group(1)

    return out


def _parse_json_object(raw_text: str) -> dict[str, Any]:
    cleaned = _strip_reasoning_tags(raw_text or "")
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned.strip())
    if not cleaned:
        return {}
    try:
        obj = json.loads(cleaned)
        return obj if isinstance(obj, dict) else {}
    except json.JSONDecodeError:
        m = re.search(r"\{[\s\S]*\}", cleaned)
        if m:
            try:
                obj = json.loads(m.group(0))
                return obj if isinstance(obj, dict) else {}
            except json.JSONDecodeError:
                return {}
    return {}


def _call_autofill_llm(ai_provider: AIProvider, sys_prompt: str, user_prompt: str) -> str:
    """Query Gemini or Groq for JSON field extraction, respecting Gemini quota cooldown.

    With AI_PRIMARY_PROVIDER=ollama the notes (often a CV) stay on this machine: only Ollama is asked.
    """
    if ai_provider.primary_provider == "ollama":
        try:
            res = requests.post(
                f"{ai_provider.ollama_url}/api/chat",
                json={
                    "model": ai_provider.ollama_chat_model,
                    "stream": False,
                    "format": "json",
                    "messages": [{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_prompt}],
                    "options": {"num_ctx": ai_provider.ollama_num_ctx, "temperature": 0.1},
                },
                timeout=ai_provider.ollama_timeout,
            )
            if res.status_code == 200:
                return str((res.json().get("message") or {}).get("content") or "")
            logger.warning(f"Ollama autofill returned status {res.status_code}")
        except (requests.RequestException, ValueError) as exc:
            logger.warning(f"Ollama autofill failed: {exc}")
        return ""
    try_groq_first = (
        ai_provider.primary_provider == "groq"
        or (bool(ai_provider.groq_key) and ai_provider._is_gemini_cooling_down())
        or not ai_provider.gemini_key
    )

    providers_order = ["groq", "gemini"] if try_groq_first else ["gemini", "groq"]
    for prov in providers_order:
        if prov == "gemini" and ai_provider.gemini_key and not ai_provider._is_gemini_cooling_down():
            for model in ai_provider._get_gemini_models()[:2]:
                try:
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={ai_provider.gemini_key}"
                    gen_cfg: dict[str, Any] = {
                        "temperature": 0.1,
                        "maxOutputTokens": 4096,
                        "responseMimeType": "application/json",
                    }
                    if "2.5" in model:
                        gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}
                    res = requests.post(
                        url,
                        json={"contents": [{"parts": [{"text": f"{sys_prompt}\n\n{user_prompt}"}]}], "generationConfig": gen_cfg},
                        timeout=18,
                    )
                    if res.status_code == 200:
                        cands = res.json().get("candidates", [])
                        if cands:
                            parts = cands[0].get("content", {}).get("parts", [])
                            txt = "".join(p.get("text", "") for p in parts if not p.get("thought", False))
                            if txt.strip():
                                return txt
                    elif res.status_code == 429 and ai_provider.groq_key:
                        ai_provider._mark_gemini_quota_exceeded()
                        break
                except (requests.RequestException, ValueError, KeyError) as exc:
                    logger.debug(f"Gemini autofill ({model}) skipped: {exc}")
        elif prov == "groq" and ai_provider.groq_key:
            for model in ai_provider._get_groq_models()[:2]:
                try:
                    res = requests.post(
                        "https://api.groq.com/openai/v1/chat/completions",
                        headers={"Authorization": f"Bearer {ai_provider.groq_key}", "Content-Type": "application/json"},
                        json={
                            "model": model,
                            "messages": [{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_prompt}],
                            "temperature": 0.1,
                            "max_tokens": 4096,
                        },
                        timeout=20,
                    )
                    if res.status_code == 200:
                        raw = str(res.json().get("choices", [{}])[0].get("message", {}).get("content", ""))
                        if raw.strip():
                            return raw
                except (requests.RequestException, ValueError, KeyError) as exc:
                    logger.debug(f"Groq autofill ({model}) skipped: {exc}")
    return ""


_FENCED_AUTOFILL_JSON_RE = re.compile(r"```(?:json|autofill)?\s*(\{[\s\S]*?\})\s*```", re.IGNORECASE)


def _validate_and_merge_autofill_candidates(
    parsed: dict[str, Any],
    field_by_key: dict[str, dict[str, Any]],
    ctx: str,
    dest: dict[str, str],
    skip_keys: set[str] | None = None,
) -> int:
    """Validate candidate field mappings against schema options, vote math, and sensitive-ID presence."""
    from src.uum_experts import extract_staff_id_token

    added = 0
    for k, raw_v in parsed.items():
        if k not in field_by_key or raw_v is None or (skip_keys and k in skip_keys):
            continue
        fld = field_by_key[k]
        if fld.get("readonly") or fld.get("autofill") is False:
            continue
        if isinstance(raw_v, list):
            raw_str = "\n".join(str(item).strip() for item in raw_v if item is not None and str(item).strip())
        else:
            raw_str = str(raw_v)
        val_str = clean_xml_text(raw_str).strip()
        if not val_str:
            continue
        if _is_sensitive_field(fld) and not _verify_sensitive_value_in_context(val_str, ctx):
            continue
        if k in _GRANT_VOTE_KEYS and not ((extract_vote_subtotal(val_str) or 0) > 0 and _vote_arithmetic_ok(val_str)):
            continue
        allowed_opts = fld.get("options")
        if isinstance(allowed_opts, list) and val_str not in allowed_opts:
            continue
        if k == "staff_id" or fld.get("staff_id_lookup"):
            norm_sid = extract_staff_id_token(val_str)
            if norm_sid:
                val_str = norm_sid
        dest[k] = val_str[:3000]
        added += 1
    return added


def _extract_structured_autofill_json(field_by_key: dict[str, dict[str, Any]], context_text: str) -> dict[str, str]:
    """Deterministically extract validated fields from a raw JSON object or fenced ```json Auto-Fill block."""
    candidates: list[str] = [m.group(1) for m in _FENCED_AUTOFILL_JSON_RE.finditer(context_text)]
    stripped = context_text.strip()
    if stripped.startswith("{") and stripped.endswith("}"):
        candidates.append(stripped)

    out: dict[str, str] = {}
    for raw_block in candidates:
        try:
            obj = json.loads(raw_block)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            _validate_and_merge_autofill_candidates(obj, field_by_key, context_text, out)
    return out


def autofill_form_fields(
    ai_provider: AIProvider,
    schema: dict[str, Any],
    context_text: str,
    only_keys: list[str] | None = None,
) -> dict[str, str]:
    """Safely map user chat/CV/proposal notes into form fields without ever inventing personal/financial IDs.

    only_keys limits every step (model, regex, UUM Experts) to those fields, for a per-field "Draft with AI".
    """
    from src.uum_experts import resolve_uum_expert_identity

    ctx = (context_text or "").strip()
    if not ctx:
        return {}

    all_fields: list[dict[str, Any]] = []
    for sec in schema.get("sections", []):
        for fld in sec.get("fields", []):
            if only_keys is None or fld.get("key") in only_keys:
                all_fields.append(fld)
    if not all_fields:
        return {}

    field_by_key = {str(f["key"]): f for f in all_fields}
    safe_out: dict[str, str] = _extract_explicit_fields_regex(field_by_key, ctx)
    structured_out = _extract_structured_autofill_json(field_by_key, ctx)
    safe_out.update(structured_out)

    editable_fields = [f for f in all_fields if not f.get("readonly")]
    required_editable_keys = [str(f["key"]) for f in editable_fields if f.get("required")]
    structured_complete = bool(structured_out) and (
        len(structured_out) >= max(3, len(editable_fields) // 2)
        or (bool(required_editable_keys) and all(k in structured_out for k in required_editable_keys))
        or all(str(f["key"]) in structured_out for f in editable_fields)
    )

    if not structured_complete and (
        ai_provider.gemini_key or ai_provider.groq_key or ai_provider.primary_provider == "ollama"
    ):
        field_specs = []
        for fld in all_fields:
            spec = f'- "{fld["key"]}": {fld["label"]}'
            if fld.get("placeholder"):
                spec += f" (format: {fld['placeholder']})"
            if fld.get("options"):
                non_empty_opts = [o for o in fld["options"] if o]
                spec += f" (Allowed options: {non_empty_opts})"
            if _is_sensitive_field(fld):
                spec += ' [SENSITIVE: MUST return "" unless explicitly stated verbatim in USER NOTES]'
            field_specs.append(spec)

        sys_prompt = (
            "You extract and draft form field values for an official Universiti Utara Malaysia (UUM) MS Word form.\n"
            "CRITICAL SAFETY RULES:\n"
            "1. NEVER invent, guess, or placeholder-fill personal or financial identifiers (IC No., Passport, Staff ID, Matric No., Phone, Email, Bank Account, S/O Code). "
            'Leave them as "" unless the exact value is explicitly written in the USER NOTES.\n'
            "2. For descriptive/research/proposal/budget textareas, draft concise, professional academic content grounded strictly in USER NOTES.\n"
            "3. For multi-row pipe-delimited fields (e.g., co_researchers_rows, grant_track_rows, publication_rows, cv_education_rows), format 1 row per line using ' | ' between columns.\n"
            '4. If a field has Allowed options, pick the closest exact option string or "".\n'
            "5. Budget vote fields (vote_*): write each item as '<item> x <qty> x RM <rate> x <duration> = RM <subtotal>' using ONLY items, quantities and rates written in USER NOTES; "
            "never invent a rate. If the notes give only an amount, write '<item> = RM <amount>'. For several items use one line each and end with 'Total = RM <sum>'. "
            'Return "" for any vote the notes do not mention.\n'
            "6. Output ONLY a valid JSON object mapping field keys to string values."
        )
        user_prompt = (
            f"Form: {schema.get('title')} ({schema.get('form_code')})\n"
            f"Fields:\n" + "\n".join(field_specs) + "\n\n"
            f"USER NOTES / CV / PROPOSAL CONTEXT:\n{ctx}\n\n"
            "Return JSON object:"
        )

        raw_json = _call_autofill_llm(ai_provider, sys_prompt, user_prompt)
        parsed = _parse_json_object(raw_json)
        _validate_and_merge_autofill_candidates(
            parsed,
            field_by_key,
            ctx,
            safe_out,
            skip_keys=set(structured_out.keys()),
        )

    # Enrich missing Staff ID and lecturer metadata from UUM Experts when unambiguous
    enrich_keys = (
        "staff_id",
        "leader_name",
        "pi_name",
        "school",
        "position",
        "office_phone",
        "email",
        "pi_email",
        "grant_track_rows",
        "publication_rows",
    )
    has_researcher_fields = any(k in field_by_key for k in ("staff_id", "leader_name", "pi_name"))
    needs_expert_enrich = any(k in field_by_key and not safe_out.get(k) for k in enrich_keys)
    if has_researcher_fields and needs_expert_enrich:
        cand_sid = safe_out.get("staff_id", "")
        cand_email = safe_out.get("email") or safe_out.get("pi_email") or ""
        cand_name = safe_out.get("leader_name") or safe_out.get("pi_name") or ""
        if cand_sid or cand_email or cand_name:
            prof = resolve_uum_expert_identity(staff_id=cand_sid, email=cand_email, name=cand_name)
            if prof and isinstance(prof.get("form_values"), dict):
                fv = prof["form_values"]
                for k in enrich_keys:
                    if k not in field_by_key or safe_out.get(k):
                        continue
                    v = str(fv.get(k) or "").strip()
                    if not v:
                        continue
                    allowed_opts = field_by_key[k].get("options")
                    if isinstance(allowed_opts, list) and v not in allowed_opts:
                        continue
                    safe_out[k] = v[:3000]

    return safe_out


_UPLOAD_MAX_BYTES = 10 * 1024 * 1024  # 10 MB cap for uploaded CV / Resume / Proposal files
_ALLOWED_UPLOAD_EXTS = {".pdf", ".docx", ".txt", ".md"}


def _extract_docx_bytes_text(content_bytes: bytes) -> str:
    """Extract clean readable text (paragraphs + table rows) from an uploaded .docx file."""
    import io

    with zipfile.ZipFile(io.BytesIO(content_bytes), "r") as zf:
        if "word/document.xml" not in zf.namelist():
            raise ValueError("Uploaded .docx file is missing word/document.xml.")
        doc_xml = zf.read("word/document.xml")

    root, _ns, _attrs = parse_docx_xml(doc_xml)
    body = root.find(f"{W}body")
    container = body if body is not None else root

    lines: list[str] = []
    for child in container:
        if child.tag == f"{W}p":
            txt = re.sub(r"\s+", " ", "".join(t.text or "" for t in child.iter(f"{W}t"))).strip()
            if txt:
                lines.append(txt)
        elif child.tag == f"{W}tbl":
            for tr in child.findall(f"{W}tr"):
                cells = [
                    re.sub(r"\s+", " ", "".join(t.text or "" for t in tc.iter(f"{W}t"))).strip()
                    for tc in tr.findall(f"{W}tc")
                ]
                non_empty = [c for c in cells if c]
                if non_empty:
                    lines.append(" | ".join(non_empty))
    return "\n".join(lines)


def _extract_pdf_bytes_text(content_bytes: bytes) -> str:
    """Extract text from an uploaded PDF via pdftotext (with 2-page OCR fallback for scanned CVs)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        pdf_path = os.path.join(tmpdir, "upload.pdf")
        with open(pdf_path, "wb") as f:
            f.write(content_bytes)

        text = ""
        try:
            proc = subprocess.run(
                ["pdftotext", "-layout", pdf_path, "-"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=15,
            )
            if proc.returncode == 0:
                text = proc.stdout.decode("utf-8", errors="ignore")
        except (subprocess.SubprocessError, OSError) as exc:
            logger.debug(f"pdftotext failed on uploaded PDF: {exc}")

        if len(text.strip()) < 40:
            # Scanned PDF fallback: OCR first 2 pages cleanly
            img_prefix = os.path.join(tmpdir, "page")
            try:
                subprocess.run(
                    ["pdftoppm", "-png", "-r", "150", "-f", "1", "-l", "2", pdf_path, img_prefix],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=20,
                )
                ocr_parts: list[str] = []
                for img_name in sorted(os.listdir(tmpdir)):
                    if not img_name.endswith(".png"):
                        continue
                    ocr_proc = subprocess.run(
                        ["tesseract", os.path.join(tmpdir, img_name), "stdout"],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        timeout=20,
                    )
                    if ocr_proc.returncode == 0:
                        ocr_parts.append(ocr_proc.stdout.decode("utf-8", errors="ignore"))
                if ocr_parts:
                    text = "\n".join(ocr_parts)
            except (subprocess.SubprocessError, OSError) as exc:
                logger.debug(f"OCR fallback skipped on uploaded PDF: {exc}")

    return text


def extract_uploaded_document_text(
    filename: str,
    content_bytes: bytes,
    max_chars: int = 12000,
) -> dict[str, Any]:
    """Extract plain text from a user-uploaded CV, Resume, or Proposal (.pdf, .docx, .txt, .md)."""
    safe_name = os.path.basename((filename or "document.txt").strip())
    ext = os.path.splitext(safe_name)[1].lower()
    if ext not in _ALLOWED_UPLOAD_EXTS:
        raise ValueError("Unsupported file type. Please upload a PDF (.pdf), Word (.docx), or text (.txt) file.")
    if not content_bytes:
        raise ValueError("Uploaded file is empty.")
    if len(content_bytes) > _UPLOAD_MAX_BYTES:
        raise ValueError("Uploaded file exceeds the 10 MB size limit.")

    if ext == ".pdf":
        if not content_bytes.startswith(b"%PDF"):
            raise ValueError("Invalid PDF file header.")
        raw_text = _extract_pdf_bytes_text(content_bytes)
    elif ext == ".docx":
        try:
            raw_text = _extract_docx_bytes_text(content_bytes)
        except (zipfile.BadZipFile, ValueError) as exc:
            raise ValueError(f"Could not read .docx file: {exc}") from exc
    else:
        raw_text = content_bytes.decode("utf-8", errors="replace")

    cleaned = clean_xml_text(raw_text)
    # Normalize blank lines while keeping structure readable for LLM extraction
    cleaned = re.sub(r"\r\n?", "\n", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    if not cleaned:
        raise ValueError("No readable text could be extracted from this file. Try a text-based PDF, DOCX, or TXT.")

    truncated = len(cleaned) > max_chars
    final_text = cleaned[:max_chars].strip()
    return {
        "filename": safe_name,
        "char_count": len(final_text),
        "truncated": truncated,
        "text": final_text,
    }
