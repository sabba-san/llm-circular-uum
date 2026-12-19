#!/usr/bin/env python3
"""
UUM Circular & Project Document Intelligence Assistant (Phase 3)
Interactive Query CLI with Hybrid Retrieval (BM25 + Semantic Vector Search)
"""

import os
import json
import re
import sqlite3
import logging
import math
import threading
from typing import Any
import numpy as np
from src.ai_provider import (
    OFFLINE_PROVIDER_NAME,
    AIProvider,
    Citation,
    extract_citations,
    find_root_dir,
    is_abstention_response,
    is_english_query,
    load_env,
    page_as_int,
    reconcile_citation_pages,
)
from src.db import get_sqlite_path

load_env()
logger = logging.getLogger("SearchEngine")

ROOT_DIR = find_root_dir()
SQLITE_DB = get_sqlite_path()
CONVERTED_FORMS_PREFIX = "circular_forms/.word_converted/"


def converted_docx_rel_path(rel_path: str) -> str:
    """Where scripts/convert_forms_to_docx.py keeps the fillable Word copy of a .pdf/.doc form."""
    return CONVERTED_FORMS_PREFIX + rel_path.removeprefix("circular_forms/") + ".docx"


def fillsheet_docx_rel_path(rel_path: str) -> str:
    """Where scripts/convert_forms_to_docx.py keeps the re-typed fill-in sheet of a scanned/image/Excel form."""
    return CONVERTED_FORMS_PREFIX + rel_path.removeprefix("circular_forms/") + ".fillsheet.docx"


def overlay_json_rel_path(rel_path: str) -> str:
    """Where scripts/convert_forms_to_docx.py keeps the original-layout field map (src/form_overlay.py)."""
    return CONVERTED_FORMS_PREFIX + rel_path.removeprefix("circular_forms/") + ".overlay.json"


def excel_cellmap_rel_path(rel_path: str) -> str:
    """Where original-layout Excel cellmaps live (`<name>.xlsx.cellmap.json`, normalizing .xls -> .xlsx)."""
    norm = re.sub(r"\.xls$", ".xlsx", rel_path.removeprefix("circular_forms/"), flags=re.IGNORECASE)
    return CONVERTED_FORMS_PREFIX + norm + ".cellmap.json"

ENGLISH_TO_MALAY_EXPANSION = {
    "gra": ["gra", "pembantu", "penyelidik", "siswazah", "lantikan", "rmc008"],
    "graduate": ["siswazah", "pembantu", "penyelidik"],
    "research": ["penyelidikan", "geran", "projek", "rmc"],
    "assistant": ["pembantu", "penyelidik", "ra", "gra", "lantikan"],
    "appoint": ["lantikan", "permohonan", "syarat", "vot"],
    "appointment": ["lantikan", "permohonan", "syarat", "vot"],
    "claim": ["tuntutan", "kadar", "bayaran"],
    "claims": ["tuntutan", "kadar", "bayaran"],
    "travel": ["perjalanan", "perbatuan", "elaun", "tambang", "wp1.4", "lojing"],
    "mileage": ["perbatuan", "perjalanan", "kenderaan", "kereta", "motosikal", "wp1.4"],
    "perbatuan": ["mileage", "perjalanan", "kenderaan", "kereta", "motosikal", "wp1.4"],
    "lodging": ["lojing", "penginapan", "hotel", "wp1.4"],
    "lojing": ["lodging", "penginapan", "hotel", "wp1.4"],
    "hotel": ["penginapan", "sewa", "bayaran", "lojing", "wp1.4"],
    "penginapan": ["hotel", "lodging", "lojing", "sewa", "bayaran", "wp1.4"],
    "ceiling": ["maksimum", "kadar", "penginapan"],
    "peninsular": ["semenanjung", "malaysia"],
    "appendix": ["lampiran", "borang"],
    "appendices": ["lampiran", "borang"],
    "sspa": ["sspa", "ssm", "gred", "kesetaraan", "wp1.4"],
    "ssm": ["ssm", "sspa", "gred", "kesetaraan", "wp1.4"],
    "wp1": ["wp1.4", "pekeliling", "perjalanan", "elaun"],
    "pb10": ["10/2026", "wp1.4", "bendahari", "perjalanan"],
    "speaker": ["penceramah", "saguhati", "pensyarah"],
    "external": ["luar", "swasta", "agensi"],
    "honorarium": ["saguhati", "kadar", "bayaran", "penceramah", "pensyarah"],
    "asset": ["aset", "harta", "kew.pa"],
    "disposal": ["pelupusan", "lupus", "hapuskira", "kew.pa"],
    "pelupusan": ["disposal", "lupus", "hapuskira", "kew.pa"],
    "lupus": ["pelupusan", "disposal", "hapuskira"],
    "procurement": ["perolehan", "pesanan", "pembekal"],
    "quotation": ["sebutharga", "tender", "perolehan"],
    "tender": ["tender", "sebutharga", "perolehan"],
    "salary": ["gaji", "upah", "elaun"],
    "early": ["awal", "balik"],
    "late": ["lewat"],
    "office": ["pejabat"],
    "part": ["sambilan", "partime"],
    "allowance": ["elaun", "upah", "vot"],
    "medical": ["rawatan", "perubatan", "klinik"],
    "conference": ["persidangan", "seminar", "bengkel"],
    "consultancy": ["perundingan", "raiis"],
    "advance": ["pendahuluan", "diri", "kad", "kredit", "korporat"],
    "cash": ["wang", "runcit", "panjar", "tunai"],
    "corporate": ["korporat", "kad", "kredit", "pendahuluan"],
    "korporat": ["corporate", "kad", "kredit"],
    "card": ["kad", "kredit", "korporat"],
    "kad": ["card", "kredit", "korporat"],
    "settlement": ["bayaran", "pelarasan", "pendahuluan"],
    "raiis": ["raiis", "rmc", "001", "pendaftaran", "3p"],
    "3p": ["3p", "pengurusan", "penyelidikan", "senat", "rmc"],
    "form": ["borang"],
    "forms": ["borang"],
    "intention": ["intent", "intention", "submission", "proposal", "ahsgs"],
    "rules": ["garis", "panduan", "pekeliling", "syarat"],
    "requirement": ["syarat", "kelayakan"],
    "requirements": ["syarat", "kelayakan"],
    "bursar": ["bendahari", "bursar"],
    "bendahari": ["bursar", "bendahari"],
    "circular": ["pekeliling", "circular"],
    "pekeliling": ["circular", "pekeliling"],
    "budget": ["belanjawan", "peruntukan", "kawalan"],
    "expenditure": ["perbelanjaan", "penjimatan", "kawalan"],
    "saving": ["penjimatan", "kawalan"],
    "meal": ["jamuan", "makan", "keraian"],
    "refreshment": ["jamuan", "keraian", "makan"],
    "emolumen": ["emolument", "emolumen", "gaji"],
    "emolument": ["emolumen", "emolument", "gaji"],
    "pelawat": ["visiting", "pelawat"],
    "visiting": ["pelawat", "visiting"],
    "scholars": ["pensyarah", "scholars"],
    "grant": ["geran", "dana"],
    "geran": ["grant", "geran"],
    "elective": ["elektif", "bebas"],
    "elektif": ["elective", "elektif"],
    # Academic & College Handbooks Expansion
    "handbook": ["panduan", "akademik", "buku"],
    "calendar": ["kalendar", "akademik", "semester", "sesi", "takwim"],
    "kalendar": ["calendar", "kalendar", "akademik", "takwim"],
    "takwim": ["calendar", "kalendar", "akademik", "semester"],
    "cuti": ["break", "semester", "holiday", "holidays"],
    "peperiksaan": ["examination", "exam", "final", "assessment"],
    "exam": ["examination", "peperiksaan", "final", "assessment"],
    "gugur": ["drop", "add", "course", "registration", "withdraw"],
    "tambah": ["add", "drop", "course", "registration"],
    "curriculum": ["kurikulum", "kursus", "struktur", "kredit", "teras", "elektif"],
    "credit": ["kredit", "jam", "kursus", "kad"],
    "credits": ["kredit", "jam", "kursus"],
    "graduation": ["pengijazahan", "bergraduat", "syarat", "taraf"],
    "undergraduate": ["sarjana", "muda", "prasiswazah", "ug"],
    "postgraduate": ["siswazah", "pascasiswazah", "sarjana", "phd", "doktor", "falsafah", "pg"],
    "internship": ["praktikum", "latihan", "industri", "pli"],
    "practicum": ["praktikum", "latihan", "industri", "majikan"],
    "praktikum": ["practicum", "praktikum", "employer", "employers"],
    "minor": ["minor", "elektif", "pendaftaran", "pertukaran", "registration"],
    "pendaftaran": ["registration", "register", "aplication", "daftar"],
    "pertukaran": ["change", "tukar", "pertukaran"],
    "thesis": ["tesis", "disertasi", "cadangan", "viva", "ahsgs", "gsgsg"],
    "dissertation": ["disertasi", "tesis", "viva"],
    "deferment": ["tangguh", "pengajian", "penangguhan"],
    "struktur": ["structure", "programme", "curriculum", "core"],
    "kursus": ["course", "courses", "curriculum", "structure"],
    "sarjana": ["bachelor", "master", "degree", "honours"],
    "muda": ["bachelor", "undergraduate", "honours"],
    "teknologi": ["technology", "information", "it", "multimedia"],
    "maklumat": ["information", "technology", "it"],
    "kepujian": ["honours", "hons", "bachelor"],
    "pengkomputeran": ["computing", "computer", "soc"],
    "komputer": ["computer", "computing", "soc"],
    "sains": ["science", "bsc", "bachelor"],
    # Cybersecurity (Global ACE) & CoPED Professional Certification Expansion
    "cybersecurity": ["cybersecurity", "cyber", "keselamatan", "siber", "global", "ace", "cisam", "coped", "soc"],
    "cyber": ["cybersecurity", "cyber", "keselamatan", "siber", "global", "ace", "cisam"],
    "siber": ["cybersecurity", "cyber", "keselamatan", "siber", "global", "ace", "cisam"],
    "keselamatan": ["security", "cybersecurity", "siber", "keselamatan", "global", "ace"],
    "ace": ["global", "ace", "cybersecurity", "cisam", "certification", "invigilation", "declaration"],
    "cisam": ["cisam", "global", "ace", "cybersecurity", "certification", "exam"],
    "invigilation": ["invigilation", "invigilator", "exam", "attendance", "global", "ace"],
    "capm": ["capm", "coped", "cohort", "training", "certification", "kpt", "kptip"],
    "coped": ["coped", "soc", "capm", "global", "ace", "strata", "kptip", "ptptn", "pelepasan"],
    "strata": ["strata", "persijilan", "skm", "coop", "coped"],
    "ptptn": ["ptptn", "pinjaman", "kptip", "tauliah", "industri", "profesional", "coped"],
    "kptip": ["kptip", "ptptn", "tauliah", "industri", "profesional", "coped", "capm"],
}

