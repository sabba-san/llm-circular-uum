#!/usr/bin/env python3
"""
UUM Circular Document Ingestion & Chunking Pipeline (Phase 2)
Ingests:
1. Circulars metadata from circular_Forms_tracker.xlsx into 'circulars' table
2. Forms metadata from circular_Forms_tracker.xlsx into 'required_documents_forms' table
3. Chunks documents by clause/page and generates embeddings into 'document_chunks' table
"""

import os
import re
import time
import json
import sqlite3
import subprocess
import tempfile
import zipfile
import xml.etree.ElementTree as ET
import logging
from src.ai_provider import AIProvider, load_env, find_root_dir
from src.db import setup_sqlite, rebuild_sqlite_fts, text_hash, load_existing_embeddings

load_env()
logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(levelname)s: %(message)s")
logger = logging.getLogger("IngestPipeline")

ROOT_DIR = find_root_dir()
EXCEL_FILE = os.path.join(ROOT_DIR, "data", "trackers", "circular_Forms_tracker.xlsx")
CACHE_FILE = os.path.join(ROOT_DIR, "data", ".metadata_cache.json")
if not os.path.exists(CACHE_FILE) and os.path.exists(os.path.join(ROOT_DIR, ".metadata_cache.json")):
    CACHE_FILE = os.path.join(ROOT_DIR, ".metadata_cache.json")
SQLITE_DB = os.path.join(ROOT_DIR, "data", "uum_knowledge.db")

def read_excel_tracker(excel_path):
    """Read circulars and forms rows from circular_Forms_tracker.xlsx."""
    circulars = []
    forms = []

    with zipfile.ZipFile(excel_path, "r") as z:
        shared_strings = []
        if "xl/sharedStrings.xml" in z.namelist():
            sst = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in sst.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}si"):
                t = "".join(n.text for n in si.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t") if n.text)
                shared_strings.append(t)

        def parse_sheet(sheet_path):
            sheet = ET.fromstring(z.read(sheet_path))
            rows = []
            for row in sheet.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}row"):
                vals = []
                for c in row.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}c"):
                    v = c.find("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}v")
                    val = v.text if v is not None else ""
                    if c.attrib.get("t") == "s" and val.isdigit():
                        val = shared_strings[int(val)]
                    vals.append(val)
                rows.append(vals)
            return rows

        circ_rows = parse_sheet("xl/worksheets/sheet1.xml")
        form_rows = parse_sheet("xl/worksheets/sheet2.xml")

        for r in circ_rows[1:]:
            if len(r) >= 10:
                circulars.append({
                    "id": r[0],
                    "ref_no": r[1],
                    "title": r[2],
                    "department": r[3],
                    "category": r[4],
                    "effective_date": r[5],
                    "status": r[6],
                    "supersedes": r[7],
                    "required_forms": r[8],
                    "file_path": r[9],
                })

        for r in form_rows[1:]:
            if len(r) >= 10:
                forms.append({
                    "id": r[0],
                    "form_code": r[1],
                    "form_title": r[2],
                    "department": r[3],
                    "related_circular": r[4],
                    "project_activity_type": r[5],
                    "is_mandatory": r[6],
                    "file_path": r[7],
                    "file_format": r[8],
                    "notes": r[9],
                })

    return circulars, forms

_PASSWORD_TOKEN_RE = re.compile(r"(?i)(password\s*[:=]\s*)(\S+)")
_OCR_RM_ZERO_RE = re.compile(r"\bRM[Oo](\.\d{1,2})\b")
_OCR_MUTAI_RE = re.compile(r"\bmutai\s+(\d{1,2}\s+[A-Za-z]+\s+20\d{2})\b", re.IGNORECASE)
OCR_CACHE_FILE = os.path.join(ROOT_DIR, "data", ".ocr_page_cache.json")
_OCR_PAGE_CACHE: dict[str, str] | None = None
_OCR_CACHE_DIRTY = False


