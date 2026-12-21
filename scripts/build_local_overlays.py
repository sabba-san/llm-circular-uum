#!/usr/bin/env python3
"""
Local geometry-based original-layout overlay generator for PDF and rendered .doc forms.

Uses pdftoppm (via src.form_overlay.page_images), PIL/numpy blank-underline and table-cell
detectors, and tesseract TSV word coordinates — zero Gemini or cloud vision calls.

Usage:
    ./venv/bin/python scripts/build_local_overlays.py --batch office|rest|all [--force] [--limit N] [--doc-id ID]
"""

import argparse
import csv
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from typing import Any

import numpy as np
from PIL import Image

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from src.form_overlay import MAX_PAGES, page_images  # noqa: E402
from src.search import CONVERTED_FORMS_PREFIX, UUMAssistant, overlay_json_rel_path  # noqa: E402

APPROVER_SECTION_RE = re.compile(
    r"\b(?:kelulusan|untuk\s+kegunaan|for\s+office\s+use|office\s+use|kegunaan\s+pejabat|"
    r"kegunaan\s+bendahari|kegunaan\s+rmc|pengesahan\s+ketua|perakuan\s+ketua|persetujuan\s+ketua|"
    r"ulasan\s+ketua|ulasan\s+dekan|ulasan\s+bahagian\s+kewangan|dean\s*/?\s*head|"
    r"disahkan\s+oleh|diluluskan\s+oleh|disemak\s+oleh|sokongan\s+dekan|perakuan\s+dekan|"
    r"naib\s+canselor|pengerusi\s+lpu|ketua\s+setiausaha)\b",
    re.IGNORECASE,
)
APPROVER_LABEL_RE = re.compile(
    r"\b(?:ketua\s+jabatan|ketua\s+ptj|ketua\s+pusat|timbalan\s+dekan|dekan|dean|"
    r"naib\s+canselor|pengarah|pengerusi|diluluskan|disahkan|disemak|untuk\s+kegunaan|"
    r"office\s+use|urusetia|ketua\s+setiausaha|pegawai\s+kewangan|pejabat\s+bendahari|"
    r"kelulusan|sokongan\s+ketua|ulasan\s+ketua|ulasan\s+dekan|cop\s+rasmi\s+ketua)\b",
    re.IGNORECASE,
)
SECTION_HEADING_RE = re.compile(
    r"^(?:(?:BAHAGIAN|SECTION|PART)\s+[A-Z0-9]+|[A-H]\.\s+[A-Z]|UNTUK\s+KEGUNAAN|FOR\s+OFFICE\s+USE|"
    r"(?:MAKLUMAT|BUTIR|KELULUSAN|PENGESAHAN|PERAKUAN|SENARAI|JUSTIFIKASI)\b)",
    re.IGNORECASE,
)
SIGNATURE_RE = re.compile(r"\b(?:tandatangan|t\.?t\.?|signature|singnature)\b", re.IGNORECASE)
DATE_RE = re.compile(r"\b(?:tarikh|date|hingga|tempoh\s+dari)\b", re.IGNORECASE)
NUMBER_RE = re.compile(r"\b(?:jumlah|bilangan|kuantiti|amaun|rm\b|kos|bajet|perbelanjaan|total|amount|days|hari)\b", re.IGNORECASE)
FREETEXT_RE = re.compile(
    r"\b(?:tujuan|sebab|catatan|alamat|justifikasi|ulasan|keterangan|ringkasan|cadangan|"
    r"reason|address|purpose|remarks|justification|description|abstrak|objektif)\b",
    re.IGNORECASE,
)
NOISE_WORD_RE = re.compile(r"^[\W_]+$")
SKIP_LABEL_RE = re.compile(
    r"^(?:s\.?k\.?|perhatian|nota|note|p\.?s\.?|lampiran|universiti\s+utara|jabatan\s+bendahari|"
    r"pejabat\s+pendaftar|sila\s+|potong\s+mana|maklumat\s+kerja\s+lebih\s+masa|maklumat\s+penting|"
    r"borang\s+|faks|tel\b|utara\s+malaysia|mengikut\s+|sertakan\s+|saya\s+bersetuju|diluluskan/tidak)",
    re.IGNORECASE,
)
PROSE_NOISE_RE = re.compile(
    r"\b(?:hendaklah|tertakluk|sertakan|mengikut\s+perkara|faks\s*:|www\.|http|borang\s+tempahan\s+hendaklah|"
    r"maklumat\s+penting|potong\s+mana|simpanan\s+fail|dengan\s+syarat)\b",
    re.IGNORECASE,
)