QUERY_STOPWORDS = {
    "what", "which", "where", "when", "who", "whom", "whose", "why", "how",
    "the", "and", "for", "are", "was", "were", "with", "that", "this", "these",
    "those", "from", "into", "about", "can", "could", "should", "would", "does",
    "did", "have", "has", "had", "not", "but", "you", "your", "please", "tell",
    "apakah", "bagaimana", "berapakah", "bilakah", "siapakah", "mengapakah",
    "yang", "dan", "untuk", "atau", "ini", "itu", "dari", "daripada", "dalam",
    "kepada", "pada", "bagi", "adalah", "ialah", "boleh", "perlu", "hendaklah",
    "saya", "kami", "kita", "mereka", "akan", "telah", "sudah", "tidak", "bukan",
}

GENERIC_FRAMING_TOKENS = {
    "proses", "prosedur", "borang", "diperlukan", "universiti", "uum", "cara",
    "langkah", "syarat", "panduan", "garis", "pekeliling", "dokumen", "rasmi",
    "maklumat", "permohonan", "process", "procedure", "form", "forms", "required",
    "university", "official", "get", "apply", "application", "steps", "rules",
    "requirements", "requirement", "guideline", "guidelines", "needed", "need", "want",
}

_FORM_GENERIC_PREFIX_RE = re.compile(
    r"^(?:senarai\s+semak\s*(?:&|dan)?\s*)?(?:borang\s+)?(?:permohonan\s+)?",
    re.IGNORECASE,
)


# University-wide forms that schools re-file under their own folders: same form, several copies.
# Checked by text overlap; "Pinjaman Peralatan" (TISSA vs SOG) is NOT here: those are different forms.
_CENTRAL_FORM_FAMILIES = {
    "cuti gantian": re.compile(r"cuti\s+gantian", re.IGNORECASE),
    "balik awal": re.compile(r"balik\s+awal", re.IGNORECASE),
    "masuk lewat": re.compile(r"masuk\s+lewat", re.IGNORECASE),
    "cuti haji": re.compile(r"cuti\s+haji", re.IGNORECASE),
    "kebajikan staf": re.compile(r"kebajikan\s+staf", re.IGNORECASE),
    "kenderaan sendiri": re.compile(r"kenderaan\s+sendiri", re.IGNORECASE),
    "penggantian kuliah": re.compile(r"pengesahan\s+penggantian\s+kuliah", re.IGNORECASE),
    "e-logbook": re.compile(r"acknowledgement.of.e.logbook", re.IGNORECASE),
}


def _central_form_family(meta: dict[str, Any]) -> str | None:
    """Family key when meta is a copy of a university-wide form, else None."""
    if meta.get("doc_type") not in ("admin_form", "college_form"):
        return None
    title = meta.get("title") or ""
    return next((fam for fam, pat in _CENTRAL_FORM_FAMILIES.items() if pat.search(title)), None)


def _mirror_rank(meta: dict[str, Any], school_match: bool = False) -> tuple[bool, bool, bool]:
    """Lower sorts first: the named school's copy, then the central office copy (FORM-*), then non-fillsheet."""
    return (
        not school_match,
        not str(meta.get("doc_id") or "").startswith("FORM-"),
        meta.get("converted_kind") == "fillsheet",
    )


# A chunk whose tail promises a list/table ("seperti berikut:", "as follows:") was cut before its content.
_TABLE_LEAD_IN_RE = re.compile(r"(seperti\s+berikut|sebagaimana\s+berikut|as\s+follows|the\s+following)\s*:?|:\s*$", re.IGNORECASE)


def _ends_with_lead_in(text: str) -> bool:
    """True when the last ~300 chars of a chunk introduce content that continues in the next chunk."""
    return bool(_TABLE_LEAD_IN_RE.search((text or "").rstrip()[-300:]))


def _next_chunk_id(chunk_id: str) -> str | None:
    """CHK-CIRC-BEN-080-011 -> CHK-CIRC-BEN-080-012 (same zero-padding); None when there is no counter."""
    m = re.match(r"^(.*-)(\d+)$", chunk_id or "")
    return f"{m.group(1)}{int(m.group(2)) + 1:0{len(m.group(2))}d}" if m else None


_FOLLOWUP_ATTRIBUTE_TOKENS = {
    "mana", "deadline", "deadlines", "rate", "rates", "fee", "fees", "tarikh",
    "kadar", "kelayakan", "eligibility", "signature", "signatures", "approval",
    "approvals", "kelulusan", "tandatangan", "document", "documents", "supporting",
    "sokongan", "detail", "details", "lanjut", "more", "else", "other", "lain",
    "amount", "jumlah", "duration", "tempoh", "status", "summary", "ringkasan",
    "submit", "submission", "hantar", "penghantaran", "sign", "explain", "elaborate",
    "jelaskan", "huraikan", "terangkan", "contoh", "example", "examples",
    "cost", "costs", "price", "limit", "limits", "maximum", "minimum",
}

_GENERIC_DEMONSTRATIVE_PHRASES_RE = re.compile(
    r"\b(?:universiti\s+ini|this\s+university|tahun\s+ini|this\s+year|"
    r"sesi\s+ini|this\s+session|semester\s+ini|this\s+semester|"
    r"hari\s+ini|masa\s+ini|ketika\s+ini|sistem\s+ini|kolej\s+ini|this\s+system)\b",
    re.IGNORECASE,
)
_ANAPHORA_PRONOUN_RE = re.compile(
    r"\b(this|that|these|those|it|its|them|their|above|same|ini|itu|tersebut|berkenaan|tadi)\b",
    re.IGNORECASE,
)
_CONTINUATION_OPENER_RE = re.compile(
    r"^(?:how\s+about|what\s+about|and\s+what|what\s+else|any\s+other|"
    r"tell\s+me\s+more|more\s+details|elaborate|explain\s+more|"
    r"bagaimana\s+pula|macam\s+mana\s+pula|apa\s+lagi|terangkan\s+lagi|jelaskan\s+lagi)\b",
    re.IGNORECASE,
)


_TITLE_ACRONYMS = {
    "uum", "icc", "rmc", "nda", "kkk", "qr", "abt", "ptj", "hea", "ra", "gra", "cas", "cob", "colgis",
    "sop", "phd", "ict", "juu", "cuic", "ace", "cpd", "mou", "moa", "kpt", "kpm", "jpa", "lhdn", "kwsp",
    "perkeso", "pdpa", "soc", "ben",
}
_TITLE_CONNECTORS = {"dan", "bagi", "di", "ke", "untuk", "atau", "yang", "of", "and", "the", "to", "for", "in", "on"}


def tidy_display_title(text: str | None) -> str:
    """Make tracker titles readable: de-slug, title-case all-lowercase text, and capitalise known acronyms."""
    raw = " ".join(str(text or "").split())
    if not raw:
        return ""
    # Slugs like "Persetujuan-Pencipta-Selain-Uum" join words with hyphens; codes like "FORM-RMC-073" do not match.
    if len(re.findall(r"(?<=[a-z])-(?=[A-Za-z])", raw)) >= 2:
        raw = re.sub(r"(?<=[a-z])-(?=[A-Za-z])", " ", raw)
    if raw == raw.lower():
        words = raw.split(" ")
        raw = " ".join(
            w if i > 0 and w in _TITLE_CONNECTORS else w[:1].upper() + w[1:] for i, w in enumerate(words)
        )
    raw = re.sub(r"[A-Za-z]+", lambda m: m.group(0).upper() if m.group(0).lower() in _TITLE_ACRONYMS else m.group(0), raw)
    return re.sub(r"\b([A-Za-z]{2})(?=\d)", lambda m: m.group(1).upper(), raw)


def _format_form_context(form_context: dict[str, Any] | None) -> str:
    """Short 'Form / Section / Fields' block (max 600 chars) for a question asked from inside Form Studio."""
    if not isinstance(form_context, dict) or not (form_context.get("doc_id") or form_context.get("form_code")):
        return ""
    title = str(form_context.get("form_title") or form_context.get("doc_id") or "").strip()
    code = str(form_context.get("form_code") or "").strip()
    lines = [f"Form: {title} ({code})" if code else f"Form: {title}"]
    if form_context.get("section_title"):
        lines.append(f"Section: {str(form_context['section_title']).strip()}")
    labels = [str(lbl).strip() for lbl in form_context.get("field_labels") or [] if str(lbl).strip()]
    if labels:
        lines.append("Fields: " + "; ".join(labels))
    return "\n".join(lines)[:600]


def _should_carry_previous_query(query: str, previous_query: str) -> bool:
    """Return True only when query is a genuine follow-up depending on previous_query."""
    q = (query or "").strip()
    prev = (previous_query or "").strip()
    if not q or not prev or q.lower() == prev.lower():
        return False

    # Rule A: Explicit new reference code or school target not in previous_query -> topic switch
    q_refs = set(_extract_reference_codes(q))
    prev_refs = set(_extract_reference_codes(prev))
    if q_refs and not (q_refs <= prev_refs):
        return False

    q_schools = _extract_school_targets(q)
    prev_schools = _extract_school_targets(prev)
    if q_schools and not (q_schools <= prev_schools):
        return False

    # Strip generic demonstratives ("universiti ini", "this year", etc.) before anaphora check
    q_no_generic_demo = _GENERIC_DEMONSTRATIVE_PHRASES_RE.sub(" ", q)
    has_anaphora = bool(_ANAPHORA_PRONOUN_RE.search(q_no_generic_demo))
    has_continuation = bool(_CONTINUATION_OPENER_RE.search(q))

    # Extract concrete topic groups, ignoring generic follow-up attribute tokens
    raw_groups = _extract_core_topic_groups(q_no_generic_demo)
    concrete_groups = [
        grp for grp in raw_groups
        if not (grp <= (_FOLLOWUP_ATTRIBUTE_TOKENS | QUERY_STOPWORDS | GENERIC_FRAMING_TOKENS))
    ]

    # Rule B: Lacks any standalone topic (e.g., "borang mana?", "what forms for that?", "deadlines for this?")
    if not concrete_groups:
        return True

    # Build previous-turn lexical set (raw tokens + cross-lingual expansions)
    prev_clean = re.sub(r"[^a-zA-Z0-9\s]", " ", prev.lower())
    prev_tokens = set(expand_query_tokens(prev)) | {
        w for w in prev_clean.split() if len(w) > 2 and w not in QUERY_STOPWORDS
    }
    has_topic_overlap = any(bool(grp & prev_tokens) for grp in concrete_groups)

    # Rule C: Concrete topic with overlap + anaphora/continuation -> genuine follow-up
    if has_topic_overlap and (has_anaphora or has_continuation):
        return True

    # Rule D: Short continuation fragment modifying a single aspect (e.g., "How about postgraduate?")
    if has_continuation and len(concrete_groups) == 1 and len(q.split()) <= 5:
        return True

    # Otherwise: concrete new topic with zero overlap -> topic switch (do NOT carry over)
    return False


def _extract_core_topic_groups(query: str) -> list[set[str]]:
    """Build synonym sets for distinctive (non-framing) topic words in the query."""
    clean = re.sub(r"[^a-zA-Z0-9\s]", " ", query.lower())
    raw_words = [w for w in clean.split() if len(w) > 2 and w not in QUERY_STOPWORDS]
    groups: list[set[str]] = []
    seen_roots: set[str] = set()
    for w in raw_words:
        if w in GENERIC_FRAMING_TOKENS or w in seen_roots:
            continue
        seen_roots.add(w)
        grp = {w}
        for syn in ENGLISH_TO_MALAY_EXPANSION.get(w, ()):
            for part in syn.split():
                if len(part) > 2 and part not in QUERY_STOPWORDS:
                    grp.add(part)
        groups.append(grp)
    return groups