def _load_ocr_page_cache() -> dict[str, str]:
    global _OCR_PAGE_CACHE
    if _OCR_PAGE_CACHE is not None:
        return _OCR_PAGE_CACHE
    if os.path.exists(OCR_CACHE_FILE):
        try:
            with open(OCR_CACHE_FILE, "r", encoding="utf-8") as f:
                raw = json.load(f)
                if isinstance(raw, dict):
                    _OCR_PAGE_CACHE = {str(k): str(v) for k, v in raw.items()}
                    return _OCR_PAGE_CACHE
        except (OSError, json.JSONDecodeError) as exc:
            logger.debug(f"Failed to read OCR page cache {OCR_CACHE_FILE}: {exc}")
    _OCR_PAGE_CACHE = {}
    return _OCR_PAGE_CACHE


def _save_ocr_page_cache() -> None:
    global _OCR_CACHE_DIRTY
    if not _OCR_CACHE_DIRTY or _OCR_PAGE_CACHE is None:
        return
    try:
        os.makedirs(os.path.dirname(OCR_CACHE_FILE), exist_ok=True)
        with open(OCR_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(_OCR_PAGE_CACHE, f, ensure_ascii=False)
        _OCR_CACHE_DIRTY = False
    except OSError as exc:
        logger.debug(f"Failed to write OCR page cache {OCR_CACHE_FILE}: {exc}")


def sanitize_ocr_text(text: str) -> str:
    """Redact literal credential tokens after 'Password:' and fix RM0/RMO and 'mutai' OCR confusions."""
    cleaned = _PASSWORD_TOKEN_RE.sub(r"\1[REDACTED]", text or "")
    cleaned = _OCR_RM_ZERO_RE.sub(r"RM0\1", cleaned)
    return _OCR_MUTAI_RE.sub(r"mulai \1", cleaned)


def _is_tabular_rate_circular(filepath: str) -> bool:
    """Detect structured multi-page rate-table circulars (e.g. PB 10/2026 WP1.4) needing full layout extraction."""
    low = os.path.basename(filepath or "").lower()
    return any(tok in low for tok in ("pb10-2026", "pb 10-2026", "wp1.4", "wp 1.4"))


_SECTION_HEADING_RE = re.compile(
    r"^(?:\d+\.\d+(?:\.\d+)?\s*(?:\|\s*)?[A-Za-z]|\d+\.\s*(?:\|\s*)?[A-Z]{4,}|LAMPIRAN\s+[A-E]\b)",
    re.IGNORECASE,
)
_PURE_NUMERIC_COLS_RE = re.compile(r"^\d[\d.,]*(?:\s*\|\s*\d[\d.,]*)+$")


def _normalize_wrapped_table_lines(lines: list[str]) -> list[str]:
    """Structurally merge multi-line vertically centered PDF table cells without hardcoding values."""
    merged: list[str] = []
    idx = 0
    total = len(lines)
    while idx < total:
        cur = lines[idx]
        # Pattern A: 2-line value cell ('Sebenar' above grade row + '(Room Type)' below grade row)
        if (
            cur == "Sebenar"
            and idx + 2 < total
            and lines[idx + 2].startswith("(")
            and lines[idx + 2].endswith(")")
            and "|" not in lines[idx + 1]
        ):
            merged.append(f"{lines[idx + 1]} | {cur} {lines[idx + 2]}")
            idx += 3
            continue

        # Pattern B: 2-line grade label ('Utama/Khas | A' -> '115 | 165' -> 'dan ke atas')
        if (
            idx + 2 < total
            and _PURE_NUMERIC_COLS_RE.match(lines[idx + 1])
            and lines[idx + 2].lower().startswith("dan ")
            and not _PURE_NUMERIC_COLS_RE.match(cur)
        ):
            label = f"{cur.replace(' | ', ' ')} {lines[idx + 2]}".strip()
            merged.append(f"{label} | {lines[idx + 1]}")
            idx += 3
            continue

        merged.append(cur)
        idx += 1
    return merged


def _chunk_layout_pdf_page(
    layout_text: str,
    page_num: int,
    max_chars: int = 1500,
    carry_heading: str = "",
) -> tuple[list[dict], str]:
    """Chunk a single pdftotext -layout page, splitting on numbered section headings and carrying active headings."""
    raw_clean: list[str] = []
    for raw in (layout_text or "").splitlines():
        stripped = raw.strip()
        if not stripped:
            continue
        row = re.sub(r" {2,}", " | ", stripped)
        low_row = row.lower()
        if low_row in ("pekeliling perbendaharaan malaysia | wp1.4", "pekeliling perbendaharaan malaysia", "wp1.4"):
            continue
        if re.match(r"^\d+/\d+$", row) or re.match(r"^[ivx]+$", low_row):
            continue
        raw_clean.append(row)

    clean_lines = _normalize_wrapped_table_lines(raw_clean)
    if not clean_lines:
        return [], carry_heading

    active_sec = carry_heading
    first_is_sec = bool(_SECTION_HEADING_RE.match(clean_lines[0])) and len(clean_lines[0]) <= 100
    if first_is_sec:
        active_sec = clean_lines[0][:90]
        heading = active_sec
    elif active_sec:
        heading = active_sec
    else:
        heading = clean_lines[0][:90]

    chunks: list[dict] = []
    curr_lines: list[str] = []
    if active_sec and not first_is_sec:
        curr_lines.append(f"[Sambungan {active_sec}]")
    curr_len = sum(len(x) + 1 for x in curr_lines)

    for line in clean_lines:
        is_new_sec = bool(_SECTION_HEADING_RE.match(line)) and len(line) <= 100
        if is_new_sec:
            active_sec = line[:90]
            if curr_lines and curr_len > 120:
                chunks.append({
                    "page": page_num,
                    "heading": heading,
                    "text": "\n".join(curr_lines)[: max_chars + 200],
                })
                heading = active_sec
                curr_lines = [line]
                curr_len = len(line) + 1
                continue
            heading = active_sec

        if curr_lines and curr_len + len(line) + 1 > max_chars:
            chunks.append({
                "page": page_num,
                "heading": heading,
                "text": "\n".join(curr_lines)[: max_chars + 200],
            })
            curr_lines = [heading, line] if line != heading else [line]
            curr_len = sum(len(x) + 1 for x in curr_lines)
        else:
            curr_lines.append(line)
            curr_len += len(line) + 1

    if curr_lines:
        body = "\n".join(curr_lines).strip()
        if len(body) > 25:
            chunks.append({
                "page": page_num,
                "heading": heading,
                "text": body[: max_chars + 200],
            })
    return chunks, active_sec


def _ocr_single_pdf_page(filepath: str, page_num: int) -> str:
    """Render a single scanned PDF page via pdftoppm and extract text with Tesseract OCR (cached)."""
    global _OCR_CACHE_DIRTY
    cache = _load_ocr_page_cache()
    try:
        stat = os.stat(filepath)
        cache_key = f"{os.path.relpath(filepath, ROOT_DIR)}::{int(stat.st_mtime)}::{stat.st_size}::p{page_num}"
    except OSError:
        cache_key = ""
    if cache_key and cache_key in cache:
        return cache[cache_key]

    extracted = ""
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            img_prefix = os.path.join(tmpdir, "page")
            subprocess.run(
                ["pdftoppm", "-png", "-r", "150", "-f", str(page_num), "-l", str(page_num), filepath, img_prefix],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=25,
            )
            imgs = sorted(os.path.join(tmpdir, f) for f in os.listdir(tmpdir) if f.endswith(".png"))
            if imgs:
                ocr_proc = subprocess.run(
                    ["tesseract", imgs[0], "stdout"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=30,
                )
                if ocr_proc.returncode == 0:
                    extracted = ocr_proc.stdout.decode("utf-8", errors="ignore").strip()
    except (subprocess.SubprocessError, OSError) as exc:
        logger.debug(f"Page OCR failed on {filepath} p.{page_num}: {exc}")

    if cache_key:
        cache[cache_key] = extracted
        _OCR_CACHE_DIRTY = True
    return extracted


def chunk_document(filepath, cache_meta=None):
    """Chunk document by pages and semantic sections (with multi-page OCR fallback for scanned PDFs)."""
    chunks = []
    ext = os.path.splitext(filepath)[1].lower()

    if ext == ".pdf":
        try:
            res = subprocess.run(["pdfinfo", filepath], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
            info = res.stdout.decode("utf-8", errors="ignore")
            m = re.search(r"Pages:\s+(\d+)", info)
            num_pages = int(m.group(1)) if m else 1
            tabular_mode = _is_tabular_rate_circular(filepath)
            max_page_limit = 101 if tabular_mode else 21
            carry_heading = ""
            lampiran_a_pairs: list[str] = []

            for p in range(1, min(num_pages + 1, max_page_limit)):
                # Skip repetitive blank fill-in form grid pages on WP1.4 while keeping Lampiran D (p.58) & E (p.65) title pages
                if tabular_mode and ((59 <= p <= 64) or (66 <= p <= 73)):
                    continue
                cmd = ["pdftotext", "-layout", "-f", str(p), "-l", str(p), filepath, "-"] if tabular_mode else ["pdftotext", "-f", str(p), "-l", str(p), filepath, "-"]
                res_p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
                txt = res_p.stdout.decode("utf-8", errors="ignore").strip()
                is_ocr = False
                if len(txt) < 40:
                    ocr_txt = _ocr_single_pdf_page(filepath, p)
                    if len(ocr_txt) > len(txt):
                        txt = ocr_txt
                        is_ocr = True
                txt = sanitize_ocr_text(txt)
                if is_ocr:
                    if len(txt) > 30:
                        raw_paras = [para.strip() for para in txt.split("\n\n") if len(para.strip()) > 20]
                        if not raw_paras:
                            raw_paras = [txt]
                        curr_paras: list[str] = []
                        curr_len = 0
                        ocr_limit = 2200 if tabular_mode else 1100
                        first_ln = raw_paras[0].split("\n")[0].strip()
                        heading = (
                            "Pekeliling Bendahari Bil. 10/2026 — Ringkasan Kadar Baharu WP1.4"
                            if (tabular_mode and p == 1)
                            else (first_ln[:80] if first_ln else f"Scanned Page {p}")
                        )
                        for para in raw_paras:
                            if curr_paras and curr_len + len(para) > ocr_limit:
                                chunks.append({
                                    "page": p,
                                    "heading": heading,
                                    "text": "\n\n".join(curr_paras)[: ocr_limit + 100],
                                })
                                curr_paras = []
                                curr_len = 0
                            curr_paras.append(para)
                            curr_len += len(para)
                        if curr_paras:
                            chunks.append({
                                "page": p,
                                "heading": heading,
                                "text": "\n\n".join(curr_paras)[: ocr_limit + 100],
                            })
                elif tabular_mode and len(txt) > 25:
                    page_chunks, carry_heading = _chunk_layout_pdf_page(txt, p, carry_heading=carry_heading)
                    for pc in page_chunks:
                        if "LAMPIRAN A" in pc["heading"].upper() and "SISTEM SARAAN" in pc["text"].upper():
                            for ln in pc["text"].splitlines():
                                m_gr = re.match(r"^(\d{2}(?:/\d{2})?\*{0,2}|19/20 dan ke bawah)\s*\|\s*(\d{1,2})$", ln.strip())
                                if m_gr:
                                    lampiran_a_pairs.append(f"SSM {m_gr.group(1)} = SSPA {m_gr.group(2)}")
                    chunks.extend(page_chunks)
                elif len(txt) > 40:
                    paragraphs = [para.strip() for para in txt.split("\n\n") if len(para.strip()) > 30]
                    if not paragraphs:
                        paragraphs = [txt]

                    for _idx, para in enumerate(paragraphs, 1):
                        heading = para.split("\n")[0][:80]
                        chunks.append({
                            "page": p,
                            "heading": heading,
                            "text": para[:1200]
                        })
            if tabular_mode and lampiran_a_pairs:
                grade_ref_note = "[Kesetaraan Gred Lampiran A: " + "; ".join(lampiran_a_pairs) + "]"
                for chk in chunks:
                    if "9 dan 10" in chk["text"] or "9 hingga 10" in chk["text"]:
                        chk["text"] = f"{chk['text']}\n{grade_ref_note}"
        except (subprocess.SubprocessError, OSError) as exc:
            logger.debug(f"PDF chunking failed on {filepath}: {exc}")

    elif ext == ".docx":
        try:
            with zipfile.ZipFile(filepath, "r") as z:
                xml_content = z.read("word/document.xml")
            tree = ET.fromstring(xml_content)
            current_heading = "Garis Panduan"
            current_text = []

            for p in tree.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"):
                t = "".join(n.text for n in p.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t") if n.text).strip()
                if not t:
                    continue
                if len(t) < 70 and (t.isupper() or re.match(r"^\d+\.", t)):
                    if current_text:
                        chunks.append({"page": 1, "heading": current_heading, "text": " ".join(current_text)[:1200]})
                        current_text = []
                    current_heading = t
                else:
                    current_text.append(t)

            if current_text:
                chunks.append({"page": 1, "heading": current_heading, "text": " ".join(current_text)[:1200]})
        except (zipfile.BadZipFile, KeyError, ET.ParseError, OSError) as exc:
            logger.debug(f"DOCX chunking failed on {filepath}: {exc}")

    if not chunks and cache_meta:
        raw_text = cache_meta.get("raw_text", "").strip()
        if raw_text:
            lines = [line.strip() for line in raw_text.split("\n") if line.strip()]
            for i in range(0, min(len(lines), 30), 6):
                sec = " ".join(lines[i:i+6])
                if len(sec) > 30:
                    chunks.append({"page": 1, "heading": lines[i][:60], "text": sec[:1000]})

    return chunks

def run_ingestion(force_reembed=False):
    ai = AIProvider()
    if force_reembed:
        ai.require_working_embeddings()
    circulars, forms = read_excel_tracker(EXCEL_FILE)
    logger.info(f"Loaded {len(circulars)} circulars and {len(forms)} forms from {EXCEL_FILE}")

    cache = {}
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, "r") as f:
                cache = json.load(f)
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning(f"Failed to load metadata cache {CACHE_FILE}: {exc}")

    db_url = os.environ.get("DATABASE_URL", "").strip()
    use_postgres = bool(db_url)
    pg_con = None
    sqlite_con = None

    if use_postgres:
        try:
            import psycopg2
            pg_con = psycopg2.connect(db_url)
            pg_con.autocommit = True
            logger.info("Connected to PostgreSQL for ingestion.")
        except Exception as e:
            logger.warning(f"Failed to connect to PostgreSQL ({e}). Using SQLite.")
            use_postgres = False

    if not use_postgres:
        setup_sqlite(SQLITE_DB)
        sqlite_con = sqlite3.connect(SQLITE_DB, timeout=60.0)
        sqlite_con.execute("PRAGMA busy_timeout = 60000;")
        logger.info(f"Using SQLite database: {SQLITE_DB}")

    # 1. Ingest Circulars
    print("\n[*] Ingesting circulars metadata...")
    for c in circulars:
        c_path = c["file_path"].replace("\\", "/")
        if use_postgres:
            with pg_con.cursor() as cur:
                cur.execute("""
                    INSERT INTO circulars (id, ref_no, title, department, category, effective_date, status, supersedes, required_forms, file_path)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        ref_no = EXCLUDED.ref_no, title = EXCLUDED.title, status = EXCLUDED.status, required_forms = EXCLUDED.required_forms, file_path = EXCLUDED.file_path;
                """, (c["id"], c["ref_no"], c["title"], c["department"], c["category"], c["effective_date"], c["status"], c["supersedes"], c["required_forms"], c_path))
        else:
            sqlite_con.execute("""
                INSERT OR REPLACE INTO circulars (id, ref_no, title, department, category, effective_date, status, supersedes, required_forms, file_path)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (c["id"], c["ref_no"], c["title"], c["department"], c["category"], c["effective_date"], c["status"], c["supersedes"], c["required_forms"], c_path))

    # 2. Ingest Forms
    print("[*] Ingesting required forms & checklists...")
    for f in forms:
        f_path = f["file_path"].replace("\\", "/")
        # A file moved out of circular_forms/ (e.g. a personal filled copy) must not stay listed as a form.
        if not os.path.exists(os.path.join(ROOT_DIR, f_path)):
            # Rows are upserted, never pruned: drop the earlier row too, or the moved file stays listed with a dead path.
            if use_postgres:
                with pg_con.cursor() as cur:
                    cur.execute("DELETE FROM required_documents_forms WHERE id = %s;", (f["id"],))
            else:
                sqlite_con.execute("DELETE FROM required_documents_forms WHERE id = ?;", (f["id"],))
            continue
        if use_postgres:
            with pg_con.cursor() as cur:
                cur.execute("""
                    INSERT INTO required_documents_forms (id, form_code, form_title, department, related_circular, project_activity_type, is_mandatory, file_path, file_format, notes)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        form_code = EXCLUDED.form_code, form_title = EXCLUDED.form_title, related_circular = EXCLUDED.related_circular, file_path = EXCLUDED.file_path;
                """, (f["id"], f["form_code"], f["form_title"], f["department"], f["related_circular"], f["project_activity_type"], f["is_mandatory"], f_path, f["file_format"], f["notes"]))
        else:
            sqlite_con.execute("""
                INSERT OR REPLACE INTO required_documents_forms (id, form_code, form_title, department, related_circular, project_activity_type, is_mandatory, file_path, file_format, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (f["id"], f["form_code"], f["form_title"], f["department"], f["related_circular"], f["project_activity_type"], f["is_mandatory"], f_path, f["file_format"], f["notes"]))

    # 3. Chunk Documents & Generate Embeddings
    print("[*] Parsing documents into semantic chunks...")
    chunks_to_insert = []

    for c in circulars:
        rel_path = c["file_path"].replace("\\", "/")
        full_path = os.path.join(ROOT_DIR, rel_path)
        if not os.path.exists(full_path):
            continue

        cache_meta = cache.get(full_path)
        chunks = chunk_document(full_path, cache_meta=cache_meta)

        for chk_idx, chk in enumerate(chunks, 1):
            chunk_id = f"CHK-{c['id']}-{chk_idx:03d}"
            heading = chk["heading"]
            page = chk["page"]
            text = chk["text"]
            chunk_status = c["status"]

            # Append supersession record to Page 1 of Active circulars so queries on replaced refs match p.1
            if chk_idx == 1 and chunk_status == "Active" and (c.get("supersedes") or "").strip():
                text = f"{text}\n[Rekod Pembatalan / Menggantikan: {c['supersedes'].strip()}]"

            # Isolate PB 2/2025 (CIRC-BEN-095): keep cover & MOF abolition notice (pp. 1-6) Active, supersede 2024 WP1.4 extract (pp. 7+)
            if "pekeliling-bendahari-_bil2-mansuh-tambang-gantian" in rel_path.lower() and page >= 7:
                chunk_status = "Superseded"

            # Clause-level form mapping
            chunk_forms = c["required_forms"]
            combined_clause = (heading + " " + text).lower()
            if _is_tabular_rate_circular(rel_path):
                is_overseas_sec = (
                    (27 <= page <= 35)
                    or page == 44
                    or (page == 45 and "13.2" in text and "14." not in text)
                    or (54 <= page <= 57)
                    or page >= 65
                )
                if "17.1" in text and "17.2" in text:
                    chunk_forms = (
                        "Lampiran D (Borang Tuntutan Elaun Perjalanan Dalam Negeri WP1.4 — Semenanjung, Sabah, Sarawak & WP Labuan), "
                        "Lampiran E (Borang Tuntutan Elaun Perjalanan Luar Negeri WP1.4 — luar Malaysia sahaja)"
                    )
                elif is_overseas_sec:
                    chunk_forms = "Lampiran E (Borang Tuntutan Elaun Perjalanan Luar Negeri WP1.4 — luar Malaysia sahaja)"
                else:
                    chunk_forms = "Lampiran D (Borang Tuntutan Elaun Perjalanan Dalam Negeri WP1.4 — Semenanjung, Sabah, Sarawak & WP Labuan)"
            elif re.search(r"\bgra\b", combined_clause) or "pembantu penyelidik" in combined_clause:
                chunk_forms = "Borang RMC 008 (Borang Permohonan RA dan GRA)"
            elif "pendaftaran projek" in combined_clause or ("raiis" in combined_clause and "perundingan" not in combined_clause):
                chunk_forms = "Borang RMC 001 (Pendaftaran Projek RaIIS)"

            chunks_to_insert.append({
                "chunk_id": chunk_id,
                "circular_id": c["id"],
                "circular_ref_no": c["ref_no"],
                "department": c["department"],
                "status": chunk_status,
                "section_heading": heading,
                "page_number": page,
                "chunk_text": text,
                "required_forms": chunk_forms,
                "doc_type": "circular",
                "embed_input": f"{c['ref_no']}: {heading}\n{text}"
            })

    # PTJ administrative forms (FORM-*) are chunked so they can be retrieved as primary sources
    for f in forms:
        rel_path = f["file_path"].replace("\\", "/")
        full_path = os.path.join(ROOT_DIR, rel_path)
        if not os.path.exists(full_path):
            continue

        chunks = chunk_document(full_path, cache_meta=cache.get(full_path))
        form_label = f"{f['form_code']} - {f['form_title']}"
        form_status = (
            "Superseded"
            if "superseded" in f"{f.get('notes', '')} {f.get('related_circular', '')}".lower()
            else "Active"
        )
        for chk_idx, chk in enumerate(chunks, 1):
            chunks_to_insert.append({
                "chunk_id": f"CHK-{f['id']}-{chk_idx:03d}",
                "circular_id": f["id"],
                "circular_ref_no": f["form_code"],
                "department": f["department"],
                "status": form_status,
                "section_heading": chk["heading"],
                "page_number": chk["page"],
                "chunk_text": chk["text"],
                "required_forms": form_label,
                "doc_type": "admin_form",
                "embed_input": f"{form_label}: {chk['heading']}\n{chk['text']}"
            })

    total_chunks = len(chunks_to_insert)
    _save_ocr_page_cache()

    # 4. Check existing embeddings for incremental ingestion (keyed by sha256(chunk_text.strip()))
    existing_embeddings = (
        {}
        if force_reembed
        else load_existing_embeddings(use_postgres, pg_con, sqlite_con)
    )

    new_chunks = [
        ch for ch in chunks_to_insert
        if ai.needs_embedding(existing_embeddings.get(text_hash(ch["chunk_text"])), ch["embed_input"])
    ]
    if new_chunks:
        print(f"[*] Found {len(new_chunks)} new/unembedded chunks out of {total_chunks} total. Generating embeddings...")
        batch_size = 50
        delay = 4.2 if ai.embedding_provider == "gemini" else 0  # Gemini free-tier rate limit
        total_batches = (len(new_chunks) + batch_size - 1) // batch_size
        for b_idx in range(total_batches):
            start = b_idx * batch_size
            batch = new_chunks[start:start + batch_size]
            batch_texts = [ch["embed_input"] for ch in batch]
            batch_embs = ai.batch_get_embeddings(batch_texts, batch_size=batch_size, delay=0)
            for idx, ch in enumerate(batch):
                emb = batch_embs[idx] if idx < len(batch_embs) else [0.0] * 768
                existing_embeddings[text_hash(ch["chunk_text"])] = emb
            print(f"  [+] Embedded {min(start + batch_size, len(new_chunks))}/{len(new_chunks)} new chunks")
            if b_idx + 1 < total_batches and delay > 0:
                time.sleep(delay)
    else:
        print(f"[*] All {total_chunks} chunks already have valid embeddings. (Incremental skip)")

    print(f"[*] Storing {total_chunks} chunks into database...")
    valid_chunk_ids = set()
    for ch in chunks_to_insert:
        valid_chunk_ids.add(ch["chunk_id"])
        embedding = existing_embeddings.get(text_hash(ch["chunk_text"]), [0.0] * 768)
        if use_postgres:
            with pg_con.cursor() as cur:
                cur.execute("""
                    INSERT INTO document_chunks (chunk_id, circular_id, circular_ref_no, department, status, section_heading, page_number, chunk_text, required_forms, doc_type, embedding)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (chunk_id) DO UPDATE SET
                        circular_id = EXCLUDED.circular_id, circular_ref_no = EXCLUDED.circular_ref_no,
                        department = EXCLUDED.department, status = EXCLUDED.status,
                        section_heading = EXCLUDED.section_heading, page_number = EXCLUDED.page_number,
                        chunk_text = EXCLUDED.chunk_text, required_forms = EXCLUDED.required_forms,
                        doc_type = EXCLUDED.doc_type, embedding = EXCLUDED.embedding;
                """, (ch["chunk_id"], ch["circular_id"], ch["circular_ref_no"], ch["department"], ch["status"], ch["section_heading"], ch["page_number"], ch["chunk_text"], ch["required_forms"], ch.get("doc_type", "circular"), embedding))
        else:
            sqlite_con.execute("""
                INSERT OR REPLACE INTO document_chunks (chunk_id, circular_id, circular_ref_no, department, status, section_heading, page_number, chunk_text, required_forms, doc_type, embedding_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (ch["chunk_id"], ch["circular_id"], ch["circular_ref_no"], ch["department"], ch["status"], ch["section_heading"], ch["page_number"], ch["chunk_text"], ch["required_forms"], ch.get("doc_type", "circular"), json.dumps(embedding)))

    if sqlite_con and valid_chunk_ids:
        cur = sqlite_con.cursor()
        existing_circ_cids = [
            r[0]
            for r in cur.execute(
                "SELECT chunk_id FROM document_chunks WHERE doc_type IN ('circular', 'admin_form');"
            )
        ]
        stale_cids = [cid for cid in existing_circ_cids if cid not in valid_chunk_ids]
        if stale_cids:
            print(f"[*] Pruning {len(stale_cids)} stale/shifted circular chunks from document_chunks...")
            for i in range(0, len(stale_cids), 500):
                batch_ids = stale_cids[i : i + 500]
                placeholders = ",".join("?" for _ in batch_ids)
                sqlite_con.execute(
                    f"DELETE FROM document_chunks WHERE chunk_id IN ({placeholders});",
                    batch_ids,
                )

    if sqlite_con:
        sqlite_con.commit()
    if pg_con:
        pg_con.commit()

    if sqlite_con:
        print("[*] Building SQLite FTS5 Full-Text Search index...")
        rebuild_sqlite_fts(sqlite_con)
        sqlite_con.close()

    if pg_con:
        pg_con.close()

    print("\n" + "=" * 70)
    print("  INGESTION & CHUNKING COMPLETE!")
    print(f"  • Circulars Ingested:    {len(circulars)}")
    print(f"  • Forms Ingested:        {len(forms)}")
    print(f"  • Total Chunks Indexed:  {total_chunks}")
    print("=" * 70)

if __name__ == "__main__":
    run_ingestion()