def _slug(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")[:34] or "field"


def _estimate_skew(img: Image.Image) -> float:
    """Estimate page scan tilt in degrees via fine horizontal dark-pixel projection variance."""
    small = img.convert("L")
    small.thumbnail((1000, 1000))
    arr = np.array(small)
    thresh = min(175, max(115, int(np.percentile(arr, 12)) + 25))
    dark = (arr < thresh).astype(np.uint8) * 255
    best_angle, best_var = 0.0, -1.0
    for angle in np.linspace(-2.4, 2.4, 33):
        rot = Image.fromarray(dark).rotate(float(angle), resample=Image.Resampling.NEAREST, fillcolor=0)
        var = float(np.var(np.array(rot).sum(axis=1)))
        if var > best_var:
            best_var, best_angle = var, float(angle)
    return round(best_angle, 2)


def _ocr_words(img: Image.Image) -> list[dict[str, Any]]:
    """Run tesseract TSV on a PIL image and return normalized word dicts."""
    W, H = img.size
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
        tmp_path = tf.name
        img.save(tmp_path, "PNG")
    try:
        res = subprocess.run(
            ["tesseract", tmp_path, "stdout", "--psm", "6", "tsv"],
            capture_output=True,
            text=True,
            timeout=30,
        )
    finally:
        if os.path.isfile(tmp_path):
            os.remove(tmp_path)
    words: list[dict[str, Any]] = []
    for row in csv.DictReader(io.StringIO(res.stdout), delimiter="\t"):
        txt = (row.get("text") or "").strip()
        try:
            conf = float(row.get("conf") or -1)
        except ValueError:
            conf = -1.0
        if not txt or conf < 25:
            continue
        x, y, w, h = int(row["left"]), int(row["top"]), int(row["width"]), int(row["height"])
        if w <= 1 or h <= 2 or h / H > 0.08:
            continue
        words.append(
            {
                "text": txt,
                "x0": x / W,
                "y0": y / H,
                "x1": (x + w) / W,
                "y1": (y + h) / H,
                "line_key": (row["block_num"], row["par_num"], row["line_num"]),
            }
        )
    return words


def _group_lines(words: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Group OCR words into visual lines sorted top-to-bottom."""
    by_key: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for w in words:
        by_key.setdefault(w["line_key"], []).append(w)
    lines = []
    for wlist in by_key.values():
        wlist.sort(key=lambda w: w["x0"])
        real = [w for w in wlist if not NOISE_WORD_RE.match(w["text"]) or w["text"] == ":"]
        if not real:
            continue
        lines.append(
            {
                "words": real,
                "text": " ".join(w["text"] for w in real),
                "x0": min(w["x0"] for w in real),
                "y0": min(w["y0"] for w in real),
                "x1": max(w["x1"] for w in real),
                "y1": max(w["y1"] for w in real),
            }
        )
    lines.sort(key=lambda ln: (ln["y0"], ln["x0"]))
    return lines


def _detect_underlines(gray: np.ndarray) -> list[tuple[float, float, float]]:
    """Return sorted (y, x0, x1) normalized horizontal blank/dotted underline segments."""
    H, W = gray.shape
    thresh = min(175, max(115, int(np.percentile(gray, 12)) + 25))
    dark = gray < thresh
    # Bridge up to 4px gaps for dotted lines (......) and light scanned underscores.
    dil = dark.copy()
    for shift in (1, 2, 3, 4):
        dil[:, shift:] |= dark[:, :-shift]
    segs: list[tuple[int, int, int]] = []
    min_px = max(35, int(W * 0.05))
    for y in range(int(H * 0.13), int(H * 0.91)):
        row = dil[y]
        in_run, s = False, 0
        for x in range(int(W * 0.05), int(W * 0.96)):
            if row[x] and not in_run:
                in_run, s = True, x
            elif not row[x] and in_run:
                if x - s >= min_px:
                    segs.append((y, s, x))
                in_run = False
        if in_run and int(W * 0.96) - s >= min_px:
            segs.append((y, s, int(W * 0.96)))

    # Merge tilted staircase pieces of the SAME horizontal line via overlapping/touching x-intervals.
    merged: list[list[int]] = []
    for y, x0, x1 in segs:
        hit: list[int] = []
        for idx, m in enumerate(merged):
            if abs(y - m[1]) <= 4 and x0 <= m[3] + 22 and x1 >= m[2] - 22:
                hit.append(idx)
        if not hit:
            merged.append([y, y, x0, x1])
        else:
            first = merged[hit[0]]
            first[1] = max(first[1], y)
            first[2] = min(first[2], x0)
            first[3] = max(first[3], x1)
            for idx in reversed(hit[1:]):
                other = merged.pop(idx)
                first[0] = min(first[0], other[0])
                first[1] = max(first[1], other[1])
                first[2] = min(first[2], other[2])
                first[3] = max(first[3], other[3])

    out: list[tuple[float, float, float]] = []
    for y0, y1, x0, x1 in merged:
        span = (x1 - x0) / W
        if span < 0.065 or span > 0.76 or (y1 - y0) > 14:
            continue
        yc = (y0 + y1) // 2
        # Skip horizontal borders attached to vertical box walls at BOTH ends.
        v_top = max(0, yc - 18)
        v_bot = min(H, yc + 18)
        left_wall = dark[v_top:v_bot, max(0, x0 - 4) : min(W, x0 + 5)].max(axis=1).mean() > 0.72
        right_wall = dark[v_top:v_bot, max(0, x1 - 5) : min(W, x1 + 4)].max(axis=1).mean() > 0.72
        if left_wall and right_wall:
            continue
        # Verify the writing band immediately above the underline is empty (not underlined heading text).
        above0 = max(0, yc - max(8, int(H * 0.0095)))
        above1 = max(above0 + 1, yc - 2)
        if dark[above0:above1, x0 + 4 : max(x0 + 5, x1 - 4)].mean() > 0.045:
            continue
        out.append((yc / H, x0 / W, x1 / W))
    out.sort(key=lambda t: (round(t[0], 3), t[1]))
    return out


def _detect_empty_cells(gray: np.ndarray) -> list[tuple[float, float, float, float]]:
    """Detect bordered rectangular empty cells inside drawn tables (tolerant of slight scan jitter)."""
    H, W = gray.shape
    thresh = min(180, max(120, int(np.percentile(gray, 12)) + 25))
    dark = gray < thresh
    h_rows = [
        y
        for y in range(int(H * 0.06), int(H * 0.94))
        if dark[max(0, y - 2) : min(H, y + 3), int(W * 0.06) : int(W * 0.94)].max(axis=0).mean() > 0.36
    ]

    def cluster(vals: list[int], gap: int = 8) -> list[int]:
        if not vals:
            return []
        groups: list[list[int]] = [[vals[0]]]
        for v in vals[1:]:
            if v - groups[-1][-1] <= gap:
                groups[-1].append(v)
            else:
                groups.append([v])
        return [sum(g) // len(g) for g in groups]

    hs = cluster(h_rows, 8)
    if len(hs) < 2:
        return []
    cells: list[tuple[float, float, float, float]] = []
    for r in range(len(hs) - 1):
        y0, y1 = hs[r], hs[r + 1]
        if not (int(H * 0.015) <= y1 - y0 <= int(H * 0.22)):
            continue
        # Find vertical borders directly for this row [y0, y1], regardless of how tall the table is.
        row_vs = cluster(
            [
                x
                for x in range(int(W * 0.04), int(W * 0.96))
                if dark[y0 : y1 + 1, max(0, x - 2) : min(W, x + 3)].max(axis=1).mean() > 0.72
            ],
            8,
        )
        for ci in range(len(row_vs) - 1):
            x0, x1 = row_vs[ci], row_vs[ci + 1]
            if not (int(W * 0.08) <= x1 - x0 <= int(W * 0.80)):
                continue
            if (
                dark[max(0, y0 - 8) : min(H, y0 + 9), x0:x1].max(axis=0).mean() < 0.65
                or dark[max(0, y1 - 8) : min(H, y1 + 9), x0:x1].max(axis=0).mean() < 0.65
            ):
                continue
            pad_x, pad_y = max(4, int((x1 - x0) * 0.03)), max(4, int((y1 - y0) * 0.14))
            interior = dark[y0 + pad_y : max(y0 + pad_y + 1, y1 - pad_y), x0 + pad_x : max(x0 + pad_x + 1, x1 - pad_x)]
            if interior.size and interior.mean() < 0.012:
                cells.append(((x0 + 4) / W, (y0 + 3) / H, (x1 - 4) / W, (y1 - 3) / H))
    return cells


def _clean_label(raw: str) -> str:
    txt = re.sub(r"^[(\[]?[a-z0-9ivx]+[.)\]]\s*", "", raw.strip(), flags=re.IGNORECASE)
    txt = re.sub(r"[:._\-|]+$", "", txt).strip()
    txt = re.sub(r"\s+", " ", txt)
    return txt[:80]


def _infer_field_type(label: str, multiline: bool = False) -> str:
    if SIGNATURE_RE.search(label):
        return "signature"
    if DATE_RE.search(label):
        return "date"
    if NUMBER_RE.search(label):
        return "number"
    if multiline or FREETEXT_RE.search(label):
        return "long_text"
    return "text"


def _overlaps_any_word(box: list[float], words: list[dict[str, Any]]) -> bool:
    bx0, by0, bx1, by1 = box
    bh = max(by1 - by0, 0.001)
    for w in words:
        if NOISE_WORD_RE.match(w["text"]):
            continue
        iw = min(bx1, w["x1"]) - max(bx0, w["x0"])
        ih = min(by1, w["y1"]) - max(by0, w["y0"])
        if iw > 0.008 and ih > 0.42 * min(bh, max(w["y1"] - w["y0"], 0.001)):
            return True
    return False


def _boxes_collide(a: list[float], b: list[float]) -> bool:
    iw = min(a[2], b[2]) - max(a[0], b[0])
    ih = min(a[3], b[3]) - max(a[1], b[1])
    if iw <= 0.005 or ih <= 0.005:
        return False
    inter = iw * ih
    min_area = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return min_area > 0 and (inter / min_area) > 0.3


def _section_at_y(y: float, headings: list[tuple[float, str]], fallback: str) -> str:
    cur = fallback
    for hy, title in headings:
        if hy <= y + 0.008:
            cur = title
        else:
            break
    return cur


def _extract_page_fields(img: Image.Image, page_no: int, default_section: str) -> list[dict[str, Any]]:
    gray = np.array(img.convert("L"))
    words = _ocr_words(img)
    lines = _group_lines(words)

    headings: list[tuple[float, str]] = []
    for ln in lines:
        txt = ln["text"].strip()
        if SECTION_HEADING_RE.match(txt) or (len(txt) >= 6 and txt.isupper() and len(re.findall(r"[A-Za-z]", txt)) >= 5):
            headings.append((ln["y0"], txt[:85]))

    raw_fields: list[dict[str, Any]] = []
    used_underlines: set[int] = set()
    underlines = _detect_underlines(gray)

    # 1. Underline-based fields (with stacked multiline merging for free-text fields)
    for idx, (uy, ux0, ux1) in enumerate(underlines):
        if idx in used_underlines:
            continue
        # Tight single-row vertical window so adjacent rows never bleed into the label.
        left_words = [
            w for w in words
            if w["x1"] <= ux0 + 0.020 and w["x0"] >= max(0.04, ux0 - 0.34)
            and abs(((w["y0"] + w["y1"]) / 2) - (uy - 0.006)) <= 0.0095
        ]
        left_words.sort(key=lambda w: w["x0"])
        if len(left_words) > 1:
            kept = [left_words[-1]]
            for w in reversed(left_words[:-1]):
                if kept[-1]["x0"] - w["x1"] <= 0.038:
                    kept.append(w)
                else:
                    break
            left_words = list(reversed(kept))
        label = _clean_label(" ".join(w["text"] for w in left_words))
        # Signature lines often have their label printed just below the underline.
        if not label or len(re.findall(r"[A-Za-z]", label)) < 3:
            below = [
                w for w in words
                if w["y0"] >= uy - 0.002 and w["y0"] <= uy + 0.024
                and w["x0"] >= ux0 - 0.03 and w["x0"] <= ux1 + 0.03
            ]
            below.sort(key=lambda w: w["x0"])
            cand = _clean_label(" ".join(w["text"] for w in below))
            if SIGNATURE_RE.search(cand) or DATE_RE.search(cand):
                label = cand
        if (
            not label
            or len(label) > 55
            or len(re.findall(r"[A-Za-z]", label)) < 3
            or SKIP_LABEL_RE.match(label)
            or PROSE_NOISE_RE.search(label)
        ):
            continue

        # Merge stacked continuation underlines immediately below a free-text field.
        top_y = max(0.01, uy - (0.030 if SIGNATURE_RE.search(label) else 0.017))
        bot_y = uy - 0.001
        bx0, bx1 = ux0 + 0.003, ux1 - 0.002
        multiline = False
        if FREETEXT_RE.search(label):
            cur_y = uy
            for j in range(idx + 1, len(underlines)):
                ny, nx0, nx1 = underlines[j]
                if 0.012 <= ny - cur_y <= 0.038 and abs(nx0 - ux0) <= 0.08 and (nx1 - nx0) >= 0.20:
                    has_left = any(
                        w["x1"] <= nx0 + 0.02 and abs(((w["y0"] + w["y1"]) / 2) - (ny - 0.006)) <= 0.0095
                        for w in words
                        if len(re.findall(r"[A-Za-z]", w["text"])) >= 3
                    )
                    if not has_left:
                        used_underlines.add(j)
                        bot_y = ny - 0.001
                        bx0 = min(bx0, nx0 + 0.003)
                        bx1 = max(bx1, nx1 - 0.002)
                        cur_y = ny
                        multiline = True

        box = [round(bx0, 4), round(top_y, 4), round(bx1, 4), round(bot_y, 4)]
        if box[2] - box[0] < 0.055 or any(_boxes_collide(box, f["box"]) for f in raw_fields) or _overlaps_any_word(box, words):
            continue
        sec = _section_at_y(uy, headings, default_section)
        is_approver = bool(APPROVER_SECTION_RE.search(sec) or APPROVER_LABEL_RE.search(label))
        raw_fields.append(
            {
                "label": label,
                "type": _infer_field_type(label, multiline=multiline),
                "section": sec,
                "page": page_no,
                "box": box,
                "align": "underline",
                "autofill": not is_approver,
            }
        )

    # 2. Empty bordered table cells (paired with label cell to the left)
    for cx0, cy0, cx1, cy1 in _detect_empty_cells(gray):
        box = [round(cx0, 4), round(cy0, 4), round(cx1, 4), round(cy1, 4)]
        if any(_boxes_collide(box, f["box"]) for f in raw_fields) or _overlaps_any_word(box, words):
            continue
        left = [
            w for w in words
            if w["x1"] <= cx0 + 0.006 and w["x0"] >= max(0.04, cx0 - 0.30)
            and w["y0"] >= cy0 - 0.004 and w["y1"] <= cy1 + 0.004
        ]
        left.sort(key=lambda w: (round(w["y0"], 2), w["x0"]))
        label = _clean_label(" ".join(w["text"] for w in left))
        if (
            not label
            or len(label) > 55
            or len(re.findall(r"[A-Za-z]{3,}", label)) < 1
            or sum(c.isalpha() or c.isspace() for c in label) / max(len(label), 1) < 0.72
            or SKIP_LABEL_RE.match(label)
            or PROSE_NOISE_RE.search(label)
        ):
            continue
        sec = _section_at_y(cy0, headings, default_section)
        is_approver = bool(APPROVER_SECTION_RE.search(sec) or APPROVER_LABEL_RE.search(label))
        multiline = (cy1 - cy0) >= 0.042 or bool(FREETEXT_RE.search(label))
        raw_fields.append(
            {
                "label": label,
                "type": _infer_field_type(label, multiline=multiline),
                "section": sec,
                "page": page_no,
                "box": box,
                "align": "center",
                "autofill": not is_approver,
            }
        )

    # 3. Colon-terminated labels with open whitespace to the right (no underline or cell border)
    H, W = gray.shape
    thresh = min(175, max(115, int(np.percentile(gray, 12)) + 25))
    dark = gray < thresh
    for ln in lines:
        if ln["y0"] < 0.13 or ln["y1"] > 0.91:
            continue
        colons = [w for w in ln["words"] if w["text"].endswith(":")]
        for cw in colons:
            lbl_words = [w for w in ln["words"] if w["x1"] <= cw["x1"] + 0.005 and cw["x0"] - w["x0"] <= 0.35]
            label = _clean_label(" ".join(w["text"] for w in lbl_words))
            if not label or len(label) > 55 or len(re.findall(r"[A-Za-z]", label)) < 3 or SKIP_LABEL_RE.match(label) or PROSE_NOISE_RE.search(label):
                continue
            bx0 = cw["x1"] + 0.010
            # Bound right side by next word on same line, or 0.88 page margin.
            right_words = [w for w in words if w["x0"] > bx0 and abs(((w["y0"] + w["y1"]) / 2) - ((cw["y0"] + cw["y1"]) / 2)) <= 0.014]
            bx1 = min([w["x0"] - 0.010 for w in right_words] + [0.88])
            if bx1 - bx0 < 0.12:
                continue
            by0, by1 = max(0.01, cw["y0"] - 0.002), min(0.98, cw["y1"] + 0.004)
            box = [round(bx0, 4), round(by0, 4), round(bx1, 4), round(by1, 4)]
            if any(_boxes_collide(box, f["box"]) for f in raw_fields) or _overlaps_any_word(box, words):
                continue
            strip = dark[int(by0 * H) : max(int(by0 * H) + 1, int(by1 * H)), int(bx0 * W) : max(int(bx0 * W) + 1, int(bx1 * W))]
            if strip.size and strip.mean() > 0.025:
                continue
            sec = _section_at_y(by0, headings, default_section)
            is_approver = bool(APPROVER_SECTION_RE.search(sec) or APPROVER_LABEL_RE.search(label))
            raw_fields.append(
                {
                    "label": label,
                    "type": _infer_field_type(label),
                    "section": sec,
                    "page": page_no,
                    "box": box,
                    "align": "underline",
                    "autofill": not is_approver,
                }
            )

    raw_fields.sort(key=lambda f: (round(f["box"][1], 2), f["box"][0]))
    return raw_fields


def build_local_overlay(source_rel: str, title: str, target_rel: str) -> tuple[str, int, int]:
    """Generate `<rel>.overlay.json` locally. Returns (status, applicant_fields, total_fields)."""
    abs_src = os.path.join(ROOT_DIR, source_rel)
    if source_rel.lower().endswith(".doc"):
        render_rel = CONVERTED_FORMS_PREFIX + source_rel.removeprefix("circular_forms/") + ".render.pdf"
        if not os.path.isfile(os.path.join(ROOT_DIR, render_rel)):
            return "skipped (no render.pdf for .doc)", 0, 0
        pages_rel = render_rel
        abs_pages = os.path.join(ROOT_DIR, render_rel)
    elif source_rel.lower().endswith((".pdf", ".png", ".jpg", ".jpeg")):
        pages_rel = source_rel
        abs_pages = abs_src
    else:
        return f"skipped (unsupported extension {os.path.splitext(source_rel)[1]})", 0, 0

    try:
        pages = page_images(abs_pages)
    except (subprocess.SubprocessError, OSError, ValueError) as exc:
        return f"skipped (render failed: {exc})", 0, 0

    if not pages:
        return "skipped (0 pages)", 0, 0

    page_deskew: dict[str, float] = {}
    all_fields: list[dict[str, Any]] = []
    for pno, img in enumerate(pages[:MAX_PAGES], start=1):
        tilt = _estimate_skew(img)
        if abs(tilt) >= 0.40:
            img = img.rotate(tilt, resample=Image.Resampling.BICUBIC, expand=False, fillcolor="white")
            page_deskew[str(pno)] = tilt
        for f in _extract_page_fields(img, pno, title):
            key = f"f{len(all_fields) + 1:02d}_{_slug(f['label'])}"
            all_fields.append({"key": key, **f})

    applicant_count = sum(1 for f in all_fields if f.get("autofill", True))
    min_needed = 2 if len(pages) == 1 else 3
    if applicant_count < min_needed:
        return f"skipped (only {applicant_count} applicant blanks detected locally; keeping fillsheet)", applicant_count, len(all_fields)

    spec: dict[str, Any] = {"title": title, "pages_from": pages_rel, "fields": all_fields}
    if page_deskew:
        spec["page_deskew"] = page_deskew
    abs_target = os.path.join(ROOT_DIR, target_rel)
    os.makedirs(os.path.dirname(abs_target), exist_ok=True)
    with open(abs_target, "w", encoding="utf-8") as f:
        json.dump(spec, f, ensure_ascii=False, indent=1)
    return "done", applicant_count, len(all_fields)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build local original-layout overlay JSONs for fillsheet forms.")
    parser.add_argument("--batch", choices=("office", "rest", "all"), default="office")
    parser.add_argument("--doc-id", default="", help="Process only one specific doc_id.")
    parser.add_argument("--limit", type=int, default=0, help="Process at most N forms.")
    parser.add_argument("--force", action="store_true", help="Overwrite existing .overlay.json files.")
    parser.add_argument("--report-json", default="", help="Optional path to save JSON report.")
    args = parser.parse_args()

    ast = UUMAssistant()
    todo: list[tuple[str, str, str, str]] = []
    for doc_id, meta in sorted(ast.doc_registry.items()):
        if not (doc_id.startswith("FORM-") or doc_id.startswith("CFORM-")):
            continue
        if args.doc_id and doc_id != args.doc_id:
            continue
        src = str(meta.get("source_file_path") or meta.get("file_path") or "")
        if not src.lower().endswith((".pdf", ".doc", ".png", ".jpg", ".jpeg")):
            continue
        kind = str(meta.get("converted_kind") or "")
        if not args.force and kind != "fillsheet":
            continue
        is_office = "Form office admin" in src
        if args.batch == "office" and not is_office:
            continue
        if args.batch == "rest" and is_office:
            continue
        todo.append((doc_id, src, str(meta.get("title") or doc_id), overlay_json_rel_path(src)))

    if args.limit:
        todo = todo[: args.limit]

    report: list[dict[str, Any]] = []
    done_n, skip_n = 0, 0
    for doc_id, src, title, target_rel in todo:
        status, app_n, tot_n = build_local_overlay(src, title, target_rel)
        if status == "done":
            done_n += 1
        else:
            skip_n += 1
        row = {"doc_id": doc_id, "source": src, "status": status, "applicant_fields": app_n, "total_fields": tot_n}
        report.append(row)
        print(f"[{status}] {doc_id:14s} | app={app_n:2d} tot={tot_n:2d} | {os.path.basename(src)}", flush=True)

    print(f"Summary ({args.batch}): done={done_n}, skipped={skip_n}, total={len(report)}")
    if args.report_json:
        os.makedirs(os.path.dirname(args.report_json), exist_ok=True)
        with open(args.report_json, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)


if __name__ == "__main__":
    main()