def expand_query_tokens(query):
    """Expand query tokens deterministically with cross-lingual UUM domain keywords."""
    clean = re.sub(r"[^a-zA-Z0-9\s]", " ", query.lower())
    words = [w for w in clean.split() if len(w) > 2 and w not in QUERY_STOPWORDS]
    expanded = []
    seen = set()
    for w in words:
        if w not in seen:
            expanded.append(w)
            seen.add(w)
    for w in words:
        for syn in ENGLISH_TO_MALAY_EXPANSION.get(w, ()):
            for part in syn.split():
                if len(part) > 2 and part not in QUERY_STOPWORDS and part not in seen:
                    expanded.append(part)
                    seen.add(part)
    return expanded


def _extract_reference_codes(query):
    """Extract exact circular/form reference patterns such as '9/2026', '15/2015', 'RMC 008', 'ICC009', 'WP1.4'."""
    refs = []
    for m in re.finditer(r"\b(?!20\d{2}/20\d{2}\b)\d{1,2}/\d{4}\b", query):
        refs.append(m.group(0).lower())
    for m in re.finditer(r"\b(?:rmc|icc|kew\.pa|ben)\s*-?\s*\d{2,3}\b", query.lower()):
        code = re.sub(r"\s+", " ", m.group(0)).strip()
        refs.append(code)
    if re.search(r"\bwp\s*1\.4\b", query.lower()):
        refs.append("wp1.4")
    if re.search(r"\bpb\s*10(?:/2026|-2026)?\b", query.lower()):
        refs.append("10/2026")
    return list(dict.fromkeys(refs))


UUM_SCHOOL_PATTERNS: dict[str, re.Pattern[str]] = {
    "soc": re.compile(r"\bsoc\b|school of computing|pusat pengajian pengkomputeran", re.IGNORECASE),
    "smmtc": re.compile(r"\bsmmtc\b|school of multimedia|teknologi multimedia", re.IGNORECASE),
    "sapsp": re.compile(r"\bsapsp\b|applied psychology|psikologi gunaan|pembangunan sosial", re.IGNORECASE),
    "slcp": re.compile(r"\bslcp\b|school of languages|civilisation|pusat bahasa", re.IGNORECASE),
    "soe": re.compile(r"\bsoe\b|school of education|pusat pengajian pendidikan", re.IGNORECASE),
    "sqs": re.compile(r"\bsqs\b|quantitative sciences|sains kuantitatif", re.IGNORECASE),
    "scimpa": re.compile(r"\bscimpa\b|creative industry|industri kreatif", re.IGNORECASE),
    "sbm": re.compile(r"\bsbm\b|school of business management|pengurusan perniagaan", re.IGNORECASE),
    "sefb": re.compile(r"\bsefb\b|economics,\s*finance|ekonomi,\s*kewangan", re.IGNORECASE),
    "stml": re.compile(r"\bstml\b|technology management|pengurusan teknologi", re.IGNORECASE),
    "tissa": re.compile(r"\btissa\b|school of accountancy|perakaunan", re.IGNORECASE),
    "ibs": re.compile(r"\bibs\b|islamic business school|perniagaan islam", re.IGNORECASE),
    "nga": re.compile(r"\bnga\b|\bagn\b|national golf academy|akademi golf", re.IGNORECASE),
    "sol": re.compile(r"\bsol\b|school of law|pusat pengajian undang-undang", re.IGNORECASE),
    "sog": re.compile(r"\bsog\b|school of government|pusat pengajian kerajaan", re.IGNORECASE),
    "sois": re.compile(r"\bsois\b|international studies|pengajian antarabangsa", re.IGNORECASE),
    "sthem": re.compile(r"\bsthem\b|tourism,\s*hospitality|pelancongan", re.IGNORECASE),
}


def _extract_school_targets(query: str) -> set[str]:
    """Return the set of canonical UUM school codes explicitly referenced in a query."""
    targets: set[str] = set()
    for code, pat in UUM_SCHOOL_PATTERNS.items():
        if pat.search(query):
            targets.add(code)
    return targets


def _extract_chunk_schools(chunk: dict[str, Any]) -> set[str]:
    """Return the set of canonical UUM school codes associated with a chunk's metadata."""
    hay = f"{chunk.get('school') or ''} {chunk.get('department') or ''} {chunk.get('circular_ref_no') or ''}"
    matched: set[str] = set()
    for code, pat in UUM_SCHOOL_PATTERNS.items():
        if pat.search(hay):
            matched.add(code)
    return matched


def _extract_session_years(query: str) -> set[str]:
    """Extract normalized academic session tokens (e.g. '2026/2027' -> {'2026/2027', '26 27', '26/27'})."""
    tokens: set[str] = set()
    for m in re.finditer(r"\b20(\d{2})\s*[/\- ]\s*20(\d{2})\b", query):
        y1, y2 = m.group(1), m.group(2)
        tokens.update({f"20{y1}/20{y2}", f"20{y1}-20{y2}", f"20{y1} 20{y2}", f"{y1} {y2}", f"{y1}/{y2}"})
    for m in re.finditer(r"\b(2[0-9])\s*[/\-]\s*(2[1-9])\b", query):
        y1, y2 = m.group(1), m.group(2)
        tokens.update({f"20{y1}/20{y2}", f"20{y1}-20{y2}", f"20{y1} 20{y2}", f"{y1} {y2}", f"{y1}/{y2}"})
    return tokens

_VALID_SHORT_REF_RE = re.compile(
    r"\b(?:\d{1,2}/\d{4}|(?:rmc|icc|kew\.pa|ben|pg)\s*-?\s*\d{2,3}|pekeliling|borang|statut)\b",
    re.IGNORECASE,
)


_SYSTEM_DOMAIN_BLOCK_RE = re.compile(
    r"\b(?:grant|grants|geran|rmc|gra|ra|minor|hea|bendahari|bursar|travel|tuntutan|pelupusan|"
    r"aset|asset|pekeliling|circular|statut|statute|visa|sapsp|thesis|tesis|cuti|leave|elaun|"
    r"allowance|honorarium|saguhati|penceramah|speaker|borang\s+rmc|pg\d+|cform|cdoc|circ|"
    r"calendar|kalendar|exam|peperiksaan|registration|pendaftaran|transfer|pertukaran|latihan|"
    r"internship|practicum|praktikum|paten|patent|icc|juu|cas|cob|colgis|soc|smmtc|oyagsb|"
    r"cybersecurity|cyber|siber|global\s+ace|cisam|invigilation|coped|capm|kptip|ptptn|strata)\b",
    re.IGNORECASE,
)

_SYSTEM_IDENTITY_RE = re.compile(
    r"(?:uum\s+guide(?:\s*(?:&|and|n|dan)\s*forms?)?|llm[\s-]*uum|"
    r"\b(?:who|what)\s+are\s+you\b|\bwhat\s+can\s+you\s+do\b|"
    r"\bhow\s+(?:can|do)\s+(?:you\s+help|i\s+use\s+this)\b|"
    r"\b(?:what\s+is|tell\s+me\s+about|explain|about)\s+(?:this\s+)?(?:system|website|site|app|portal|platform|assistant|chatbot|tool)\b|"
    r"\b(?:siapa|siapakah)\s+(?:anda|kamu|awak)\b|"
    r"\b(?:apa|apakah)\s+(?:itu\s+)?(?:sistem|aplikasi|laman|portal)\s+ini\b|"
    r"\b(?:apa|apakah)\s+(?:fungsi|kegunaan)\s+(?:sistem|aplikasi|laman|portal)\b|"
    r"\bapa\s+yang\s+(?:anda|sistem\s+ini)\s+boleh\s+(?:bantu|buat)\b|"
    r"\bcara\s+(?:guna|menggunakan)\s+(?:sistem|aplikasi|laman)\b)",
    re.IGNORECASE,
)

_BARE_GREETING_RE = re.compile(
    r"^(?:hi+|hello+|hey+|helo+|hai+|assalamualaikum|salam(?:\s+sejahtera)?|"
    r"good\s+(?:morning|afternoon|evening)|selamat\s+(?:pagi|tengah\s*hari|petang|malam))"
    r"(?:\s+(?:there|uum|uum\s+guide|bot|assistant))?[\s!?.]*$",
    re.IGNORECASE,
)

_MALAY_SYSTEM_HINT_RE = re.compile(
    r"\b(?:assalamualaikum|salam|selamat|apakah|apa\s+itu|siapa|siapakah|bagaimana|"
    r"sistem\s+ini|aplikasi\s+ini|laman\s+ini|kegunaan|fungsi|boleh\s+bantu|cara\s+guna)\b",
    re.IGNORECASE,
)


def _is_system_about_query(query: str) -> bool:
    """Detect bare greetings and meta-questions about UUM Guide & Forms (LLM UUM) itself."""
    cleaned = re.sub(r"\s+", " ", (query or "").strip())
    if not cleaned or len(cleaned) > 160:
        return False
    if _BARE_GREETING_RE.match(cleaned):
        return True
    if _SYSTEM_DOMAIN_BLOCK_RE.search(cleaned):
        return False
    return bool(_SYSTEM_IDENTITY_RE.search(cleaned))


_TRAVEL_ALLOWANCE_QUERY_RE = re.compile(
    r"(?:\bperjalanan\b|\bperbatuan\b|\bmileage\b|\blojing\b|\blodging\b|"
    r"\bsewa\s+(?:penginapan|hotel)\b|\bhotel\s+(?:ceiling|rate|rates|allowance)\b|"
    r"\belaun\s+(?:makan|harian|perjalanan|lojing)\b|\bmeal\s+allowance\b|"
    r"\btravel\s+(?:allowance|claim|claims|rate|rates)\b|\btambang\s+gantian\b|"
    r"\bwp\s*1\.4\b|\bpb\s*10(?:/2026|-2026)?\b|\b10/2026\b|"
    r"\bofficial\s+(?:trip|duty|travel)\b|\bbertugas\s+rasmi\b|\btugas\s+rasmi\b)",
    re.IGNORECASE,
)
_NON_TRAVEL_POLICY_EXCLUSION_RE = re.compile(
    r"(?:\bjamuan\b|\bkeraian\b|\brefreshment\b|\brefreshments\b|"
    r"\bkegiatan\s+pelajar\b|\bstudent\s+activities\b|"
    r"\bpenceramah\b|\bfasilitator\b|\bspeaker\b|\bspeakers\b|"
    r"\bvot\s*21000\b|\bvote\s*21000\b)",
    re.IGNORECASE,
)


def _is_travel_allowance_query(query: str) -> bool:
    """Return True strictly for official travel/mileage/lodging/hotel/meal/WP1.4 queries (excluding jamuan/speaker/grant-vote queries)."""
    q = (query or "").strip()
    if not q or _NON_TRAVEL_POLICY_EXCLUSION_RE.search(q):
        return False
    return bool(_TRAVEL_ALLOWANCE_QUERY_RE.search(q))


