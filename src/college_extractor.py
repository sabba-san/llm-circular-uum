#!/usr/bin/env python3
"""
Multi-Format Text Extractor & Semantic Chunker for UUM College Documents
Handles:
  - PDF: page-by-page via pdftotext, with tesseract OCR fallback for scanned pages
  - DOCX: XML parsing from word/document.xml with heading detection
  - DOC: legacy Word 97-2003 binary stream extraction (ASCII + UTF-16LE)
  - JPG/PNG: direct OCR extraction via tesseract
  - ZIP: redirected to pre-extracted chapter PDFs
"""

import os
import re
import tempfile
import zipfile
import subprocess
import logging
import xml.etree.ElementTree as ET

logger = logging.getLogger("CollegeExtractor")

def _is_calendar_pdf(filepath: str) -> bool:
    """Detect tabular Academic Calendar PDFs that require pdftotext -layout preservation."""
    low = (filepath or "").lower()
    return any(k in low for k in ("01_academic_calendars", "academic_calendar", "academic calendar", "kalendar akademik", "kalendar_akademik", "takwim"))


def _extract_layout_calendar_chunks(filepath: str, max_pages: int = 20) -> list[dict]:
    """Extract row-aligned tabular chunks from Academic Calendar PDFs using pdftotext -layout."""
    try:
        res = subprocess.run(
            ["pdftotext", "-layout", filepath, "-"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=20,
        )
        full_text = res.stdout.decode("utf-8", errors="ignore")
    except (subprocess.SubprocessError, OSError) as exc:
        logger.debug(f"pdftotext -layout failed on {filepath}: {exc}")
        return []

    if len(full_text.strip()) < 50:
        return []

    chunks: list[dict] = []
    pages = full_text.split("\x0c")
    for p_idx in range(min(len(pages), max_pages)):
        p = p_idx + 1
        raw_lines = [ln.rstrip() for ln in pages[p_idx].splitlines()]
        clean_lines = [re.sub(r" {2,}", " | ", ln.strip()) for ln in raw_lines if ln.strip()]
        if not clean_lines:
            continue

        # Capture top page header lines (e.g., title + campus scope) to repeat on split chunks
        page_banner = clean_lines[0]
        if len(clean_lines) > 1 and ("APPLIES" in clean_lines[1].upper() or "UNIVERSITI" in clean_lines[1].upper()):
            page_banner = f"{clean_lines[0]}\n{clean_lines[1]}"

        heading = clean_lines[0][:100]
        curr_lines: list[str] = []
        curr_len = 0

        for line in clean_lines:
            up = line.upper()
            is_major_break = (
                (up.startswith("SECOND SEMESTER") or up.startswith("PUBLIC HOLIDAYS"))
                and curr_len > 200
            )
            if is_major_break:
                chunks.append({
                    "page": p,
                    "heading": heading[:100],
                    "text": "\n".join(curr_lines)[:1900],
                })
                heading = line[:100]
                curr_lines = [page_banner, line] if page_banner not in line else [line]
                curr_len = sum(len(x) for x in curr_lines)
                continue

            if up.startswith(("FIRST SEMESTER", "SECOND SEMESTER", "PUBLIC HOLIDAYS")):
                heading = line[:100]

            if curr_len >= 1350:
                chunks.append({
                    "page": p,
                    "heading": heading[:100],
                    "text": "\n".join(curr_lines)[:1900],
                })
                curr_lines = [page_banner, line]
                curr_len = sum(len(x) for x in curr_lines)
            else:
                curr_lines.append(line)
                curr_len += len(line) + 1

        if curr_lines:
            chunks.append({
                "page": p,
                "heading": heading[:100],
                "text": "\n".join(curr_lines)[:1900],
            })

    return chunks


def _ocr_pdf_page_range(filepath: str, start_page: int, end_page: int) -> list[dict]:
    """OCR a contiguous range of scanned PDF pages in small batches with explicit timeouts."""
    out: list[dict] = []
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            batch_size = 5
            for batch_start in range(start_page, end_page + 1, batch_size):
                batch_end = min(batch_start + batch_size - 1, end_page)
                img_prefix = os.path.join(tmpdir, f"b{batch_start}_page")
                subprocess.run(
                    ["pdftoppm", "-png", "-r", "150", "-f", str(batch_start), "-l", str(batch_end), filepath, img_prefix],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=30,
                )
                imgs = sorted(
                    f for f in os.listdir(tmpdir) if f.startswith(f"b{batch_start}_page") and f.endswith(".png")
                )
                for offset, img_name in enumerate(imgs):
                    p_num = batch_start + offset
                    ocr_proc = subprocess.run(
                        ["tesseract", os.path.join(tmpdir, img_name), "stdout"],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        timeout=25,
                    )
                    if ocr_proc.returncode == 0:
                        ocr_txt = ocr_proc.stdout.decode("utf-8", errors="ignore").strip()
                        if len(ocr_txt) > 30:
                            out.append({
                                "page": p_num,
                                "heading": f"Scanned Page {p_num}",
                                "text": ocr_txt[:1400],
                            })
    except (subprocess.SubprocessError, OSError) as exc:
        logger.debug(f"PDF OCR failed on {filepath} ({start_page}-{end_page}): {exc}")
    return out


def extract_chunks_from_pdf(filepath, max_pages=150, max_ocr_pages=35):
    """Extract page-level chunks from PDF using fast pdftotext; fallback to batched OCR for scanned documents."""
    if _is_calendar_pdf(filepath):
        cal_chunks = _extract_layout_calendar_chunks(filepath, max_pages=max_pages)
        if cal_chunks:
            return cal_chunks

    chunks = []
    try:
        res = subprocess.run(["pdftotext", filepath, "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
        full_text = res.stdout.decode("utf-8", errors="ignore")
    except (subprocess.SubprocessError, OSError) as exc:
        logger.debug(f"pdftotext failed on {filepath}: {exc}")
        full_text = ""

    # If the entire PDF has almost no text (< 100 chars), it is a scanned document -> batched OCR up to max_ocr_pages
    if len(full_text.strip()) < 100:
        total_pages = max_ocr_pages
        try:
            info_res = subprocess.run(["pdfinfo", filepath], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
            m_pg = re.search(r"Pages:\s+(\d+)", info_res.stdout.decode("utf-8", errors="ignore"))
            if m_pg:
                total_pages = min(int(m_pg.group(1)), max_ocr_pages)
        except (subprocess.SubprocessError, OSError):
            total_pages = min(5, max_ocr_pages)
        return _ocr_pdf_page_range(filepath, 1, max(1, total_pages))

    pages = full_text.split("\x0c") if full_text else []
    limit_pages = min(len(pages), max_pages)

    for p_idx in range(limit_pages):
        p = p_idx + 1
        page_text = pages[p_idx].strip()
        if not page_text or len(page_text) < 30:
            continue

        # Split page text into semantic paragraphs
        raw_paras = [para.strip() for para in page_text.split("\n\n") if len(para.strip()) > 25]
        if not raw_paras:
            raw_paras = [page_text]

        curr_text = []
        curr_len = 0
        heading = f"Page {p}"

        for para in raw_paras:
            first_line = para.split("\n")[0].strip()
            if len(first_line) < 80 and (first_line.isupper() or re.match(r"^\d+[\.\)]", first_line) or "BAB" in first_line.upper() or "SECTION" in first_line.upper()):
                heading = first_line

            curr_text.append(para)
            curr_len += len(para)

            if curr_len >= 800:
                chunks.append({
                    "page": p,
                    "heading": heading[:100],
                    "text": "\n".join(curr_text)[:1400]
                })
                curr_text = []
                curr_len = 0

        if curr_text:
            chunks.append({
                "page": p,
                "heading": heading[:100],
                "text": "\n".join(curr_text)[:1400]
            })

    return chunks

def extract_chunks_from_docx(filepath):
    """Extract structured paragraphs and headings from modern DOCX files."""
    chunks = []
    try:
        with zipfile.ZipFile(filepath, "r") as z:
            xml_content = z.read("word/document.xml")
        tree = ET.fromstring(xml_content)

        current_heading = "General"
        current_paras: list[str] = []
        current_len = 0

        for p in tree.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"):
            t = "".join(n.text for n in p.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t") if n.text).strip()
            if not t:
                continue

            # Heading candidate: short uppercase or numbered line
            if len(t) < 70 and (t.isupper() or re.match(r"^\d+[\.\)]", t) or "BAHAGIAN" in t.upper() or "PART" in t.upper()):
                if current_paras:
                    chunks.append({
                        "page": 1,
                        "heading": current_heading[:100],
                        "text": "\n".join(current_paras)[:1400]
                    })
                    current_paras = []
                    current_len = 0
                current_heading = t
            else:
                current_paras.append(t)
                current_len += len(t)
                if current_len >= 800:
                    chunks.append({
                        "page": 1,
                        "heading": current_heading[:100],
                        "text": "\n".join(current_paras)[:1400]
                    })
                    current_paras = []
                    current_len = 0

        if current_paras:
            chunks.append({
                "page": 1,
                "heading": current_heading[:100],
                "text": "\n".join(current_paras)[:1400]
            })
    except (zipfile.BadZipFile, KeyError, ET.ParseError, OSError) as exc:
        logger.debug(f"DOCX extraction failed on {filepath}: {exc}")
    return chunks

def extract_chunks_from_doc(filepath):
    """Extract text from legacy Word 97-2003 binary compound documents (.doc)."""
    chunks = []
    try:
        with open(filepath, "rb") as f:
            raw = f.read()

        # Try UTF-16LE strings (standard in Word 97-2003 OLE)
        utf16_words = re.findall(b"(?:[\x20-\x7E]\x00){4,}", raw)
        utf16_text = "\n".join(w.decode("utf-16le", errors="ignore").strip() for w in utf16_words if len(w.strip()) > 3)

        # Try ASCII strings
        ascii_words = re.findall(rb"[\x20-\x7E]{4,}", raw)
        ascii_text = "\n".join(w.decode("latin1", errors="ignore").strip() for w in ascii_words if len(w.strip()) > 3)

        chosen = utf16_text if len(utf16_text) > len(ascii_text) else ascii_text
        lines = [line.strip() for line in chosen.split("\n") if len(line.strip()) > 4]

        current_heading = "Form Content"
        curr_paras: list[str] = []
        curr_len = 0

        for line in lines:
            if len(line) < 60 and (line.isupper() or re.match(r"^\d+[\.\)]", line)):
                if curr_paras:
                    chunks.append({
                        "page": 1,
                        "heading": current_heading[:100],
                        "text": "\n".join(curr_paras)[:1400]
                    })
                    curr_paras = []
                    curr_len = 0
                current_heading = line
            else:
                curr_paras.append(line)
                curr_len += len(line)
                if curr_len >= 800:
                    chunks.append({
                        "page": 1,
                        "heading": current_heading[:100],
                        "text": "\n".join(curr_paras)[:1400]
                    })
                    curr_paras = []
                    curr_len = 0

        if curr_paras:
            chunks.append({
                "page": 1,
                "heading": current_heading[:100],
                "text": "\n".join(curr_paras)[:1400]
            })
    except OSError as exc:
        logger.debug(f"DOC extraction failed on {filepath}: {exc}")
    return chunks

def extract_chunks_from_image(filepath):
    """Extract text from image files (JPG, PNG) using Tesseract OCR."""
    chunks = []
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            ocr_out = os.path.join(tmpdir, "ocr")
            subprocess.run(
                ["tesseract", filepath, ocr_out],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=30,
            )
            txt_file = ocr_out + ".txt"
            if os.path.exists(txt_file):
                with open(txt_file, "r", encoding="utf-8", errors="ignore") as f:
                    txt = f.read().strip()
                if len(txt) > 20:
                    lines = [line.strip() for line in txt.split("\n") if line.strip()]
                    heading = lines[0][:80] if lines else "Infographic / Scanned Form"
                    chunks.append({
                        "page": 1,
                        "heading": heading,
                        "text": txt[:1400]
                    })
    except (subprocess.SubprocessError, OSError) as exc:
        logger.debug(f"Image OCR failed on {filepath}: {exc}")
    return chunks

def extract_document_chunks(filepath, max_pages=150):
    """Route document to appropriate extractor by extension and return list of chunks."""
    ext = os.path.splitext(filepath)[1].lower()

    if ext == ".pdf":
        return extract_chunks_from_pdf(filepath, max_pages=max_pages)
    elif ext == ".docx":
        return extract_chunks_from_docx(filepath)
    elif ext == ".doc":
        return extract_chunks_from_doc(filepath)
    elif ext in [".png", ".jpg", ".jpeg"]:
        return extract_chunks_from_image(filepath)
    elif ext == ".zip":
        # Check if pre-extracted directory exists
        extracted_dir = filepath[:-4] + "_extracted"
        if os.path.exists(extracted_dir):
            nested_chunks = []
            for root, _, files in os.walk(extracted_dir):
                for f in sorted(files):
                    if f.endswith(".pdf"):
                        fpath = os.path.join(root, f)
                        c_title = os.path.splitext(f)[0]
                        sub_chunks = extract_chunks_from_pdf(fpath, max_pages=50)
                        for sc in sub_chunks:
                            sc["heading"] = f"{c_title} - {sc['heading']}"[:100]
                            nested_chunks.append(sc)
            return nested_chunks
    return []