def _classify_answer(provider_name: str, response_text: str, cited_indices: list[int]) -> str:
    """Classify a generated answer as answered | abstained | clarify | offline.

    A clarifying question (prompt rule: ask when programme/cohort/role is missing) carries no
    citations and no abstention phrase; it must not be shown to users as "not covered".
    """
    if provider_name == OFFLINE_PROVIDER_NAME:
        return "offline"
    if is_abstention_response(response_text, cited_indices=cited_indices):
        return "abstained"
    if not cited_indices:
        return "clarify" if "?" in response_text else "abstained"
    return "answered"


def _is_junk_chunk(chunk_text: str) -> bool:
    """Detect meaningless form-stub chunks (e.g. ':', 'e.g/cth :', '1 0 2 0 1 0 4') while keeping valid short headers."""
    text = (chunk_text or "").strip()
    if not text:
        return True
    if _VALID_SHORT_REF_RE.search(text):
        return False
    alnum_count = sum(1 for ch in text if ch.isalnum())
    if alnum_count < 15:
        return True
    alpha_words = re.findall(r"[A-Za-z]{3,}", text)
    if len(alpha_words) < 3 and len(text) < 45:
        return True
    return False


def cosine_similarity(v1, v2):
    """Compute cosine similarity between two float vectors."""
    dot = sum(a * b for a, b in zip(v1, v2, strict=False))
    norm1 = math.sqrt(sum(a * a for a in v1)) or 1.0
    norm2 = math.sqrt(sum(b * b for b in v2)) or 1.0
    return dot / (norm1 * norm2)

class UUMAssistant:
    def __init__(self):
        self.ai = AIProvider()
        self.db_url = os.environ.get("DATABASE_URL", "").strip()
        self.use_postgres = bool(self.db_url)
        self.pg_con = None
        self.sqlite_con = None
        self._lock = threading.RLock()
        self._local = threading.local()
        self._generation = 0
        self._vec_cache: dict[str, Any] | None = None

        if self.use_postgres:
            try:
                import psycopg2
                self.pg_con = psycopg2.connect(self.db_url)
            except (ImportError, OSError, RuntimeError) as exc:
                logger.warning(f"PostgreSQL unavailable ({exc}); falling back to SQLite.")
                self.use_postgres = False

        if not self.use_postgres:
            if not os.path.exists(SQLITE_DB):
                raise FileNotFoundError(f"Database not found at {SQLITE_DB}. Please run scripts/ingest.py first.")
            self.sqlite_con = self._open_sqlite_connection()
            self._db_mtime = os.path.getmtime(SQLITE_DB)
        else:
            self._db_mtime = 0.0

        self.doc_registry, self.forms_list = self._load_doc_registry()

    def _open_sqlite_connection(self) -> sqlite3.Connection:
        con = sqlite3.connect(SQLITE_DB, timeout=60.0)
        con.row_factory = sqlite3.Row
        return con

    def _get_sqlite_con(self) -> sqlite3.Connection | None:
        """Return a thread-local SQLite connection synced with the current DB generation."""
        if self.use_postgres or not os.path.exists(SQLITE_DB):
            return None
        self._ensure_fresh_sqlite()
        gen = self._generation
        local_con: sqlite3.Connection | None = getattr(self._local, "con", None)
        local_gen: int = getattr(self._local, "gen", -1)
        if local_con is None or local_gen != gen:
            if local_con is not None:
                try:
                    local_con.close()
                except sqlite3.Error as exc:
                    logger.debug(f"Error closing stale thread-local SQLite connection: {exc}")
            local_con = self._open_sqlite_connection()
            self._local.con = local_con
            self._local.gen = gen
        return local_con

    def _reconnect_sqlite(self):
        """Reconnect SQLite and reload registry/vector cache after schema/FTS rebuilds."""
        if self.use_postgres or not os.path.exists(SQLITE_DB):
            return
        with self._lock:
            self._generation += 1
            self._vec_cache = None
            local_con: sqlite3.Connection | None = getattr(self._local, "con", None)
            if local_con is not None:
                try:
                    local_con.close()
                except sqlite3.Error as exc:
                    logger.debug(f"Error closing thread-local SQLite connection: {exc}")
                self._local.con = None
            try:
                if self.sqlite_con:
                    self.sqlite_con.close()
            except sqlite3.Error as exc:
                logger.debug(f"Error closing previous SQLite connection: {exc}")
            self.sqlite_con = self._open_sqlite_connection()
            self._local.con = self.sqlite_con
            self._local.gen = self._generation
            self._db_mtime = os.path.getmtime(SQLITE_DB)
            self.doc_registry, self.forms_list = self._load_doc_registry()

    def _ensure_fresh_sqlite(self):
        """Refresh SQLite connection if the database file was updated on disk."""
        if self.use_postgres or not os.path.exists(SQLITE_DB):
            return
        current_mtime = os.path.getmtime(SQLITE_DB)
        if current_mtime != getattr(self, "_db_mtime", 0.0):
            self._reconnect_sqlite()

    def _load_vector_cache(self) -> dict[str, Any]:
        """Load and L2-normalize all SQLite chunk embeddings into an in-memory NumPy matrix."""
        with self._lock:
            if self._vec_cache is not None and self._vec_cache.get("mtime") == self._db_mtime:
                return self._vec_cache

            con = self._get_sqlite_con()
            if con is None:
                empty: dict[str, Any] = {
                    "mtime": self._db_mtime,
                    "chunk_ids": [],
                    "is_active": np.zeros(0, dtype=bool),
                    "matrix": np.zeros((0, 768), dtype=np.float32),
                    "meta": [],
                    "id_to_idx": {},
                }
                self._vec_cache = empty
                return empty

            cur = con.cursor()
            cur.execute("""
                SELECT chunk_id, circular_id, circular_ref_no, department, status, section_heading, page_number, chunk_text, required_forms,
                       doc_type, college, school, academic_level, academic_session, embedding_json
                FROM document_chunks
                WHERE embedding_json IS NOT NULL AND embedding_json != '';
            """)
            chunk_ids: list[str] = []
            is_active_list: list[bool] = []
            meta_list: list[dict[str, Any]] = []
            vec_rows: list[list[float]] = []
            id_to_idx: dict[str, int] = {}
            expected_dim: int | None = None

            for r in cur.fetchall():
                raw_emb = r["embedding_json"]
                if not raw_emb:
                    continue
                try:
                    vec = json.loads(raw_emb)
                except (ValueError, TypeError):
                    continue
                if not isinstance(vec, list) or not vec:
                    continue
                if expected_dim is None:
                    expected_dim = len(vec)
                elif len(vec) != expected_dim:
                    continue

                cid = r["chunk_id"]
                idx = len(chunk_ids)
                chunk_ids.append(cid)
                id_to_idx[cid] = idx
                is_active_list.append(r["status"] == "Active")
                vec_rows.append(vec)
                meta_list.append({
                    "chunk_id": cid,
                    "circular_id": r["circular_id"],
                    "circular_ref_no": r["circular_ref_no"],
                    "department": r["department"],
                    "status": r["status"],
                    "section_heading": r["section_heading"],
                    "page_number": r["page_number"],
                    "chunk_text": r["chunk_text"],
                    "required_forms": r["required_forms"],
                    "doc_type": r["doc_type"],
                    "college": r["college"],
                    "school": r["school"],
                    "academic_level": r["academic_level"],
                    "academic_session": r["academic_session"],
                })

            if vec_rows:
                mat = np.asarray(vec_rows, dtype=np.float32)
                norms = np.linalg.norm(mat, axis=1, keepdims=True)
                norms = np.where(norms == 0.0, 1.0, norms)
                mat = mat / norms
            else:
                mat = np.zeros((0, expected_dim or 768), dtype=np.float32)

            cache: dict[str, Any] = {
                "mtime": self._db_mtime,
                "chunk_ids": chunk_ids,
                "is_active": np.asarray(is_active_list, dtype=bool),
                "matrix": mat,
                "meta": meta_list,
                "id_to_idx": id_to_idx,
            }
            self._vec_cache = cache
            return cache

    def _load_doc_registry(self):
        """Build lookup dictionary mapping document/form IDs to file_path, format, and metadata."""
        registry: dict[str, dict[str, Any]] = {}
        forms_list: list[dict[str, Any]] = []
        if not self.sqlite_con:
            return registry, forms_list

        cur = self.sqlite_con.cursor()
        try:
            cur.execute("SELECT id, ref_no, title, department, category, effective_date, status, required_forms, file_path FROM circulars;")
            for r in cur.fetchall():
                fp = (r["file_path"] or "").replace("\\", "/")
                ext = os.path.splitext(fp)[1].lstrip(".").upper() or "PDF"
                registry[r["id"]] = {
                    "doc_id": r["id"],
                    "code": tidy_display_title(r["ref_no"]),
                    "title": tidy_display_title(r["title"]),
                    "department": r["department"],
                    "category": r["category"] or "Circular",
                    "session": r["effective_date"] or "",
                    "status": r["status"] or "Active",
                    "file_path": fp,
                    "file_format": ext,
                    "doc_type": "circular",
                    "college": r["department"],
                    "school": r["department"],
                    "academic_level": "University-Wide",
                }
        except sqlite3.OperationalError as exc:
            logger.debug(f"circulars table unavailable: {exc}")

        try:
            cur.execute("SELECT id, form_code, form_title, department, related_circular, project_activity_type, is_mandatory, file_path, file_format FROM required_documents_forms;")
            for r in cur.fetchall():
                fp = (r["file_path"] or "").replace("\\", "/")
                ext = (r["file_format"] or os.path.splitext(fp)[1].lstrip(".")).upper() or "PDF"
                entry = {
                    "doc_id": r["id"],
                    "code": tidy_display_title(r["form_code"]),
                    "title": tidy_display_title(r["form_title"]),
                    "department": r["department"],
                    "category": r["project_activity_type"] or "Admin Form",
                    "session": "Current",
                    "status": "Active",
                    "file_path": fp,
                    "file_format": ext,
                    "doc_type": "admin_form",
                    "college": r["department"],
                    "school": r["department"],
                    "academic_level": "Staff / Researcher",
                    "is_mandatory": r["is_mandatory"] or "Mandatory",
                }
                registry[r["id"]] = entry
                forms_list.append(entry)
        except sqlite3.OperationalError as exc:
            logger.debug(f"required_documents_forms table unavailable: {exc}")

        try:
            cur.execute("SELECT id, title, college, school, category, academic_level, academic_session, status, file_format, file_path FROM college_documents;")
            for r in cur.fetchall():
                fp = (r["file_path"] or "").replace("\\", "/")
                ext = (r["file_format"] or os.path.splitext(fp)[1].lstrip(".")).upper() or "PDF"
                registry[r["id"]] = {
                    "doc_id": r["id"],
                    "code": r["id"],
                    "title": tidy_display_title(r["title"]),
                    "department": f"{r['college']} — {r['school']}",
                    "category": r["category"] or "Academic Document",
                    "session": r["academic_session"] or "Current",
                    "status": r["status"] or "Active",
                    "file_path": fp,
                    "file_format": ext,
                    "doc_type": "college_doc",
                    "college": r["college"],
                    "school": r["school"],
                    "academic_level": r["academic_level"] or "All Levels",
                }
        except sqlite3.OperationalError as exc:
            logger.debug(f"college_documents table unavailable: {exc}")

        try:
            cur.execute("SELECT id, form_code, form_title, college, school, form_category, target_user, academic_session, file_format, file_path FROM college_forms;")
            for r in cur.fetchall():
                fp = (r["file_path"] or "").replace("\\", "/")
                ext = (r["file_format"] or os.path.splitext(fp)[1].lstrip(".")).upper() or "PDF"
                entry = {
                    "doc_id": r["id"],
                    "code": tidy_display_title(r["form_code"]),
                    "title": tidy_display_title(r["form_title"]),
                    "department": f"{r['college']} — {r['school']}",
                    "category": r["form_category"] or "College Form",
                    "session": r["academic_session"] or "Current",
                    "status": "Active",
                    "file_path": fp,
                    "file_format": ext,
                    "doc_type": "college_form",
                    "college": r["college"],
                    "school": r["school"],
                    "academic_level": r["target_user"] or "Student / Staff",
                    "is_mandatory": "Mandatory",
                }
                registry[r["id"]] = entry
                forms_list.append(entry)
        except sqlite3.OperationalError as exc:
            logger.debug(f"college_forms table unavailable: {exc}")

        # Point fillers at the Word copy, Excel cellmap, or overlay map; source_file_path keeps preview/download on the official file.
        for entry in forms_list:
            fp = entry["file_path"]
            if fp and not fp.lower().endswith(".docx"):
                candidates: tuple[tuple[str, str], ...]
                if fp.lower().endswith((".xlsx", ".xls")):
                    candidates = (
                        (excel_cellmap_rel_path(fp), "excel_cellmap"),
                        (overlay_json_rel_path(fp), "overlay"),
                        (fillsheet_docx_rel_path(fp), "fillsheet"),
                    )
                else:
                    candidates = (
                        (converted_docx_rel_path(fp), "word"),
                        (overlay_json_rel_path(fp), "overlay"),
                        (excel_cellmap_rel_path(fp), "excel_cellmap"),
                        (fillsheet_docx_rel_path(fp), "fillsheet"),
                    )
                for converted, kind in candidates:
                    if os.path.isfile(os.path.join(ROOT_DIR, converted)):
                        entry["source_file_path"] = fp
                        entry["file_path"] = converted
                        entry["converted_from"] = os.path.splitext(fp)[1].lstrip(".").upper()
                        entry["converted_kind"] = kind
                        break

        return registry, forms_list

    def _match_Scope(self, chunk_row, scope):
        """Check whether a chunk matches the user-selected scope filter pill."""
        if not scope or scope.lower() in ("all", "all uum"):
            return True
        s = scope.lower()
        dept = (chunk_row.get("department") or "").lower()
        col = (chunk_row.get("college") or "").lower()
        sch = (chunk_row.get("school") or "").lower()
        dtype = (chunk_row.get("doc_type") or "circular").lower()

        if s == "circulars":
            return dtype == "circular"
        if s == "colleges":
            return dtype in ("college_doc", "college_form")
        if s == "cas":
            return "cas" in col or "cas" in dept or "coped" in dept or "global ace" in dept
        if s == "coped":
            return "coped" in dept or "global ace" in dept or "coped" in sch
        if s == "cob":
            return "cob" in col or "cob" in dept
        if s == "colgis":
            return "colgis" in col or "colgis" in dept
        if s in ("hea", "shared", "uni"):
            return "shared" in col or "hea" in dept or "hea" in sch or "cuic" in dept
        if s == "rmc":
            return "rmc" in dept or "research management" in dept
        if s == "bendahari":
            return "bendahari" in dept
        if s == "icc":
            return "icc" in dept or "innovation" in dept
        if s == "juu":
            return "juu" in dept or "undang" in dept
        return s in dept or s in col or s in sch

    def _resolve_linked_forms(self, required_forms_str, circular_id=None):
        """Find matching downloadable form records for a chunk's required_forms string."""
        if circular_id and circular_id in self.doc_registry:
            meta = self.doc_registry[circular_id]
            if meta.get("doc_type") in ("admin_form", "college_form"):
                # A form chunk links strictly to itself (never fuzzy-match other forms)
                return [meta]

        if not required_forms_str or required_forms_str.strip() in ("-", "None", "Tiada", ""):
            return []

        linked = []
        seen: set[str] = set()
        rf_low = required_forms_str.lower()
        rf_parts = [
            _FORM_GENERIC_PREFIX_RE.sub("", part.strip()).strip()
            for part in re.split(r"[,;\n]+", rf_low)
            if part.strip()
        ]
        rf_parts = [p for p in rf_parts if len(p) >= 8]

        for fm in self.forms_list:
            if fm["doc_id"] in seen:
                continue
            code_low = (fm.get("code") or "").strip().lower()
            title_low = (fm.get("title") or "").strip().lower()
            code_match = bool(
                len(code_low) >= 4
                and re.search(rf"(?<![a-z0-9]){re.escape(code_low)}(?![a-z0-9])", rf_low)
            )
            title_match = False
            if not code_match and title_low:
                stripped_title = _FORM_GENERIC_PREFIX_RE.sub("", title_low).strip()
                if len(stripped_title) >= 8:
                    title_match = any(
                        stripped_title in part or part in stripped_title
                        for part in rf_parts
                    )
            if code_match or title_match:
                linked.append(fm)
                seen.add(fm["doc_id"])
        # Prefer original-layout fillable forms (native .docx, word, overlay, excel_cellmap) ahead of fillsheet copies.
        linked.sort(key=lambda m: (
            1 if m.get("converted_kind") == "fillsheet" else 0,
            _mirror_rank(m)[1] if _central_form_family(m) else False,
        ))
        families: set[str] = set()
        unique: list[dict[str, Any]] = []
        for m in linked:
            fam = _central_form_family(m)
            if fam in families:
                continue
            if fam:
                families.add(fam)
            unique.append(m)
        return unique[:4]

    def _enrich_chunk(self, chk):
        """Attach file_path, file_format, college, school, and linked_forms to a retrieved chunk."""
        cid = chk.get("circular_id")
        meta = self.doc_registry.get(cid, {})
        chk["doc_id"] = cid or chk.get("chunk_id", "")
        chk["title"] = meta.get("title") or chk.get("circular_ref_no") or "UUM Document"
        chk["file_path"] = meta.get("source_file_path") or meta.get("file_path", "")
        chk["file_format"] = meta.get("file_format", "PDF")
        chk["doc_type"] = chk.get("doc_type") or meta.get("doc_type", "circular")
        chk["college"] = chk.get("college") or meta.get("college") or chk.get("department", "UUM")
        chk["school"] = chk.get("school") or meta.get("school") or ""
        chk["academic_level"] = chk.get("academic_level") or meta.get("academic_level") or ""
        chk["academic_session"] = chk.get("academic_session") or meta.get("session") or ""
        chk["category"] = meta.get("category", "Document")
        chk["linked_forms"] = self._resolve_linked_forms(chk.get("required_forms", ""), cid)
        return chk

    def hybrid_search(self, query, top_k=6, filter_active=True, scope="All", semantic_weight=0.4, keyword_weight=0.6):
        """Perform hybrid BM25 + Dense Semantic search across UUM circular & college chunks."""
        self._ensure_fresh_sqlite()
        q_vec = self.ai.get_embedding(query)
        expanded_tokens = expand_query_tokens(query)
        ref_codes = _extract_reference_codes(query)
        fts_tokens = [tok.replace('"', "") for tok in expanded_tokens[:28] if tok.replace('"', "")]
        fts_query = " OR ".join(f'"{tok}"' for tok in fts_tokens) if fts_tokens else ""
        candidates: dict[str, dict[str, Any]] = {}
        sqlite_con: sqlite3.Connection | None = None

        if self.use_postgres and self.pg_con is not None:
            with self.pg_con.cursor() as cur:
                # 1. BM25 Search
                cur.execute("""
                    SELECT chunk_id, circular_id, circular_ref_no, department, status, section_heading, page_number, chunk_text, required_forms,
                           doc_type, college, school, academic_level, academic_session,
                           ts_rank_cd(tsv_content, websearch_to_tsquery('simple', %s)) AS bm25_score
                    FROM document_chunks
                    WHERE (%s = FALSE OR status = 'Active') AND tsv_content @@ websearch_to_tsquery('simple', %s)
                    ORDER BY bm25_score DESC LIMIT 40;
                """, (query, filter_active, query))
                for row in cur.fetchall():
                    if _is_junk_chunk(row[7]):
                        continue
                    item = {
                        "chunk_id": row[0],
                        "circular_id": row[1],
                        "circular_ref_no": row[2],
                        "department": row[3],
                        "status": row[4],
                        "section_heading": row[5],
                        "page_number": row[6],
                        "chunk_text": row[7],
                        "required_forms": row[8],
                        "doc_type": row[9],
                        "college": row[10],
                        "school": row[11],
                        "academic_level": row[12],
                        "academic_session": row[13],
                        "bm25_score": float(row[14]),
                        "vec_score": 0.0,
                    }
                    if self._match_Scope(item, scope):
                        candidates[row[0]] = item

                # 2. Vector Cosine Search (skipped when the query embedding failed: keyword-only)
                vec_rows = []
                if q_vec:
                    cur.execute("""
                    SELECT chunk_id, circular_id, circular_ref_no, department, status, section_heading, page_number, chunk_text, required_forms,
                           doc_type, college, school, academic_level, academic_session,
                           1 - (embedding <=> %s::vector) AS sim_score
                    FROM document_chunks
                    WHERE (%s = FALSE OR status = 'Active')
                    ORDER BY embedding <=> %s::vector ASC LIMIT 40;
                """, (q_vec, filter_active, q_vec))
                    vec_rows = cur.fetchall()
                for row in vec_rows:
                    if _is_junk_chunk(row[7]):
                        continue
                    cid = row[0]
                    sim = float(row[14])
                    if cid in candidates:
                        candidates[cid]["vec_score"] = sim
                    else:
                        item = {
                            "chunk_id": cid,
                            "circular_id": row[1],
                            "circular_ref_no": row[2],
                            "department": row[3],
                            "status": row[4],
                            "section_heading": row[5],
                            "page_number": row[6],
                            "chunk_text": row[7],
                            "required_forms": row[8],
                            "doc_type": row[9],
                            "college": row[10],
                            "school": row[11],
                            "academic_level": row[12],
                            "academic_session": row[13],
                            "bm25_score": 0.0,
                            "vec_score": sim,
                        }
                        if self._match_Scope(item, scope):
                            candidates[cid] = item
        else:
            sqlite_con = self._get_sqlite_con()
            if sqlite_con is not None:
                q_arr = np.asarray(q_vec, dtype=np.float32) if q_vec else np.zeros(0, dtype=np.float32)
                q_norm = float(np.linalg.norm(q_arr)) if q_arr.size else 0.0
                q_unit = (q_arr / q_norm) if q_norm > 0.0 else q_arr
                if q_norm > 0.0:
                    vec_cache = self._load_vector_cache()
                    mat = vec_cache["matrix"]
                    id_to_idx = vec_cache["id_to_idx"]
                    has_valid_vec = bool(mat.shape[0] > 0 and q_unit.size == mat.shape[1])
                else:
                    vec_cache = None
                    mat = np.zeros((0, 768), dtype=np.float32)
                    id_to_idx = {}
                    has_valid_vec = False

                def _cached_sim(chunk_id: str) -> float:
                    if not has_valid_vec:
                        return 0.0
                    idx = id_to_idx.get(chunk_id)
                    if idx is None:
                        return 0.0
                    return float(np.dot(mat[idx], q_unit))

                # 1. SQLite FTS5 Search (with expanded tokens & junk-stub filtering)
                is_all_scope = not scope or scope.lower() in ("all", "all uum")
                fts_limit = 220 if is_all_scope else 650
                fts_target = max(60, top_k * 4)
                if fts_query:
                    for attempt in range(2):
                        try:
                            cur = sqlite_con.cursor()
                            cur.execute("""
                                SELECT c.chunk_id, c.circular_id, c.circular_ref_no, c.department, c.status, c.section_heading, c.page_number, c.chunk_text, c.required_forms,
                                       c.doc_type, c.college, c.school, c.academic_level, c.academic_session,
                                       rank AS bm25_rank
                                FROM chunks_fts f
                                JOIN document_chunks c ON f.chunk_id = c.chunk_id
                                WHERE chunks_fts MATCH ? AND (? = 0 OR c.status = 'Active')
                                ORDER BY rank LIMIT ?;
                            """, (fts_query, 1 if filter_active else 0, fts_limit))
                            for r in cur.fetchall():
                                if _is_junk_chunk(r["chunk_text"]):
                                    continue
                                cid = r["chunk_id"]
                                item = {
                                    "chunk_id": cid,
                                    "circular_id": r["circular_id"],
                                    "circular_ref_no": r["circular_ref_no"],
                                    "department": r["department"],
                                    "status": r["status"],
                                    "section_heading": r["section_heading"],
                                    "page_number": r["page_number"],
                                    "chunk_text": r["chunk_text"],
                                    "required_forms": r["required_forms"],
                                    "doc_type": r["doc_type"],
                                    "college": r["college"],
                                    "school": r["school"],
                                    "academic_level": r["academic_level"],
                                    "academic_session": r["academic_session"],
                                }
                                if not self._match_Scope(item, scope):
                                    continue
                                item["bm25_score"] = abs(float(r["bm25_rank"]))
                                item["vec_score"] = _cached_sim(cid)
                                candidates[cid] = item
                                if len(candidates) >= fts_target:
                                    break
                            break
                        except sqlite3.Error as exc:
                            logger.warning(f"SQLite FTS5 query error (attempt {attempt + 1}): {exc}")
                            if attempt == 0:
                                self._reconnect_sqlite()
                                sqlite_con = self._get_sqlite_con()
                                if sqlite_con is None:
                                    break
                            else:
                                break

                # 2. Vectorized NumPy semantic search across cached embeddings
                min_sim = 0.38 if (expanded_tokens or ref_codes) else 0.62
                if has_valid_vec and vec_cache is not None:
                    sims = mat @ q_unit
                    mask = sims > min_sim
                    if filter_active:
                        mask = mask & vec_cache["is_active"]
                    hit_indices = np.flatnonzero(mask)
                    if hit_indices.size > 0:
                        order = hit_indices[np.argsort(sims[hit_indices])[::-1]]
                        vec_target = max(35, top_k * 3)
                        added_vec = 0
                        meta_list = vec_cache["meta"]
                        for idx in order:
                            meta = meta_list[int(idx)]
                            cid = meta["chunk_id"]
                            if cid in candidates:
                                continue
                            if _is_junk_chunk(meta["chunk_text"]):
                                continue
                            if not self._match_Scope(meta, scope):
                                continue
                            item = dict(meta)
                            item["bm25_score"] = 0.0
                            item["vec_score"] = float(sims[int(idx)])
                            candidates[cid] = item
                            added_vec += 1
                            if added_vec >= vec_target:
                                break

                # 3. Exact circular/form reference injection (e.g. '9/2026', '15/2015', 'RMC 008')
                if ref_codes and sqlite_con is not None:
                    cur = sqlite_con.cursor()
                    for ref in ref_codes:
                        like_pat = f"%{ref}%"
                        cur.execute("""
                            SELECT chunk_id, circular_id, circular_ref_no, department, status, section_heading, page_number, chunk_text, required_forms,
                                   doc_type, college, school, academic_level, academic_session
                            FROM document_chunks
                            WHERE (? = 0 OR status = 'Active')
                              AND (lower(COALESCE(circular_ref_no, '')) LIKE ?
                                   OR lower(COALESCE(required_forms, '')) LIKE ?
                                   OR lower(chunk_text) LIKE ?)
                            ORDER BY
                              CASE
                                WHEN lower(COALESCE(circular_ref_no, '')) LIKE ? THEN 0
                                WHEN lower(chunk_text) LIKE ? THEN 1
                                ELSE 2
                              END ASC
                            LIMIT 60;
                        """, (1 if filter_active else 0, like_pat, like_pat, like_pat, like_pat, like_pat))
                        for r in cur.fetchall():
                            if _is_junk_chunk(r["chunk_text"]):
                                continue
                            cid = r["chunk_id"]
                            item = {
                                "chunk_id": cid,
                                "circular_id": r["circular_id"],
                                "circular_ref_no": r["circular_ref_no"],
                                "department": r["department"],
                                "status": r["status"],
                                "section_heading": r["section_heading"],
                                "page_number": r["page_number"],
                                "chunk_text": r["chunk_text"],
                                "required_forms": r["required_forms"],
                                "doc_type": r["doc_type"],
                                "college": r["college"],
                                "school": r["school"],
                                "academic_level": r["academic_level"],
                                "academic_session": r["academic_session"],
                            }
                            if not self._match_Scope(item, scope):
                                continue
                            if cid not in candidates:
                                item["bm25_score"] = 1.0
                                item["vec_score"] = _cached_sim(cid)
                                candidates[cid] = item
                            candidates[cid]["exact_ref_hit"] = True

                        # Supersession redirect: only when ref genuinely matches a Superseded circular or an Active circular's supersedes column
                        if filter_active:
                            sup_hit = cur.execute(
                                """
                                SELECT 1 FROM circulars
                                WHERE (status = 'Superseded' AND lower(COALESCE(ref_no, '')) LIKE ?)
                                   OR (status = 'Active' AND lower(COALESCE(supersedes, '')) LIKE ?)
                                LIMIT 1;
                                """,
                                (like_pat, like_pat),
                            ).fetchone()
                            if sup_hit:
                                cur.execute(
                                    """
                                    SELECT dc.chunk_id, dc.circular_id, dc.circular_ref_no, dc.department, dc.status,
                                           dc.section_heading, dc.page_number, dc.chunk_text, dc.required_forms,
                                           dc.doc_type, dc.college, dc.school, dc.academic_level, dc.academic_session
                                    FROM document_chunks dc
                                    JOIN circulars ci ON dc.circular_id = ci.id
                                    WHERE ci.status = 'Active'
                                      AND dc.status = 'Active'
                                      AND lower(COALESCE(ci.supersedes, '')) LIKE ?
                                      AND dc.page_number <= 2
                                    ORDER BY dc.page_number ASC, dc.chunk_id ASC
                                    LIMIT 4;
                                    """,
                                    (like_pat,),
                                )
                                for r in cur.fetchall():
                                    cid = r["chunk_id"]
                                    item = {
                                        "chunk_id": cid,
                                        "circular_id": r["circular_id"],
                                        "circular_ref_no": r["circular_ref_no"],
                                        "department": r["department"],
                                        "status": r["status"],
                                        "section_heading": r["section_heading"],
                                        "page_number": r["page_number"],
                                        "chunk_text": r["chunk_text"],
                                        "required_forms": r["required_forms"],
                                        "doc_type": r["doc_type"],
                                        "college": r["college"],
                                        "school": r["school"],
                                        "academic_level": r["academic_level"],
                                        "academic_session": r["academic_session"],
                                    }
                                    if not self._match_Scope(item, scope):
                                        continue
                                    if cid not in candidates:
                                        item["bm25_score"] = 1.0
                                        item["vec_score"] = _cached_sim(cid)
                                        candidates[cid] = item
                                    candidates[cid]["exact_ref_hit"] = True

        is_travel_query = _is_travel_allowance_query(query)
        if is_travel_query and sqlite_con is not None and self._match_Scope({"department": "Jabatan Bendahari", "doc_type": "circular"}, scope):
            q_low = query.lower()
            sec_pats: list[str] = []
            if any(k in q_low for k in ("lojing", "lodging")):
                sec_pats.append("%6.1.4%")
            if any(k in q_low for k in ("perbatuan", "mileage", "kereta", "motosikal", "km")):
                sec_pats.append("%6.1.5%")
            if any(k in q_low for k in ("hotel", "penginapan")):
                sec_pats.append("%6.1.3%")
            if any(k in q_low for k in ("elaun makan", "meal allowance", "makan")):
                sec_pats.append("%6.1.1%")
            if any(k in q_low for k in ("appendices", "appendix", "lampiran", "borang", "form", "forms")):
                sec_pats.append("%17.%")
            need_summary_p1 = (
                not sec_pats
                or any(k in q_low for k in ("latest", "terkini", "rates", "kadar", "travel allowance", "travel claim"))
            )
            if not sec_pats:
                sec_pats.extend(["%6.1.1%", "%6.1.4%"])
            if sec_pats or need_summary_p1:
                cur = sqlite_con.cursor()
                if need_summary_p1:
                    cur.execute(
                        """
                        SELECT chunk_id, circular_id, circular_ref_no, department, status, section_heading, page_number, chunk_text, required_forms,
                               doc_type, college, school, academic_level, academic_session
                        FROM document_chunks
                        WHERE circular_id = 'CIRC-BEN-018' AND status = 'Active' AND page_number = 1
                        ORDER BY chunk_id ASC
                        LIMIT 1;
                        """
                    )
                    for r in cur.fetchall():
                        cid = r["chunk_id"]
                        if cid not in candidates:
                            candidates[cid] = {
                                "chunk_id": cid,
                                "circular_id": r["circular_id"],
                                "circular_ref_no": r["circular_ref_no"],
                                "department": r["department"],
                                "status": r["status"],
                                "section_heading": r["section_heading"],
                                "page_number": r["page_number"],
                                "chunk_text": r["chunk_text"],
                                "required_forms": r["required_forms"],
                                "doc_type": r["doc_type"],
                                "college": r["college"],
                                "school": r["school"],
                                "academic_level": r["academic_level"],
                                "academic_session": r["academic_session"],
                                "bm25_score": 1.0,
                                "vec_score": _cached_sim(cid),
                            }
                        candidates[cid]["travel_section_hit"] = True
                for spat in sec_pats:
                    cur.execute(
                        """
                        SELECT chunk_id, circular_id, circular_ref_no, department, status, section_heading, page_number, chunk_text, required_forms,
                               doc_type, college, school, academic_level, academic_session
                        FROM document_chunks
                        WHERE circular_id = 'CIRC-BEN-018' AND status = 'Active'
                          AND page_number >= 7
                          AND lower(COALESCE(section_heading, '')) LIKE ?
                        ORDER BY page_number ASC, chunk_id ASC
                        LIMIT 2;
                        """,
                        (spat,),
                    )
                    for r in cur.fetchall():
                        cid = r["chunk_id"]
                        if cid not in candidates:
                            candidates[cid] = {
                                "chunk_id": cid,
                                "circular_id": r["circular_id"],
                                "circular_ref_no": r["circular_ref_no"],
                                "department": r["department"],
                                "status": r["status"],
                                "section_heading": r["section_heading"],
                                "page_number": r["page_number"],
                                "chunk_text": r["chunk_text"],
                                "required_forms": r["required_forms"],
                                "doc_type": r["doc_type"],
                                "college": r["college"],
                                "school": r["school"],
                                "academic_level": r["academic_level"],
                                "academic_session": r["academic_session"],
                                "bm25_score": 1.0,
                                "vec_score": _cached_sim(cid),
                            }
                        candidates[cid]["travel_section_hit"] = True
        asks_for_form = bool(re.search(r"\b(which form|what form|borang apa|apakah borang|senarai borang)\b", query.lower()))
        asks_how_to = bool(re.search(r"\b(how to|how do|apply|get a|proses|prosedur|cara|langkah)\b", query.lower()))
        target_schools = _extract_school_targets(query)
        target_sessions = _extract_session_years(query)
        core_groups = _extract_core_topic_groups(query)
        results = list(candidates.values())
        max_bm25 = max([c["bm25_score"] for c in results], default=1.0) or 1.0
        for c in results:
            raw_score = (semantic_weight * c["vec_score"]) + (keyword_weight * (c["bm25_score"] / max_bm25))
            if c.get("exact_ref_hit"):
                raw_score += 0.35
            if asks_for_form and c.get("doc_type") in ("college_form", "admin_form"):
                raw_score += 0.12

            if core_groups:
                meta = self.doc_registry.get(c.get("circular_id") or "", {})
                title_hay = f"{meta.get('title', '')} {c.get('circular_ref_no') or ''} {c.get('section_heading') or ''}".lower()
                full_hay = f"{title_hay} {(c.get('chunk_text') or '').lower()}"
                title_hits = sum(1 for grp in core_groups if any(tok in title_hay for tok in grp))
                full_hits = sum(1 for grp in core_groups if any(tok in full_hay for tok in grp))
                if len(core_groups) >= 2:
                    title_cov = title_hits / len(core_groups)
                    full_cov = full_hits / len(core_groups)
                    raw_score += (0.12 * title_cov) + (0.08 * full_cov)
                    if full_hits == 0:
                        raw_score -= 0.12
                elif title_hits > 0:
                    raw_score += 0.08

                if (
                    asks_how_to
                    and not asks_for_form
                    and c.get("doc_type") == "circular"
                    and title_hits > 0
                    and any(k in title_hay for k in ("garis panduan", "dokumen 3p", "guideline", "pekeliling"))
                ):
                    raw_score += 0.10

            if target_schools:
                chunk_schools = _extract_chunk_schools(c)
                if chunk_schools & target_schools:
                    raw_score += 0.22
                    c["school_match"] = True
                elif chunk_schools:
                    raw_score -= 0.22
                    c["school_mismatch"] = True

            if target_sessions:
                sess_hay = f"{c.get('academic_session') or ''} {c.get('circular_ref_no') or ''}".lower()
                if any(tok in sess_hay for tok in target_sessions):
                    raw_score += 0.12

            if is_travel_query and c.get("circular_id") == "CIRC-BEN-018":
                raw_score += 0.12
                if c.get("travel_section_hit"):
                    raw_score += 0.55

            # Mildly deprioritize ultra-short notice/title-banner chunks on circulars/handbooks
            # (preserving concise structured rate tables containing ' | ' or 'kadar'/'elaun'/'rm')
            chunk_text_str = (c.get("chunk_text") or "").strip()
            chunk_len = len(chunk_text_str)
            is_concise_rate_table = " | " in chunk_text_str and any(
                tok in chunk_text_str.lower() for tok in ("kadar", "elaun", "gred", "rm")
            )
            if (
                chunk_len < 140
                and not is_concise_rate_table
                and c.get("doc_type") not in ("admin_form", "college_form")
                and not c.get("exact_ref_hit")
            ):
                raw_score -= 0.08

            c["_sort_score"] = raw_score
            c["combined_score"] = round(min(1.0, max(0.0, raw_score)), 4)

        results.sort(key=lambda x: x["_sort_score"], reverse=True)
        for c in results:
            c.pop("_sort_score", None)

        # When specific target_schools are requested, prioritize non-mismatched chunks first
        if target_schools:
            matched_or_neutral = [c for c in results if not c.get("school_mismatch")]
            mismatched = [c for c in results if c.get("school_mismatch")]
            results = matched_or_neutral + mismatched

        # Several copies of one university-wide form would repeat the same source: keep the best copy only.
        best_copy: dict[str, tuple[tuple[bool, bool, bool], str]] = {}
        for c in results:
            meta = self.doc_registry.get(c.get("circular_id") or "", {})
            fam = _central_form_family(meta)
            if fam:
                rank = _mirror_rank(meta, bool(c.get("school_match")))
                if fam not in best_copy or rank < best_copy[fam][0]:
                    best_copy[fam] = (rank, c.get("circular_id") or "")
        keep_ids = {cid for _, cid in best_copy.values()}
        results = [
            c for c in results
            if c.get("circular_id") in keep_ids
            or not _central_form_family(self.doc_registry.get(c.get("circular_id") or "", {}))
        ]

        # Per-document diversity cap over expanded candidate pool
        pool = results[:max(top_k * 4, 24)]
        selected: list[dict[str, Any]] = []
        overflow: list[dict[str, Any]] = []
        doc_counts: dict[str, int] = {}
        # Allow up to 3 chunks per doc when a single school is targeted and fewer than 3 matching docs exist
        matching_doc_ids = {c.get("circular_id") for c in pool if c.get("school_match")}
        max_per_doc = 3 if (len(target_schools) == 1 and 0 < len(matching_doc_ids) < 3) else 2
        for c in pool:
            if target_schools and c.get("school_mismatch") and len(selected) >= len(matching_doc_ids) and len(selected) > 0:
                overflow.append(c)
                continue
            doc_key = c.get("circular_id") or c.get("chunk_id") or ""
            doc_cap = 4 if (is_travel_query and doc_key == "CIRC-BEN-018") else max_per_doc
            if doc_counts.get(doc_key, 0) < doc_cap:
                selected.append(c)
                doc_counts[doc_key] = doc_counts.get(doc_key, 0) + 1
                if len(selected) >= top_k:
                    break
            else:
                overflow.append(c)

        if len(selected) < top_k and overflow:
            selected.extend(overflow[: top_k - len(selected)])

        self._attach_continuations(selected)
        for c in selected:
            self._enrich_chunk(c)
        return selected

    def _attach_continuations(self, selected: list[dict[str, Any]]) -> None:
        """Append the next same-page chunk to a chunk cut right before its list/table (e.g. a rate table)."""
        selected_ids = {c.get("chunk_id") for c in selected}
        for c in selected:
            nxt_id = _next_chunk_id(c.get("chunk_id") or "")
            if not nxt_id or nxt_id in selected_ids or not _ends_with_lead_in(c.get("chunk_text") or ""):
                continue
            sql = "SELECT circular_id, page_number, chunk_text FROM document_chunks WHERE chunk_id = {}"
            if self.use_postgres and self.pg_con is not None:
                with self.pg_con.cursor() as cur:
                    cur.execute(sql.format("%s"), (nxt_id,))
                    row = cur.fetchone()
            else:
                con = self._get_sqlite_con()
                row = con.execute(sql.format("?"), (nxt_id,)).fetchone() if con else None
            # Same page only, so the chunk's [Source N, p. X] citation stays correct.
            if row and row[0] == c.get("circular_id") and row[1] == c.get("page_number") and not _is_junk_chunk(row[2]):
                c["chunk_text"] = f"{c['chunk_text']}\n{row[2]}"

    def get_document_preview(self, doc_id):
        """Return full metadata and extracted sections/clauses for any document or form ID."""
        self._ensure_fresh_sqlite()
        meta = self.doc_registry.get(doc_id)
        if not meta:
            for k, v in self.doc_registry.items():
                if doc_id in (v.get("code"), v.get("file_path"), v.get("source_file_path")):
                    meta = v
                    doc_id = k
                    break

        if not meta:
            return None

        sections = []
        sqlite_con = self._get_sqlite_con()
        if sqlite_con is not None:
            cur = sqlite_con.cursor()
            cur.execute("""
                SELECT chunk_id, section_heading, page_number, chunk_text
                FROM document_chunks
                WHERE circular_id = ?
                ORDER BY page_number ASC, chunk_id ASC
                LIMIT 80;
            """, (doc_id,))
            for r in cur.fetchall():
                sections.append({
                    "chunk_id": r["chunk_id"],
                    "heading": r["section_heading"] or f"Page {r['page_number']}",
                    "page": r["page_number"] or 1,
                    "text": r["chunk_text"],
                })

        source_path = meta.get("source_file_path") or meta.get("file_path")
        if not sections and source_path:
            full_path = os.path.join(ROOT_DIR, source_path)
            if os.path.exists(full_path):
                try:
                    from src.college_extractor import extract_document_chunks
                    raw_chunks = extract_document_chunks(full_path, max_pages=15)
                    for idx, sc in enumerate(raw_chunks, 1):
                        sections.append({
                            "chunk_id": f"{doc_id}-P{idx}",
                            "heading": sc.get("heading", f"Section {idx}"),
                            "page": sc.get("page", 1),
                            "text": sc.get("text", ""),
                        })
                except (OSError, ValueError) as exc:
                    logger.warning(f"On-demand preview extraction failed for {doc_id}: {exc}")

        return {
            "meta": meta,
            "sections": sections,
        }

    def _generate_follow_up_questions(self, query, retrieved, all_forms):
        """Build up to 3 grounded follow-up questions in the user's query language."""
        is_en = is_english_query(query)
        q_lower = query.strip().lower()
        suggestions = []

        def _add(text):
            clean = " ".join(text.split())
            if clean and clean.lower() != q_lower and clean not in suggestions:
                suggestions.append(clean)

        # 1. Form-focused follow-up if linked or retrieved forms exist
        form_target = None
        if all_forms:
            form_target = all_forms[0]
        else:
            for src in retrieved:
                if src.get("doc_type") in ("college_form", "admin_form"):
                    form_target = src
                    break

        if form_target:
            ftitle = (form_target.get("title") or form_target.get("code") or "").strip()
            if ftitle:
                if is_en:
                    _add(f"What signatures, approvals, and supporting documents are needed for {ftitle}?")
                else:
                    _add(f"Apakah tandatangan, kelulusan, dan dokumen sokongan yang diperlukan bagi {ftitle}?")

        # 2. Deep-dive on primary retrieved document
        if retrieved:
            top = retrieved[0]
            top_title = (top.get("title") or top.get("circular_ref_no") or "").strip()
            if top_title:
                if is_en:
                    _add(f"What are the eligibility criteria, rates, or deadlines under {top_title}?")
                else:
                    _add(f"Apakah syarat kelayakan, kadar, atau tempoh masa di bawah {top_title}?")

        # 3. Secondary distinct document follow-up
        seen_titles = {(retrieved[0].get("title") or "").strip().lower()} if retrieved else set()
        for src in retrieved[1:]:
            stitle = (src.get("title") or src.get("circular_ref_no") or "").strip()
            if stitle and stitle.lower() not in seen_titles:
                seen_titles.add(stitle.lower())
                if is_en:
                    _add(f"What procedures or forms are required in {stitle}?")
                else:
                    _add(f"Apakah prosedur atau borang yang berkaitan dalam {stitle}?")
                break

        # 4. Fallback scope-level follow-up so users always see helpful next questions
        if len(suggestions) < 3:
            if is_en:
                _add("Which official UUM forms or checklists apply to this procedure?")
                _add("Are there any latest amendments or active circulars related to this topic?")
            else:
                _add("Apakah borang rasmi atau senarai semak UUM yang berkaitan dengan urusan ini?")
                _add("Adakah terdapat pindaan terkini atau pekeliling aktif yang berkaitan?")

        return suggestions[:3]

    def _build_system_about_response(self, query: str, is_en: bool, scope: str) -> dict[str, Any]:
        """Return a grounded bilingual overview of UUM Guide & Forms using live doc_registry counts."""
        if _MALAY_SYSTEM_HINT_RE.search(query or ""):
            is_en = False
        lang = "en" if is_en else "ms"

        docs = list(self.doc_registry.values())
        total_docs = len(docs)
        circulars = sum(1 for d in docs if d.get("doc_type") == "circular" and d.get("status") != "Superseded")
        handbooks = sum(1 for d in docs if d.get("doc_type") == "college_doc")
        forms = sum(1 for d in docs if d.get("doc_type") in ("admin_form", "college_form"))

        if is_en:
            answer = (
                f"**UUM Guide & Forms (LLM UUM)** is Universiti Utara Malaysia's bilingual (English & Bahasa Melayu) "
                f"AI assistant for navigating official university procedures, circulars, academic handbooks, and fillable forms "
                f"across **{total_docs} indexed official documents** ({circulars} active circulars, {handbooks} academic handbooks, "
                f"and {forms} official forms).\n\n"
                f"### What You Can Do Here\n"
                f"- **Ask Policy & Procedure Questions:** Get step-by-step answers grounded in official UUM documents across "
                f"CAS, COB, COLGIS, HEA, RMC, Jabatan Bendahari, ICC, and JUU—complete with clickable page citations and live PDF previews.\n"
                f"- **Fill Official UUM Forms (Full-Page Workspace):** Open any official form to track its submission checklist, "
                f"auto-retrieve researcher **Name, Staff ID, and 3-year track record** from **UUM Experts** (`experts.uum.edu.my`), "
                f"auto-fill from a CV/proposal PDF, and download layout-preserving official `.docx` files via MS Word MCP.\n"
                f"- **Browse & Save:** Search the complete **Documents & Forms** catalog, pin important chats in **Recents**, "
                f"and save bookmarked circulars or drafts for quick return.\n\n"
                f"Try asking a specific UUM question below or click any **Demo Question** in the sidebar to get started."
            )
            follow_ups = [
                "How do I apply for a UUM research grant and which official form is required?",
                "What are the requirements and allowance ceilings to appoint a Graduate Research Assistant (GRA)?",
                "How do I register or change a Minor course at HEA?",
            ]
        else:
            answer = (
                f"**UUM Guide & Forms (LLM UUM)** ialah pembantu AI dwibahasa (Bahasa Melayu & Bahasa Inggeris) "
                f"bagi Universiti Utara Malaysia untuk mencari prosedur rasmi, pekeliling, buku panduan akademik, dan borang "
                f"daripada **{total_docs} dokumen rasmi yang diindeks** ({circulars} pekeliling aktif, {handbooks} buku panduan akademik, "
                f"dan {forms} borang rasmi).\n\n"
                f"### Apa Yang Anda Boleh Lakukan Di Sini\n"
                f"- **Tanya Prosedur & Pekeliling Rasmi:** Dapatkan jawapan langkah demi langkah daripada dokumen rasmi "
                f"CAS, COB, COLGIS, HEA, RMC, Jabatan Bendahari, ICC, dan JUU beserta rujukan muka surat dan pratonton PDF.\n"
                f"- **Isi Borang Rasmi UUM (Ruang Kerja Borang Penuh):** Semak senarai semak permohonan, tarik **Nama, No. Staf "
                f"dan rekod geran/penerbitan 3 tahun** secara automatik daripada **UUM Experts** (`experts.uum.edu.my`), "
                f"muat naik CV/proposal PDF untuk auto-isi, dan muat turun fail `.docx` rasmi tanpa mengubah format asal.\n"
                f"- **Layari & Simpan:** Cari keseluruhan katalog **Documents & Forms**, pin perbualan penting di **Recents**, "
                f"dan simpan dokumen atau draf borang untuk rujukan semula.\n\n"
                f"Cuba ajukan soalan khusus berkaitan UUM di bawah atau klik mana-mana **Demo Question** di bar sisi."
            )
            follow_ups = [
                "Apakah prosedur dan borang yang diperlukan untuk permohonan geran penyelidikan UUM?",
                "Apakah syarat dan kadar elaun untuk lantikan Pembantu Penyelidik Siswazah (GRA / RMC 008)?",
                "Apakah prosedur dan borang untuk pendaftaran atau pertukaran kursus Minor di HEA?",
            ]

        return {
            "answer": answer,
            "provider": "System Guide",
            "is_system_info": True,
            "status": "system",
            "citations": [],
            "cited_count": 0,
            "checked_count": 0,
            "degraded": False,
            "sources": [],
            "linked_forms": [],
            "follow_up_questions": follow_ups,
            "query": query,
            "scope": scope,
            "language": lang,
        }

    def ask(self, query, filter_active=True, scope="All", top_k=6, previous_query="", previous_answer="", form_context=None):
        """Ask question and generate grounded response with strict citations and linked files."""
        is_en = is_english_query(query)
        lang = "en" if is_en else "ms"
        if _is_system_about_query(query):
            return self._build_system_about_response(query, is_en=is_en, scope=scope)
        search_query = query
        conversation = None
        if _should_carry_previous_query(query, previous_query):
            search_query = f"{query} {previous_query.strip()}"
            if previous_answer.strip():
                conversation = (previous_query.strip(), previous_answer.strip())

        form_text = _format_form_context(form_context)
        if form_text:
            search_query = f"{search_query} {form_context.get('form_code', '')} {form_context.get('section_title', '')}".strip()

        retrieved = self.hybrid_search(search_query, top_k=top_k, filter_active=filter_active, scope=scope)

        if not retrieved:
            if is_en:
                msg = "No official circulars, academic handbooks, or forms were found matching your query and scope filter. Try broadening your scope to 'All UUM' or contact the responsible PTJ / College."
            else:
                msg = "Tiada pekeliling, buku panduan akademik, atau borang rasmi yang ditemui bagi carian dan tapisan ini. Sila cuba tapisan 'All UUM' atau hubungi PTJ / Kolej berkenaan."
            return {
                "answer": msg,
                "provider": "None",
                "status": "abstained",
                "citations": [],
                "cited_count": 0,
                "checked_count": 0,
                "degraded": False,
                "sources": [],
                "linked_forms": [],
                "follow_up_questions": [],
                "query": query,
                "scope": scope,
                "language": lang,
            }

        gen_kwargs: dict[str, Any] = {"conversation": conversation}
        if form_text:
            gen_kwargs["form_context"] = form_text
        response_text, provider_name = self.ai.generate_chat_response(query, retrieved, **gen_kwargs)
        response_text = reconcile_citation_pages(response_text, retrieved)

        # Restrict linked_forms and follow_up_questions to actually cited sources (and suppress on abstention)
        citations: list[Citation]
        if provider_name == OFFLINE_PROVIDER_NAME:
            # The offline engine shows a verbatim excerpt of every retrieved chunk.
            citations = [
                {"n": i, "source_index": i - 1, "page": page_as_int(chk.get("page_number"))}
                for i, chk in enumerate(retrieved, 1)
            ]
        else:
            citations = extract_citations(response_text, max_source=len(retrieved))
        cited_indices = list(dict.fromkeys(c["n"] for c in citations))
        status = _classify_answer(provider_name, response_text, cited_indices)
        abstained = status in ("abstained", "clarify")
        effective_sources = [] if abstained else [retrieved[idx - 1] for idx in cited_indices]
        if abstained:
            citations = []

        all_forms = []
        seen_fids = set()
        seen_families: set[str] = set()
        if effective_sources:
            top_score = max(float(s.get("combined_score", 0.0)) for s in effective_sources)
            form_floor = top_score * 0.65
            direct_form_floor = top_score * 0.55

            # Explicit LLM citations already passed a relevance judgment; only the offline
            # engine (which cites everything it retrieved) needs the score floor.
            apply_score_floor = provider_name == OFFLINE_PROVIDER_NAME
            for s in effective_sources:
                score = float(s.get("combined_score", 0.0))
                is_form_doc = s.get("doc_type") in ("admin_form", "college_form")
                if apply_score_floor and score < form_floor and not (is_form_doc and score >= direct_form_floor):
                    continue
                for fm in s.get("linked_forms", []):
                    fam = _central_form_family(fm)
                    if fm["doc_id"] not in seen_fids and fam not in seen_families:
                        all_forms.append(fm)
                        seen_fids.add(fm["doc_id"])
                        if fam:
                            seen_families.add(fam)
                        if len(all_forms) >= 6:
                            break
                if len(all_forms) >= 6:
                    break

        follow_ups = (
            []
            if abstained or not effective_sources
            else self._generate_follow_up_questions(query, effective_sources, all_forms)
        )

        return {
            "answer": response_text,
            "provider": provider_name,
            "status": status,
            "citations": citations,
            "cited_count": len(effective_sources),
            "checked_count": len(retrieved),
            "degraded": status == "offline",
            "sources": retrieved,
            "linked_forms": all_forms,
            "follow_up_questions": follow_ups,
            "query": query,
            "scope": scope,
            "language": lang,
        }

def print_result(res):
    query = res.get("query", "")
    is_en = is_english_query(query)
    print("\n" + "=" * 75)
    if is_en:
        print("  UUM DOCUMENT INTELLIGENCE ASSISTANT (RAG)")
    else:
        print("  PEMBANTU PINTAR DOKUMEN & PEKELILING UUM (RAG)")
    print("=" * 75)
    print(res["answer"])
    print("\n" + "-" * 75)
    print(f"  [AI Engine: {res['provider']}]")
    if is_en:
        print("  Official UUM Sources & Citations:")
        for idx, s in enumerate(res["sources"], 1):
            forms = s.get("required_forms", "-")
            forms_str = f" | Forms: {forms}" if forms and forms != "-" else ""
            print(f"   [{idx}] {s['circular_ref_no']} ({s['department']}) - Page {s['page_number']}: {s['section_heading']}{forms_str}")
    else:
        print("  Rujukan Sumber Rasmi UUM (Citations):")
        for idx, s in enumerate(res["sources"], 1):
            forms = s.get("required_forms", "-")
            forms_str = f" | Borang: {forms}" if forms and forms != "-" else ""
            print(f"   [{idx}] {s['circular_ref_no']} ({s['department']}) - M/S {s['page_number']}: {s['section_heading']}{forms_str}")
    print("=" * 75 + "\n")

