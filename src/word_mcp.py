#!/usr/bin/env python3
"""
MS Word (.docx) Model Context Protocol (MCP) Server, Client & OpenXML Engine.

UI-agnostic core module implementing:
1. Namespace-safe OpenXML parsing and serialization (ET.iterparse start-ns + mc:Ignorable
   preservation so Microsoft Word and LibreOffice never raise unreadable-content warnings).
2. Split-run-safe OpenXML editing primitives:
   - replace, append_para, append_after_label, tick_map, multi_tick
   - replace_placeholder_para (replaces 'Please specify' / '____' while preserving helper notes)
   - inline_fill_between (coalesces split <w:r> runs, strips <w:proofErr>, sets xml:space="preserve")
   - dotted_template_fill (fills sequential '.....' / '……' declaration blanks across split runs)
   - section_heading_insert (inserts prose under sub-headings & clears sample placeholders)
   - table_rows_fill (populates multi-row tables from structured/pipe-delimited lines)
   - digit_boxes (fills individual digit cells such as FOR / SOE codes)
3. Dynamic `.docx` structural inspection (`inspect_docx_structure`) & dynamic schema synthesis.
4. Standards-compliant MCP JSON-RPC 2.0 Server (`WordMCPServer`) and In-Process Client
   (`WordMCPClient`) supporting `initialize`, `notifications/initialized`, `ping`,
   `tools/list`, `tools/call`, `resources/list`, and `resources/read`.
"""

from __future__ import annotations

import base64
import copy
import io
import json
import logging
import os
import re
import xml.etree.ElementTree as ET
import zipfile
from typing import Any, Callable

logger = logging.getLogger("WordMCP")

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML_NS = "http://www.w3.org/XML/1998/namespace"
W = f"{{{W_NS}}}"
XML_SPACE_ATTR = f"{{{XML_NS}}}space"

MCP_SUPPORTED_PROTOCOLS = ("2025-03-26", "2024-11-05")
MCP_SERVER_INFO = {
    "name": "uum-msword-mcp",
    "version": "1.0.0",
}

_XML_ILLEGAL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_UNDERSCORE_LINE_RE = re.compile(r"_{4,}")
_DOTTED_RUN_RE = re.compile(r"(?:\.{3,}|…{2,}|[\.…]{4,})")
_PLACEHOLDER_CELL_RE = re.compile(
    r"^(?:please\s+specify|sila\s+nyatakan|_+|\.{3,}|…{2,})",
    re.IGNORECASE,
)


def clean_xml_text(text: str) -> str:
    """Remove characters illegal in XML 1.0."""
    return _XML_ILLEGAL_CHARS_RE.sub("", text or "")


# ==============================================================================
# 1. Namespace-Safe OpenXML Parsing & Serialization
# ==============================================================================


def extract_xml_namespaces(xml_bytes: bytes) -> list[tuple[str, str]]:
    """Dynamically extract every (prefix, uri) namespace via ET.iterparse start-ns."""
    ns_pairs: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for _event, elem in ET.iterparse(io.BytesIO(xml_bytes), events=["start-ns"]):
        prefix, uri = elem
        if not uri:
            continue
        pair = (str(prefix or ""), str(uri))
        if pair not in seen:
            seen.add(pair)
            ns_pairs.append(pair)
    return ns_pairs


def parse_docx_xml(orig_doc_xml: bytes) -> tuple[ET.Element, list[tuple[str, str]], dict[str, str]]:
    """Parse word/document.xml after rejecting DTD/ENTITY declarations and registering all namespaces."""
    if re.search(rb"<!(?:DOCTYPE|ENTITY)\b", orig_doc_xml, flags=re.IGNORECASE):
        raise ValueError("Unsafe XML declaration (DOCTYPE/ENTITY) rejected.")
    ns_pairs = extract_xml_namespaces(orig_doc_xml)
    orig_text = orig_doc_xml.decode("utf-8", errors="ignore")
    open_match = re.search(r"<w:document\b[^>]*>", orig_text)
    root_extra_attrs: dict[str, str] = {}

    if open_match:
        open_tag = open_match.group(0)
        # Ensure root xmlns declarations not yet seen by iterparse are also registered
        seen_prefixes = {p for p, _ in ns_pairs}
        for pfx, uri in re.findall(r'xmlns:([A-Za-z0-9_-]+)="([^"]+)"', open_tag):
            if pfx not in seen_prefixes:
                ns_pairs.append((pfx, uri))
                seen_prefixes.add(pfx)
        # Preserve mc:Ignorable and any non-xmlns attributes on <w:document>
        for attr_name, attr_val in re.findall(r'\s([A-Za-z0-9_:-]+)="([^"]*)"', open_tag):
            if not attr_name.startswith("xmlns"):
                root_extra_attrs[attr_name] = attr_val

    for prefix, uri in ns_pairs:
        if prefix:
            ET.register_namespace(prefix, uri)

    root = ET.fromstring(orig_doc_xml)
    return root, ns_pairs, root_extra_attrs


def serialize_docx_xml(
    root: ET.Element,
    ns_pairs: list[tuple[str, str]],
    root_extra_attrs: dict[str, str],
) -> bytes:
    """Serialize word/document.xml preserving all xmlns:* declarations and mc:Ignorable."""
    for prefix, uri in ns_pairs:
        if prefix:
            ET.register_namespace(prefix, uri)

    serialized = ET.tostring(root, encoding="utf-8", xml_declaration=True).decode("utf-8")
    new_open_match = re.search(r"<w:document\b[^>]*>", serialized)
    if new_open_match:
        new_open = new_open_match.group(0)
        additions: list[str] = []
        for prefix, uri in ns_pairs:
            if prefix and f"xmlns:{prefix}=" not in new_open:
                additions.append(f'xmlns:{prefix}="{uri}"')
        for attr_name, attr_val in root_extra_attrs.items():
            if f"{attr_name}=" not in new_open:
                additions.append(f'{attr_name}="{attr_val}"')
        if additions:
            patched_open = new_open[:-1] + " " + " ".join(additions) + ">"
            serialized = serialized[: new_open_match.start()] + patched_open + serialized[new_open_match.end() :]

    return serialized.encode("utf-8")


def rebuild_docx_zip(original_path: str, new_doc_xml: bytes) -> bytes:
    """Rebuild .docx ZIP archive copying every part except word/document.xml byte-for-byte."""
    out_buf = io.BytesIO()
    with zipfile.ZipFile(original_path, "r") as zin, zipfile.ZipFile(out_buf, "w") as zout:
        for info in zin.infolist():
            if info.filename == "word/document.xml":
                zout.writestr(info, new_doc_xml)
            else:
                zout.writestr(info, zin.read(info.filename))
    return out_buf.getvalue()


# ==============================================================================
# 2. Low-Level OpenXML Text, Style & Split-Run Primitives
# ==============================================================================


def _para_text(p: ET.Element) -> str:
    return "".join(t.text or "" for t in p.iter(f"{W}t"))


def _direct_cell_text(tc: ET.Element) -> str:
    """Join all <w:t> nodes inside direct <w:p> children of <w:tc> with normalized whitespace."""
    parts: list[str] = []
    for p in tc.findall(f"{W}p"):
        p_txt = _para_text(p)
        if p_txt:
            parts.append(p_txt)
    return re.sub(r"\s+", " ", " ".join(parts)).strip()


def _table_full_text(tbl: ET.Element) -> str:
    return re.sub(r"\s+", " ", "".join(t.text or "" for t in tbl.iter(f"{W}t"))).strip()


def _cell_matches_anchor(cell_txt: str, anchor: str, match_mode: str = "contains") -> bool:
    norm_cell = re.sub(r"\s+", " ", cell_txt).strip().lower()
    norm_anchor = re.sub(r"\s+", " ", anchor).strip().lower()
    if not norm_anchor:
        return False
    if match_mode == "exact":
        return norm_cell == norm_anchor
    return norm_anchor in norm_cell


def _find_anchor_cell(
    root: ET.Element,
    anchor: str,
    occurrence: int = 0,
    match_mode: str = "contains",
    table_anchor: str = "",
    table_index: int | None = None,
) -> tuple[list[ET.Element], int, int] | None:
    """Locate the `occurrence`-th matching cell across tables (optionally scoped by table)."""
    seen = 0
    tbl_anchor_norm = re.sub(r"\s+", " ", table_anchor).strip().lower()
    for t_idx, tbl in enumerate(root.iter(f"{W}tbl")):
        if table_index is not None and t_idx != table_index:
            continue
        if tbl_anchor_norm and tbl_anchor_norm not in _table_full_text(tbl).lower():
            continue
        rows = tbl.findall(f"{W}tr")
        for r_idx, tr in enumerate(rows):
            tcs = tr.findall(f"{W}tc")
            for c_idx, tc in enumerate(tcs):
                if _cell_matches_anchor(_direct_cell_text(tc), anchor, match_mode):
                    if seen == occurrence:
                        return rows, r_idx, c_idx
                    seen += 1
    return None


def _extract_cell_style(
    target_tc: ET.Element,
    fallback_tc: ET.Element | None = None,
    strip_bold: bool = False,
    strip_italic: bool = False,
) -> tuple[ET.Element | None, ET.Element | None]:
    """Clone existing <w:pPr> and <w:rPr> from target cell (or fallback) to preserve official font."""
    p_pr: ET.Element | None = None
    r_pr: ET.Element | None = None

    first_p = target_tc.find(f"{W}p")
    if first_p is not None:
        existing_ppr = first_p.find(f"{W}pPr")
        if existing_ppr is not None:
            p_pr = copy.deepcopy(existing_ppr)
            nested_rpr = existing_ppr.find(f"{W}rPr")
            if nested_rpr is not None:
                r_pr = copy.deepcopy(nested_rpr)
        if r_pr is None:
            first_r = first_p.find(f"{W}r")
            if first_r is not None:
                existing_rpr = first_r.find(f"{W}rPr")
                if existing_rpr is not None:
                    r_pr = copy.deepcopy(existing_rpr)

    if r_pr is None and fallback_tc is not None:
        fb_p = fallback_tc.find(f"{W}p")
        if fb_p is not None:
            fb_r = fb_p.find(f"{W}r")
            if fb_r is not None:
                fb_rpr = fb_r.find(f"{W}rPr")
                if fb_rpr is not None:
                    r_pr = copy.deepcopy(fb_rpr)

    if strip_bold and r_pr is not None:
        for b_tag in (f"{W}b", f"{W}bCs"):
            for node in list(r_pr.findall(b_tag)):
                r_pr.remove(node)

    if strip_italic and r_pr is not None:
        for i_tag in (f"{W}i", f"{W}iCs"):
            for node in list(r_pr.findall(i_tag)):
                r_pr.remove(node)

    return p_pr, r_pr


def _extract_para_rpr(p: ET.Element, strip_bold: bool = True, strip_italic: bool = False) -> ET.Element | None:
    """Clone run formatting <w:rPr> from a paragraph's first styled run or <w:pPr>/<w:rPr>."""
    r_pr: ET.Element | None = None
    for r in p.findall(f"{W}r"):
        cand = r.find(f"{W}rPr")
        if cand is not None:
            r_pr = copy.deepcopy(cand)
            break
    if r_pr is None:
        ppr = p.find(f"{W}pPr")
        if ppr is not None:
            cand = ppr.find(f"{W}rPr")
            if cand is not None:
                r_pr = copy.deepcopy(cand)
    if r_pr is not None:
        if strip_bold:
            for tag in (f"{W}b", f"{W}bCs"):
                for node in list(r_pr.findall(tag)):
                    r_pr.remove(node)
        if strip_italic:
            for tag in (f"{W}i", f"{W}iCs"):
                for node in list(r_pr.findall(tag)):
                    r_pr.remove(node)
    return r_pr


def _build_styled_run(text: str, r_pr: ET.Element | None) -> ET.Element:
    """Build a <w:r> preserving <w:rPr>, setting xml:space='preserve' and converting \\n to <w:br/>."""
    run = ET.Element(f"{W}r")
    if r_pr is not None:
        run.append(copy.deepcopy(r_pr))
    cleaned = clean_xml_text(text)
    lines = cleaned.splitlines() or [""]
    for idx, line in enumerate(lines):
        if idx > 0:
            run.append(ET.Element(f"{W}br"))
        t_el = ET.SubElement(run, f"{W}t")
        t_el.set(XML_SPACE_ATTR, "preserve")
        t_el.text = line
    return run


def _replace_paragraph_runs_preserving_style(
    p: ET.Element,
    new_text: str,
    r_pr: ET.Element | None = None,
    strip_bold: bool = False,
) -> None:
    """Replace all <w:r> and <w:proofErr> children in <w:p> with a clean run preserving <w:pPr>/<w:rPr>."""
    if r_pr is None:
        r_pr = _extract_para_rpr(p, strip_bold=strip_bold)
    for child in list(p):
        if child.tag in (f"{W}r", f"{W}proofErr"):
            p.remove(child)
    p.append(_build_styled_run(new_text, r_pr))


def _estimate_cell_lines(target_tc: ET.Element, text: str, r_pr: ET.Element | None) -> int:
    """Rough count of rendered lines for `text` in this cell, from its width and font size."""
    tc_w = target_tc.find(f"{W}tcPr/{W}tcW")
    width_twips = int(tc_w.get(f"{W}w", "0")) if tc_w is not None and tc_w.get(f"{W}type", "dxa") == "dxa" else 0
    sz = r_pr.find(f"{W}sz") if r_pr is not None else None
    font_half_pts = int(sz.get(f"{W}val", "20")) if sz is not None else 20
    # Average glyph is about half the font size wide: half-points * 10 = twips per character.
    chars_per_line = max(8, (width_twips - 230) // max(1, font_half_pts * 5)) if width_twips else 60
    return sum(max(1, -(-len(line) // chars_per_line)) for line in (clean_xml_text(text).splitlines() or [""]))


_ACRONYM_RE = re.compile(r"[A-Z0-9&/\- ]{2,12}")


def _short_form(text: str) -> str:
    """Shorter wording for a value that overflows its box, losing no facts the reader needs.

    'School of Computing (Pusat Pengajian Pengkomputeran), UUM College of Arts and Sciences (UUM CAS)'
    -> 'School of Computing, UUM CAS': a bracketed acronym replaces the long name it abbreviates,
    and a bracketed translation is dropped.
    """
    # Split at each bracket, not at commas: college names can contain commas.
    parts: list[str] = []
    pos = 0
    for m in re.finditer(r"([^()]*?)\s*\(([^()]*)\)", text):
        name, inner = m.group(1).strip(" ,"), m.group(2).strip()
        if name and _ACRONYM_RE.fullmatch(inner):
            parts.append(inner)
        elif name and re.search(r"[a-z]", inner):
            parts.append(name)
        else:
            parts.append(m.group(0).strip(" ,"))
        pos = m.end()
    parts.append(text[pos:].strip(" ,"))
    return ", ".join(p for p in parts if p)


def _fit_value_to_budget(
    target_tc: ET.Element, text: str, r_pr: ET.Element | None, max_lines: int
) -> tuple[str, ET.Element | None, str]:
    """Fit-budget: short form, then at most 1pt smaller, then a notice. Never truncates."""
    if _estimate_cell_lines(target_tc, text, r_pr) <= max_lines:
        return text, r_pr, ""
    short = _short_form(text)
    if short != text and _estimate_cell_lines(target_tc, short, r_pr) <= max_lines:
        return short, r_pr, "shortened"
    sz = r_pr.find(f"{W}sz") if r_pr is not None else None
    if r_pr is None or sz is None:
        return short, r_pr, "too long for its box"
    smaller = copy.deepcopy(r_pr)
    new_size = str(max(2, int(sz.get(f"{W}val", "20")) - 2))
    for tag in ("sz", "szCs"):
        el = smaller.find(f"{W}{tag}")
        if el is not None:
            el.set(f"{W}val", new_size)
    fits = _estimate_cell_lines(target_tc, short, smaller) <= max_lines
    action = ("shortened, " if short != text else "") + "1pt smaller"
    return short, smaller, action if fits else f"{action}, still too long for its box"


def _inject_replace(target_tc: ET.Element, text: str, fallback_tc: ET.Element | None = None) -> None:
    """Replace cell paragraphs while preserving <w:tcPr>, <w:pPr>, and <w:rPr>.

    Template rows often get their height from empty paragraphs, so the empty ones are kept
    (minus the lines the text itself takes) and the filled row stays as tall as the blank.
    """
    p_pr, r_pr = _extract_cell_style(target_tc, fallback_tc=fallback_tc, strip_bold=True)
    old_ps = list(target_tc.findall(f"{W}p"))
    spare = [p for p in old_ps if not _para_text(p).strip() and p.find(f".//{W}drawing") is None]
    keep = max(0, len(old_ps) - _estimate_cell_lines(target_tc, text, r_pr))
    for old_p in old_ps:
        target_tc.remove(old_p)
    new_p = ET.SubElement(target_tc, f"{W}p")
    if p_pr is not None:
        new_p.append(p_pr)
    new_p.append(_build_styled_run(text, r_pr))
    for pad_p in spare[len(spare) - min(keep, len(spare)):]:
        target_tc.append(pad_p)


def _inject_append_para(target_tc: ET.Element, text: str, fit_lines: int = 0) -> tuple[str, str]:
    """Append a new styled <w:p> inside a labeled cell, trimming trailing blank filler paragraphs.

    With fit_lines, the value is fitted to that many lines first. Returns (written text, fit notice).
    """
    p_pr, r_pr = _extract_cell_style(target_tc, fallback_tc=target_tc, strip_bold=True, strip_italic=True)
    notice = ""
    if fit_lines:
        text, r_pr, notice = _fit_value_to_budget(target_tc, text, r_pr, fit_lines)
    direct_ps = target_tc.findall(f"{W}p")
    while len(direct_ps) > 1:
        tail_txt = _para_text(direct_ps[-1]).strip()
        if not tail_txt and direct_ps[-1].find(f".//{W}drawing") is None:
            target_tc.remove(direct_ps[-1])
            direct_ps.pop()
        else:
            break
    new_p = ET.SubElement(target_tc, f"{W}p")
    if p_pr is not None:
        new_p.append(p_pr)
    new_p.append(_build_styled_run(text, r_pr))
    return text, notice


def _inject_append_after_label(target_tc: ET.Element, text: str, para_match: str) -> bool:
    """Append styled text to the specific paragraph inside a cell matching `para_match`."""
    needle = re.sub(r"\s+", " ", para_match).strip().lower()
    for p in target_tc.findall(f"{W}p"):
        p_txt = re.sub(r"\s+", " ", _para_text(p)).strip().lower()
        if needle in p_txt:
            r_pr = _extract_para_rpr(p, strip_bold=True)
            for child in list(p):
                if child.tag == f"{W}proofErr":
                    p.remove(child)
            p.append(_build_styled_run(f" {text}", r_pr))
            return True
    return False


def _inject_replace_placeholder_para(
    target_tc: ET.Element,
    text: str,
    keep_patterns: list[str] | None = None,
) -> bool:
    """Replace placeholder lines ('Please specify', '____') while preserving helper notes."""
    keeps = [k.lower() for k in (keep_patterns or []) if k]
    direct_ps = target_tc.findall(f"{W}p")
    if not direct_ps:
        _inject_replace(target_tc, text)
        return True

    # Find first placeholder paragraph or fallback to first non-keep paragraph
    placeholder_idx: int | None = None
    removed_indices: set[int] = set()
    for idx, p in enumerate(direct_ps):
        pt = re.sub(r"\s+", " ", _para_text(p)).strip()
        low = pt.lower()
        if keeps and any(kp in low for kp in keeps):
            continue
        if _UNDERSCORE_LINE_RE.search(pt) or _PLACEHOLDER_CELL_RE.match(pt):
            if placeholder_idx is None:
                placeholder_idx = idx
            else:
                removed_indices.add(idx)

    if placeholder_idx is None:
        for idx, p in enumerate(direct_ps):
            low = re.sub(r"\s+", " ", _para_text(p)).strip().lower()
            if keeps and any(kp in low for kp in keeps):
                continue
            placeholder_idx = idx
            break

    if placeholder_idx is None:
        _inject_append_para(target_tc, text)
        return True

    target_p = direct_ps[placeholder_idx]
    r_pr = _extract_para_rpr(target_p, strip_bold=True, strip_italic=True)
    _replace_paragraph_runs_preserving_style(target_p, text, r_pr=r_pr)

    # Remove secondary placeholder lines (e.g., bilingual "Sila nyatakan..." line below "Please specify")
    for idx in sorted(removed_indices, reverse=True):
        target_tc.remove(direct_ps[idx])
    return True


def _inject_inline_fill_between(
    target_tc: ET.Element,
    para_match: str,
    replacement_text: str,
    para_occurrence: int = 0,
) -> bool:
    """Coalesce split runs & <w:proofErr> in the matching paragraph and write clean inline text."""
    needle = re.sub(r"\s+", " ", para_match).strip().lower()
    seen = 0
    for p in target_tc.findall(f"{W}p"):
        pt = re.sub(r"\s+", " ", _para_text(p)).strip().lower()
        if needle in pt:
            if seen == para_occurrence:
                r_pr = _extract_para_rpr(p, strip_bold=False)
                _replace_paragraph_runs_preserving_style(p, replacement_text, r_pr=r_pr)
                return True
            seen += 1
    return False


def _inject_dotted_template_in_root(
    root: ET.Element,
    para_anchor: str,
    slot_values: list[str],
    occurrence: int = 0,
) -> bool:
    """Replace sequential dotted runs ('.....' / '……') in a paragraph, handling split runs cleanly."""
    needle = re.sub(r"\s+", " ", para_anchor).strip().lower()
    seen = 0
    for p in root.iter(f"{W}p"):
        full_txt = _para_text(p)
        norm_txt = re.sub(r"\s+", " ", full_txt).strip().lower()
        if needle not in norm_txt:
            continue
        if seen != occurrence:
            seen += 1
            continue

        matches = list(_DOTTED_RUN_RE.finditer(full_txt))
        if not matches:
            # Fallback: append cleanly after colon/label
            val = " ".join(v for v in slot_values if v).strip()
            if not val:
                return False
            r_pr = _extract_para_rpr(p, strip_bold=False)
            _replace_paragraph_runs_preserving_style(p, f"{full_txt.rstrip()} {val}", r_pr=r_pr)
            return True

        parts: list[str] = []
        cursor = 0
        any_replaced = False
        for idx, m in enumerate(matches):
            parts.append(full_txt[cursor : m.start()])
            slot_val = clean_xml_text(slot_values[idx]).strip() if idx < len(slot_values) else ""
            if slot_val:
                # Ensure neat single space around inserted value when adjacent to non-whitespace
                prefix_ch = full_txt[m.start() - 1] if m.start() > 0 else " "
                suffix_ch = full_txt[m.end()] if m.end() < len(full_txt) else " "
                lead = " " if prefix_ch not in (" ", "\t", "\n") else ""
                trail = " " if suffix_ch not in (" ", "\t", "\n", ",", ".", ";") else ""
                parts.append(f"{lead}{slot_val}{trail}")
                any_replaced = True
            else:
                parts.append(m.group(0))
            cursor = m.end()
        parts.append(full_txt[cursor:])

        if not any_replaced:
            return False

        updated = re.sub(r" {2,}", " ", "".join(parts)).strip()
        r_pr = _extract_para_rpr(p, strip_bold=False)
        _replace_paragraph_runs_preserving_style(p, updated, r_pr=r_pr)

        # Remove immediately following standalone all-dots continuation paragraph (e.g., RMC 008 COI line 2)
        parent_map = {child: par for par in root.iter() for child in par}
        parent = parent_map.get(p)
        if parent is not None:
            siblings = list(parent)
            p_pos = siblings.index(p)
            if p_pos + 1 < len(siblings) and siblings[p_pos + 1].tag == f"{W}p":
                next_p = siblings[p_pos + 1]
                next_txt = _para_text(next_p).strip()
                has_media = next_p.find(f".//{W}drawing") is not None or next_p.find(f".//{W}pict") is not None
                if next_txt and not has_media and re.fullmatch(r"[\.\s…]+", next_txt):
                    parent.remove(next_p)
        return True
    return False


def _inject_section_heading_insert(
    target_tc: ET.Element,
    heading_anchor: str,
    text: str,
    clear_until_anchor: str = "",
    skip_bilingual: bool = True,
) -> bool:
    """Insert styled prose below a sub-heading inside a composite cell, optionally clearing sample lines.

    The cell's trailing empty spacer paragraphs give it its blank height, so the lines the new
    text adds (net of removed sample lines) are taken from them and the cell keeps that height.
    """
    needle = re.sub(r"\s+", " ", heading_anchor).strip().lower()
    stop_needle = re.sub(r"\s+", " ", clear_until_anchor).strip().lower()
    children = list(target_tc)

    anchor_idx: int | None = None
    for idx, ch in enumerate(children):
        if ch.tag != f"{W}p":
            continue
        pt = re.sub(r"\s+", " ", _para_text(ch)).strip().lower()
        if needle in pt:
            anchor_idx = idx
            break

    if anchor_idx is None:
        return False

    # Optionally move past immediately following bilingual translation line (1 line if non-empty and not stop)
    insert_after = anchor_idx
    if skip_bilingual and insert_after + 1 < len(children) and children[insert_after + 1].tag == f"{W}p":
        nxt_txt = re.sub(r"\s+", " ", _para_text(children[insert_after + 1])).strip().lower()
        if nxt_txt and (not stop_needle or stop_needle not in nxt_txt) and "example/contoh" not in nxt_txt:
            insert_after += 1

    # Optionally remove sample placeholder lines (e.g., "Example/Contoh", "To investigate ......")
    removed_lines = 0
    if stop_needle:
        scan = insert_after + 1
        while scan < len(children):
            ch = children[scan]
            if ch.tag != f"{W}p":
                scan += 1
                continue
            pt = re.sub(r"\s+", " ", _para_text(ch)).strip().lower()
            if stop_needle in pt:
                break
            if any(
                marker in pt
                for marker in (
                    "example/contoh",
                    "this study embarks on the following objectives",
                    "to investigate",
                    "to assess",
                    "to make recommendation",
                )
            ):
                target_tc.remove(ch)
                children.pop(scan)
                removed_lines += 1
                continue
            scan += 1

    # Build new paragraph styled like the cell body (non-bold, non-italic)
    anchor_p = children[anchor_idx]
    r_pr = _extract_para_rpr(anchor_p, strip_bold=True, strip_italic=True)
    new_p = ET.Element(f"{W}p")
    new_p.append(_build_styled_run(text, r_pr))

    # Recompute exact child index inside target_tc and insert right after `insert_after`
    live_children = list(target_tc)
    try:
        ref_pos = live_children.index(children[insert_after])
    except ValueError:
        ref_pos = len(live_children) - 1
    target_tc.insert(ref_pos + 1, new_p)

    surplus = _estimate_cell_lines(target_tc, text, r_pr) - removed_lines
    while surplus > 0:
        last = list(target_tc)[-1]
        if last is new_p or last.tag != f"{W}p" or _para_text(last).strip() or last.find(f".//{W}drawing") is not None:
            break
        target_tc.remove(last)
        surplus -= 1
    return True


def _parse_structured_rows(raw_val: str) -> list[list[str]]:
    """Parse newline-separated rows whose columns are delimited by '|' (or JSON list of lists)."""
    s = raw_val.strip()
    if not s:
        return []
    if s.startswith("["):
        try:
            parsed = json.loads(s)
            if isinstance(parsed, list):
                out: list[list[str]] = []
                for item in parsed:
                    if isinstance(item, list):
                        out.append([str(c).strip() for c in item])
                    elif isinstance(item, str) and item.strip():
                        out.append([p.strip() for p in item.split("|")])
                return out
        except json.JSONDecodeError:
            pass
    rows: list[list[str]] = []
    for line in s.splitlines():
        cleaned = line.strip()
        if not cleaned:
            continue
        rows.append([part.strip() for part in cleaned.split("|")])
    return rows


def _inject_table_rows(
    rows_els: list[ET.Element],
    start_row: int,
    max_rows: int,
    col_indices: list[int],
    raw_val: str,
    auto_number_col: int | None = None,
    tick_cols: set[int] | None = None,
) -> bool:
    """Populate sequential table rows from structured pipe-separated lines."""
    parsed_rows = _parse_structured_rows(raw_val)
    if not parsed_rows:
        return False

    # When a Word template provides 1 multi-line row (e.g. RMC 008 CV Education/Work/Courses),
    # combine multiple user lines per column so no entry is silently truncated.
    if max_rows == 1 and len(parsed_rows) > 1:
        max_cols = max(len(r) for r in parsed_rows)
        combined: list[str] = []
        for col_i in range(max_cols):
            col_lines = [r[col_i] for r in parsed_rows if col_i < len(r) and r[col_i]]
            combined.append("\n".join(col_lines))
        parsed_rows = [combined]

    written = 0
    ticks = tick_cols or set()
    for offset, cols_data in enumerate(parsed_rows[:max_rows]):
        r_idx = start_row + offset
        if not (0 <= r_idx < len(rows_els)):
            break
        tcs = rows_els[r_idx].findall(f"{W}tc")
        if auto_number_col is not None and 0 <= auto_number_col < len(tcs):
            existing_num = _direct_cell_text(tcs[auto_number_col])
            # Cells using Word list numbering (w:numPr) already render "1.", "2."; writing text would double it.
            if not existing_num and tcs[auto_number_col].find(f".//{W}numPr") is None:
                _inject_replace(tcs[auto_number_col], f"{offset + 1}.")
        for field_pos, c_idx in enumerate(col_indices):
            if field_pos >= len(cols_data):
                break
            if not (0 <= c_idx < len(tcs)):
                continue
            cell_val = cols_data[field_pos].strip()
            if not cell_val:
                continue
            if c_idx in ticks:
                if cell_val.lower() in ("yes", "ya", "1", "true", "x", "✓", "√", "✔", "tick"):
                    _inject_replace(tcs[c_idx], "√")
                continue
            _inject_replace(tcs[c_idx], cell_val)
            written += 1
    return written > 0


def keep_heading_rows_with_next(root: ET.Element, headings: tuple[str, ...]) -> int:
    """Mark heading rows keep-with-next so a section heading never sits alone at the bottom of a page."""
    marked = 0
    for tr in root.iter(f"{W}tr"):
        tcs = tr.findall(f"{W}tc")
        row_txt = re.sub(r"\s+", " ", " ".join(_direct_cell_text(tc) for tc in tcs)).strip().upper()
        # Short rows only: the outer page-wrapper rows hold whole sections and must stay splittable.
        if not row_txt or len(row_txt) > 300 or not row_txt.startswith(headings):
            continue
        for tc in tcs:
            for p in tc.findall(f"{W}p"):
                p_pr = p.find(f"{W}pPr")
                if p_pr is None:
                    p_pr = ET.Element(f"{W}pPr")
                    p.insert(0, p_pr)
                if p_pr.find(f"{W}keepNext") is None:
                    p_pr.insert(0, ET.Element(f"{W}keepNext"))
        marked += 1
    return marked


def _keep_table_row_range_together(
    rows_els: list[ET.Element], start_row: int, end_row: int, keep_with_next: bool = True
) -> None:
    """Make rows unsplittable (cantSplit) and, with keep_with_next, chain them onto one page (keepNext)."""
    lo = max(0, start_row)
    hi = min(len(rows_els) - 1, end_row)
    if lo > hi:
        return
    for r_idx in range(lo, hi + 1):
        tr = rows_els[r_idx]
        tr_pr = tr.find(f"{W}trPr")
        if tr_pr is None:
            tr_pr = ET.Element(f"{W}trPr")
            tr.insert(0, tr_pr)
        if tr_pr.find(f"{W}cantSplit") is None:
            ET.SubElement(tr_pr, f"{W}cantSplit")
        if keep_with_next and r_idx < hi:
            for tc in tr.findall(f"{W}tc"):
                for p in tc.findall(f"{W}p"):
                    p_pr = p.find(f"{W}pPr")
                    if p_pr is None:
                        p_pr = ET.Element(f"{W}pPr")
                        p.insert(0, p_pr)
                    if p_pr.find(f"{W}keepNext") is None:
                        ET.SubElement(p_pr, f"{W}keepNext")


def _inject_digit_boxes(rows_els: list[ET.Element], r_idx: int, start_col: int, box_count: int, raw_val: str, strip_prefix: str = "") -> bool:
    """Fill sequential single-character cells (e.g. FOR 'F1020104' or SOE 'S2010200')."""
    cleaned = re.sub(r"[^A-Za-z0-9]", "", raw_val).upper()
    if strip_prefix and cleaned.startswith(strip_prefix.upper()):
        cleaned = cleaned[len(strip_prefix) :]
    if not cleaned:
        return False
    if not (0 <= r_idx < len(rows_els)):
        return False
    tcs = rows_els[r_idx].findall(f"{W}tc")
    filled = 0
    for i, ch in enumerate(cleaned[:box_count]):
        c_idx = start_col + i
        if 0 <= c_idx < len(tcs):
            _inject_replace(tcs[c_idx], ch)
            filled += 1
    return filled > 0


# ==============================================================================
# 3. High-Level Mapping Executor, Inspector & Preview Extractor
# ==============================================================================


def apply_mapping_specs(
    root: ET.Element,
    mapping: list[dict[str, Any]],
    values: dict[str, str],
) -> dict[str, Any]:
    """Execute declarative OpenXML mapping rules onto a parsed document.xml root."""
    filled_keys: list[str] = []
    skipped_keys: list[str] = []
    fit_notices: list[dict[str, str]] = []

    for spec in mapping:
        key = str(spec["key"])
        mode = str(spec.get("mode") or "replace")

        # Composite modes that read multiple keys from `values`
        if mode == "dotted_template_fill":
            slot_keys = [str(k) for k in spec.get("slot_keys", [])]
            slot_vals = [clean_xml_text(str(values.get(sk) or "")).strip() for sk in slot_keys]
            if not any(slot_vals):
                continue
            ok = _inject_dotted_template_in_root(
                root,
                para_anchor=str(spec["para_anchor"]),
                slot_values=slot_vals,
                occurrence=int(spec.get("occurrence", 0)),
            )
            (filled_keys if ok else skipped_keys).append(key)
            continue

        if mode == "inline_composite":
            req_keys = [str(k) for k in spec.get("keys", [])]
            present = {k: clean_xml_text(str(values.get(k) or "")).strip() for k in req_keys}
            if not any(present.values()):
                continue
            # Optional condition on another key
            cond_key = str(spec.get("when_key") or "")
            cond_contains = str(spec.get("when_contains") or "").lower()
            cond_not_contains = str(spec.get("when_not_contains") or "").lower()
            if cond_key:
                cond_val = str(values.get(cond_key) or "").lower()
                if cond_contains and cond_contains not in cond_val:
                    continue
                if cond_not_contains and cond_not_contains in cond_val:
                    continue
            found = _find_anchor_cell(
                root,
                anchor=str(spec["anchor"]),
                occurrence=int(spec.get("occurrence", 0)),
                match_mode=str(spec.get("match", "contains")),
                table_anchor=str(spec.get("table_anchor", "")),
                table_index=spec.get("table_index"),
            )
            if not found:
                skipped_keys.append(key)
                continue
            rows, r_idx, c_idx = found
            tr_idx = r_idx + int(spec.get("row_offset", 0))
            tc_idx = c_idx + int(spec.get("col_offset", 0))
            if not (0 <= tr_idx < len(rows)):
                skipped_keys.append(key)
                continue
            tcs = rows[tr_idx].findall(f"{W}tc")
            if not (0 <= tc_idx < len(tcs)):
                skipped_keys.append(key)
                continue
            template_str = str(spec["template"])
            formatted = template_str.format(**present)
            ok = _inject_inline_fill_between(
                tcs[tc_idx],
                para_match=str(spec["para_match"]),
                replacement_text=formatted,
                para_occurrence=int(spec.get("para_occurrence", 0)),
            )
            (filled_keys if ok else skipped_keys).append(key)
            continue

        if mode == "multi_para_cell":
            para_keys = [str(k) for k in spec.get("keys", [])]
            vals_list = [clean_xml_text(str(values.get(k) or "")).strip() for k in para_keys]
            if not any(vals_list):
                continue
            found = _find_anchor_cell(
                root,
                anchor=str(spec["anchor"]),
                occurrence=int(spec.get("occurrence", 0)),
                match_mode=str(spec.get("match", "contains")),
                table_anchor=str(spec.get("table_anchor", "")),
                table_index=spec.get("table_index"),
            )
            if not found:
                skipped_keys.append(key)
                continue
            rows, r_idx, c_idx = found
            tr_idx = r_idx + int(spec.get("row_offset", 0))
            tc_idx = c_idx + int(spec.get("col_offset", 1))
            if not (0 <= tr_idx < len(rows)):
                skipped_keys.append(key)
                continue
            tcs = rows[tr_idx].findall(f"{W}tc")
            if not (0 <= tc_idx < len(tcs)):
                skipped_keys.append(key)
                continue
            target_tc = tcs[tc_idx]
            p_pr, r_pr = _extract_cell_style(target_tc, fallback_tc=rows[r_idx].findall(f"{W}tc")[c_idx], strip_bold=True)
            for old_p in list(target_tc.findall(f"{W}p")):
                target_tc.remove(old_p)
            for v in vals_list:
                np = ET.SubElement(target_tc, f"{W}p")
                if p_pr is not None:
                    np.append(copy.deepcopy(p_pr))
                if v:
                    np.append(_build_styled_run(v, r_pr))
            filled_keys.append(key)
            continue

        if mode == "table_rows_fill" and spec.get("keep_rows_together") and "anchor" in spec:
            found_keep = _find_anchor_cell(
                root,
                anchor=str(spec["anchor"]),
                occurrence=int(spec.get("occurrence", 0)),
                match_mode=str(spec.get("match", "contains")),
                table_anchor=str(spec.get("table_anchor", "")),
                table_index=spec.get("table_index"),
            )
            if found_keep:
                k_rows, k_r_idx, _k_c_idx = found_keep
                k_start = k_r_idx + int(spec.get("row_offset", 0)) - int(spec.get("header_rows_above", 0))
                first_data = k_r_idx + int(spec.get("row_offset", 0))
                k_end = first_data + int(spec.get("max_rows", 5)) - 1
                # Every row stays whole and the heading rows stay with the first data row, but later rows
                # may flow onto the next page as in the blank template, so filling adds no page.
                _keep_table_row_range_together(k_rows, k_start, first_data)
                _keep_table_row_range_together(k_rows, first_data, k_end, keep_with_next=False)

        raw_val = clean_xml_text(str(values.get(key) or "")).strip()
        if not raw_val:
            continue

        if spec.get("uppercase"):
            raw_val = raw_val.upper()

        if mode == "tick_map":
            opt_map = spec.get("options") or {}
            tick_spec = opt_map.get(raw_val)
            if not tick_spec:
                skipped_keys.append(key)
                continue
            targets = tick_spec if isinstance(tick_spec, list) else [tick_spec]
            any_ok = False
            for ts in targets:
                found = _find_anchor_cell(
                    root,
                    anchor=str(ts["anchor"]),
                    occurrence=int(ts.get("occurrence", 0)),
                    match_mode=str(ts.get("match", "contains")),
                    table_anchor=str(ts.get("table_anchor", "")),
                    table_index=ts.get("table_index"),
                )
                if not found:
                    continue
                rows, r_idx, c_idx = found
                target_r = r_idx + int(ts.get("row_offset", 0))
                target_c = c_idx + int(ts.get("col_offset", 0))
                if not (0 <= target_r < len(rows)):
                    continue
                target_tcs = rows[target_r].findall(f"{W}tc")
                if not (0 <= target_c < len(target_tcs)):
                    continue
                anchor_tc = rows[r_idx].findall(f"{W}tc")[c_idx]
                _inject_replace(target_tcs[target_c], str(ts.get("mark", "√")), fallback_tc=anchor_tc)
                any_ok = True
            (filled_keys if any_ok else skipped_keys).append(key)
            continue

        if mode == "multi_tick":
            # Expects comma/newline separated item indices or "all"
            tick_items = spec.get("items") or []
            tokens = {t.strip().lower() for t in re.split(r"[,;\n]+", raw_val) if t.strip()}
            tick_all = "all" in tokens or "semua" in tokens or "yes" in tokens
            any_ok = False
            for idx_item, item_spec in enumerate(tick_items, start=1):
                item_tag = str(item_spec.get("tag", idx_item)).lower()
                if not tick_all and str(idx_item) not in tokens and item_tag not in tokens:
                    continue
                found = _find_anchor_cell(
                    root,
                    anchor=str(item_spec["anchor"]),
                    occurrence=int(item_spec.get("occurrence", 0)),
                    match_mode=str(item_spec.get("match", "contains")),
                    table_anchor=str(item_spec.get("table_anchor", "")),
                    table_index=item_spec.get("table_index"),
                )
                if not found:
                    continue
                rows, r_idx, c_idx = found
                target_r = r_idx + int(item_spec.get("row_offset", 0))
                target_c = c_idx + int(item_spec.get("col_offset", 1))
                if 0 <= target_r < len(rows):
                    target_tcs = rows[target_r].findall(f"{W}tc")
                    if 0 <= target_c < len(target_tcs):
                        _inject_replace(target_tcs[target_c], str(item_spec.get("mark", "✔")))
                        any_ok = True
            (filled_keys if any_ok else skipped_keys).append(key)
            continue

        if mode == "body_para_append":
            needle = re.sub(r"\s+", " ", str(spec["para_anchor"])).strip().lower()
            match_mode = str(spec.get("match") or "contains")
            occ = int(spec.get("occurrence", 0))
            seen = 0
            ok = False
            # Floating text boxes hold office stamps (e.g. RMC 008 "SEMAKAN DI PERINGKAT RMC"); never write there.
            in_textbox = {tp for box in root.iter(f"{W}txbxContent") for tp in box.iter(f"{W}p")}
            for p in root.iter(f"{W}p"):
                if p in in_textbox:
                    continue
                pt = re.sub(r"\s+", " ", _para_text(p)).strip()
                pt_low = pt.lower()
                matched = (pt_low == needle) if match_mode == "exact" else (needle in pt_low)
                if matched:
                    if seen == occ:
                        r_pr = _extract_para_rpr(p, strip_bold=False)
                        _replace_paragraph_runs_preserving_style(p, f"{pt} {raw_val}", r_pr=r_pr)
                        ok = True
                        break
                    seen += 1
            (filled_keys if ok else skipped_keys).append(key)
            continue

        # Direct coordinate specs (used by dynamic MCP schemas)
        if "anchor" not in spec and spec.get("table_index") is not None:
            tbls = list(root.iter(f"{W}tbl"))
            t_i = int(spec["table_index"])
            r_i = int(spec.get("row_index", 0))
            c_i = int(spec.get("col_index", 0))
            if not (0 <= t_i < len(tbls)):
                skipped_keys.append(key)
                continue
            rows = tbls[t_i].findall(f"{W}tr")
            if not (0 <= r_i < len(rows)):
                skipped_keys.append(key)
                continue
            target_tcs = rows[r_i].findall(f"{W}tc")
            if not (0 <= c_i < len(target_tcs)):
                skipped_keys.append(key)
                continue
            target_tc = target_tcs[c_i]
            if mode == "replace_placeholder_para":
                _inject_replace_placeholder_para(target_tc, raw_val, keep_patterns=spec.get("keep_patterns"))
            elif mode == "append_para":
                _inject_append_para(target_tc, raw_val)
            else:
                _inject_replace(target_tc, raw_val)
            filled_keys.append(key)
            continue

        found = _find_anchor_cell(
            root,
            anchor=str(spec["anchor"]),
            occurrence=int(spec.get("occurrence", 0)),
            match_mode=str(spec.get("match", "contains")),
            table_anchor=str(spec.get("table_anchor", "")),
            table_index=spec.get("table_index"),
        )
        if not found:
            skipped_keys.append(key)
            continue

        rows, r_idx, c_idx = found
        target_r = r_idx + int(spec.get("row_offset", 0))
        target_c = c_idx + int(spec.get("col_offset", 1))

        if mode == "table_rows_fill":
            ok = _inject_table_rows(
                rows,
                start_row=target_r,
                max_rows=int(spec.get("max_rows", 5)),
                col_indices=[int(x) for x in spec["col_indices"]],
                raw_val=raw_val,
                auto_number_col=spec.get("auto_number_col"),
                tick_cols={int(x) for x in spec.get("tick_cols", [])},
            )
            (filled_keys if ok else skipped_keys).append(key)
            continue

        if mode == "digit_boxes":
            ok = _inject_digit_boxes(
                rows,
                r_idx=target_r,
                start_col=target_c,
                box_count=int(spec.get("box_count", 7)),
                raw_val=raw_val,
                strip_prefix=str(spec.get("strip_prefix", "")),
            )
            (filled_keys if ok else skipped_keys).append(key)
            continue

        if not (0 <= target_r < len(rows)):
            skipped_keys.append(key)
            continue
        target_tcs = rows[target_r].findall(f"{W}tc")
        if not (0 <= target_c < len(target_tcs)):
            skipped_keys.append(key)
            continue

        anchor_tc = rows[r_idx].findall(f"{W}tc")[c_idx]
        target_tc = target_tcs[target_c]

        if mode == "append_para":
            written, notice = _inject_append_para(target_tc, raw_val, fit_lines=int(spec.get("fit_lines", 0)))
            if notice:
                fit_notices.append({"key": key, "action": notice, "value": written})
            filled_keys.append(key)
        elif mode == "append_after_label":
            ok = _inject_append_after_label(target_tc, raw_val, str(spec.get("para_match") or spec["anchor"]))
            (filled_keys if ok else skipped_keys).append(key)
        elif mode == "replace_placeholder_para":
            ok = _inject_replace_placeholder_para(
                target_tc,
                raw_val,
                keep_patterns=spec.get("keep_patterns"),
            )
            (filled_keys if ok else skipped_keys).append(key)
        elif mode == "inline_fill_between":
            template_str = str(spec.get("template") or "{value}")
            formatted = template_str.format(value=raw_val)
            ok = _inject_inline_fill_between(
                target_tc,
                para_match=str(spec.get("para_match") or ""),
                replacement_text=formatted,
                para_occurrence=int(spec.get("para_occurrence", 0)),
            )
            (filled_keys if ok else skipped_keys).append(key)
        elif mode == "section_heading_insert":
            ok = _inject_section_heading_insert(
                target_tc,
                heading_anchor=str(spec["heading_anchor"]),
                text=raw_val,
                clear_until_anchor=str(spec.get("clear_until_anchor") or ""),
                skip_bilingual=bool(spec.get("skip_bilingual", True)),
            )
            (filled_keys if ok else skipped_keys).append(key)
        else:
            _inject_replace(target_tc, raw_val, fallback_tc=anchor_tc)
            filled_keys.append(key)

    return {"filled": filled_keys, "skipped": skipped_keys, "fit_notices": fit_notices}


def apply_generic_docx_edits(
    root: ET.Element,
    cell_edits: list[dict[str, Any]] | None = None,
    paragraph_replacements: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Apply direct low-level MCP cell coordinate edits and paragraph replacements."""
    applied_cells: list[str] = []
    skipped_cells: list[str] = []
    applied_paras: list[str] = []
    skipped_paras: list[str] = []

    tbls = list(root.iter(f"{W}tbl"))
    for edit in cell_edits or []:
        t_idx = int(edit.get("table_index", -1))
        r_idx = int(edit.get("row_index", -1))
        c_idx = int(edit.get("col_index", -1))
        val = clean_xml_text(str(edit.get("value") or "")).strip()
        mode = str(edit.get("mode") or "replace")
        coord = f"T{t_idx}:R{r_idx}:C{c_idx}"
        if not val or not (0 <= t_idx < len(tbls)):
            skipped_cells.append(coord)
            continue
        rows = tbls[t_idx].findall(f"{W}tr")
        if not (0 <= r_idx < len(rows)):
            skipped_cells.append(coord)
            continue
        tcs = rows[r_idx].findall(f"{W}tc")
        if not (0 <= c_idx < len(tcs)):
            skipped_cells.append(coord)
            continue
        tc = tcs[c_idx]
        if mode == "append_para":
            _inject_append_para(tc, val)
        elif mode == "replace_placeholder_para":
            _inject_replace_placeholder_para(tc, val)
        else:
            _inject_replace(tc, val)
        applied_cells.append(coord)

    for rep in paragraph_replacements or []:
        anchor = str(rep.get("para_anchor") or "").strip()
        slots = rep.get("slot_values")
        val = clean_xml_text(str(rep.get("value") or "")).strip()
        occ = int(rep.get("occurrence", 0))
        if not anchor:
            skipped_paras.append("(empty)")
            continue
        if isinstance(slots, list):
            ok = _inject_dotted_template_in_root(root, anchor, [str(x) for x in slots], occurrence=occ)
        elif val:
            ok = _inject_dotted_template_in_root(root, anchor, [val], occurrence=occ)
        else:
            ok = False
        (applied_paras if ok else skipped_paras).append(anchor[:40])

    return {
        "applied_cells": applied_cells,
        "skipped_cells": skipped_cells,
        "applied_paragraphs": applied_paras,
        "skipped_paragraphs": skipped_paras,
    }


def inspect_docx_structure(docx_path: str, max_tables: int = 30) -> dict[str, Any]:
    """Inspect a .docx file's tables, fillable empty/placeholder cells, and dotted paragraphs."""
    if not os.path.isfile(docx_path) or not docx_path.lower().endswith(".docx"):
        raise FileNotFoundError(f"DOCX file not found: {docx_path}")

    with zipfile.ZipFile(docx_path, "r") as zin:
        doc_xml = zin.read("word/document.xml")

    root, ns_pairs, _attrs = parse_docx_xml(doc_xml)
    tables_summary: list[dict[str, Any]] = []
    detected_fields: list[dict[str, Any]] = []
    seen_keys: set[str] = set()

    for t_idx, tbl in enumerate(root.iter(f"{W}tbl")):
        if t_idx >= max_tables:
            break
        rows = tbl.findall(f"{W}tr")
        sample_rows: list[list[str]] = []
        for r_idx, tr in enumerate(rows):
            tcs = tr.findall(f"{W}tc")
            row_texts = [_direct_cell_text(tc) for tc in tcs]
            if r_idx < 12:
                sample_rows.append([txt[:120] for txt in row_texts])

            # Heuristic: label cell -> adjacent empty or placeholder cell (optionally past ':' separator)
            for c_idx, txt in enumerate(row_texts):
                if not txt or len(txt) < 2 or len(txt) > 95 or txt in (":", "-", "/"):
                    continue
                if _UNDERSCORE_LINE_RE.search(txt) or _DOTTED_RUN_RE.search(txt):
                    continue
                target_c: int | None = None
                if c_idx + 1 < len(row_texts):
                    nxt = row_texts[c_idx + 1]
                    if nxt == ":" and c_idx + 2 < len(row_texts):
                        after_colon = row_texts[c_idx + 2]
                        if not after_colon or _PLACEHOLDER_CELL_RE.match(after_colon) or _UNDERSCORE_LINE_RE.search(after_colon):
                            target_c = c_idx + 2
                    elif not nxt or _PLACEHOLDER_CELL_RE.match(nxt) or _UNDERSCORE_LINE_RE.search(nxt):
                        target_c = c_idx + 1
                if target_c is not None and len(detected_fields) < 30:
                    slug = re.sub(r"[^a-z0-9]+", "_", txt.lower()).strip("_")[:36]
                    if not slug:
                        continue
                    key = f"t{t_idx}_r{r_idx}_{slug}"
                    if key in seen_keys:
                        continue
                    seen_keys.add(key)
                    target_existing = row_texts[target_c]
                    mode = "replace_placeholder_para" if target_existing else "replace"
                    detected_fields.append(
                        {
                            "key": key,
                            "label": txt[:80],
                            "table_index": t_idx,
                            "row_index": r_idx,
                            "col_index": target_c,
                            "mode": mode,
                        }
                    )

        tables_summary.append(
            {
                "table_index": t_idx,
                "row_count": len(rows),
                "preview": _table_full_text(tbl)[:140],
                "sample_rows": sample_rows,
            }
        )

    dotted_paragraphs: list[dict[str, Any]] = []
    for p_idx, p in enumerate(root.iter(f"{W}p")):
        pt = re.sub(r"\s+", " ", _para_text(p)).strip()
        if pt and (_DOTTED_RUN_RE.search(pt) or _UNDERSCORE_LINE_RE.search(pt)):
            dotted_paragraphs.append({"para_index": p_idx, "text": pt[:160]})
            if len(dotted_paragraphs) >= 25:
                break

    return {
        "file_name": os.path.basename(docx_path),
        "namespaces_count": len(ns_pairs),
        "table_count": len(list(root.iter(f"{W}tbl"))),
        "tables": tables_summary,
        "detected_fields": detected_fields,
        "placeholder_paragraphs": dotted_paragraphs,
    }


def parse_gantt_milestones(raw_val: str) -> list[dict[str, Any]]:
    """
    Parse milestone/Gantt rows of the form:
    `Activity / Milestone | Deliverable | Q1, Q2` (or `M1-M3`, `Month 4-6`, etc.)
    into structured quarter flags `[q1, q2, q3, q4]`.
    """
    rows = _parse_structured_rows(raw_val)
    parsed: list[dict[str, Any]] = []
    for idx, cols in enumerate(rows[:15], start=1):
        activity = cols[0].strip() if len(cols) >= 1 else ""
        if not activity:
            continue
        deliverable = cols[1].strip() if len(cols) >= 2 else ""
        timeline = cols[2].strip() if len(cols) >= 3 else ""
        tl_low = timeline.lower()

        quarters = [False, False, False, False]
        for q_idx in range(1, 5):
            if re.search(rf"\bq\s*{q_idx}\b", tl_low):
                quarters[q_idx - 1] = True

        # Parse quarter ranges like Q1-Q3
        for m_qr in re.finditer(r"\bq\s*([1-4])\s*[-–to]+\s*q?\s*([1-4])\b", tl_low):
            q_start, q_end = int(m_qr.group(1)), int(m_qr.group(2))
            for qi in range(min(q_start, q_end), max(q_start, q_end) + 1):
                quarters[qi - 1] = True

        # Parse month ranges like M1-M6, Month 4-9, Bulan 7-12
        for m_mr in re.finditer(r"(?:m|month|bulan)\s*(\d{1,2})\s*[-–to]+\s*(?:m|month|bulan)?\s*(\d{1,2})", tl_low):
            m_start, m_end = int(m_mr.group(1)), int(m_mr.group(2))
            for m_num in range(max(1, min(m_start, m_end)), min(12, max(m_start, m_end)) + 1):
                quarters[(m_num - 1) // 3] = True

        # Single month token e.g. M3
        if not any(quarters):
            for m_single in re.finditer(r"\b(?:m|month|bulan)\s*(\d{1,2})\b", tl_low):
                m_num = int(m_single.group(1))
                if 1 <= m_num <= 12:
                    quarters[(m_num - 1) // 3] = True

        parsed.append(
            {
                "no": idx,
                "activity": activity,
                "deliverable": deliverable,
                "timeline": timeline,
                "quarters": quarters,
            }
        )
    return parsed


def _make_appendix_rpr(
    font_name: str = "Arial Narrow",
    size_half_pt: str = "20",
    bold: bool = False,
    color_hex: str = "111827",
) -> ET.Element:
    rpr = ET.Element(f"{W}rPr")
    rfonts = ET.SubElement(rpr, f"{W}rFonts")
    rfonts.set(f"{W}ascii", font_name)
    rfonts.set(f"{W}hAnsi", font_name)
    rfonts.set(f"{W}cs", font_name)
    if bold:
        ET.SubElement(rpr, f"{W}b")
    color = ET.SubElement(rpr, f"{W}color")
    color.set(f"{W}val", color_hex)
    sz = ET.SubElement(rpr, f"{W}sz")
    sz.set(f"{W}val", size_half_pt)
    sz_cs = ET.SubElement(rpr, f"{W}szCs")
    sz_cs.set(f"{W}val", size_half_pt)
    return rpr


def _make_appendix_para(
    text: str,
    r_pr: ET.Element | None = None,
    space_before: str = "60",
    space_after: str = "80",
    align: str = "",
) -> ET.Element:
    p = ET.Element(f"{W}p")
    ppr = ET.SubElement(p, f"{W}pPr")
    sp = ET.SubElement(ppr, f"{W}spacing")
    sp.set(f"{W}before", space_before)
    sp.set(f"{W}after", space_after)
    if align:
        jc = ET.SubElement(ppr, f"{W}jc")
        jc.set(f"{W}val", align)
    p.append(_build_styled_run(text, r_pr))
    return p


def _make_bordered_table(
    headers: list[str],
    rows: list[list[tuple[str, str, bool, str]]],
    col_widths_dxa: list[int],
    font_name: str = "Arial Narrow",
) -> ET.Element:
    """
    Build a standards-compliant bordered OpenXML <w:tbl>.

    Each row cell tuple is `(text, fill_hex_or_empty, is_bold, align_or_empty)`.
    """
    tbl = ET.Element(f"{W}tbl")
    tbl_pr = ET.SubElement(tbl, f"{W}tblPr")
    tbl_w = ET.SubElement(tbl_pr, f"{W}tblW")
    tbl_w.set(f"{W}w", str(sum(col_widths_dxa)))
    tbl_w.set(f"{W}type", "dxa")

    borders = ET.SubElement(tbl_pr, f"{W}tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        b_el = ET.SubElement(borders, f"{W}{side}")
        b_el.set(f"{W}val", "single")
        b_el.set(f"{W}sz", "4")
        b_el.set(f"{W}space", "0")
        b_el.set(f"{W}color", "94A3B8")

    cell_mar = ET.SubElement(tbl_pr, f"{W}tblCellMar")
    for side, w_val in (("top", "70"), ("bottom", "70"), ("left", "100"), ("right", "100")):
        m_el = ET.SubElement(cell_mar, f"{W}{side}")
        m_el.set(f"{W}w", w_val)
        m_el.set(f"{W}type", "dxa")

    grid = ET.SubElement(tbl, f"{W}tblGrid")
    for w_dxa in col_widths_dxa:
        gc = ET.SubElement(grid, f"{W}gridCol")
        gc.set(f"{W}w", str(w_dxa))

    def _append_row(cells: list[tuple[str, str, bool, str]], is_header: bool = False) -> None:
        tr = ET.SubElement(tbl, f"{W}tr")
        if is_header:
            tr_pr = ET.SubElement(tr, f"{W}trPr")
            ET.SubElement(tr_pr, f"{W}tblHeader")
        for c_idx, (txt, fill_hex, is_bold, align) in enumerate(cells):
            tc = ET.SubElement(tr, f"{W}tc")
            tc_pr = ET.SubElement(tc, f"{W}tcPr")
            w_val = col_widths_dxa[c_idx] if c_idx < len(col_widths_dxa) else 1500
            tc_w = ET.SubElement(tc_pr, f"{W}tcW")
            tc_w.set(f"{W}w", str(w_val))
            tc_w.set(f"{W}type", "dxa")
            if fill_hex:
                shd = ET.SubElement(tc_pr, f"{W}shd")
                shd.set(f"{W}val", "clear")
                shd.set(f"{W}color", "auto")
                shd.set(f"{W}fill", fill_hex)
            txt_color = "FFFFFF" if fill_hex == "1F4E78" else "111827"
            r_pr = _make_appendix_rpr(
                font_name=font_name,
                size_half_pt="18",
                bold=is_bold or is_header,
                color_hex=txt_color,
            )
            tc.append(_make_appendix_para(txt, r_pr=r_pr, space_before="30", space_after="30", align=align))

    if headers:
        _append_row([(h, "1F4E78", True, "center" if idx >= 3 and len(headers) == 7 else "left") for idx, h in enumerate(headers)], is_header=True)
    for row in rows:
        _append_row(row, is_header=False)

    return tbl


def _set_para_left_align(p: ET.Element) -> None:
    """Switch justified (<w:jc w:val='both'/>) paragraphs to left alignment so values do not stretch."""
    p_pr = p.find(f"{W}pPr")
    if p_pr is None:
        p_pr = ET.Element(f"{W}pPr")
        p.insert(0, p_pr)
    jc = p_pr.find(f"{W}jc")
    if jc is None:
        jc = ET.SubElement(p_pr, f"{W}jc")
    jc.set(f"{W}val", "left")


def _is_empty_spacer_para(p: ET.Element) -> bool:
    if p.tag != f"{W}p":
        return False
    if _para_text(p).strip():
        return False
    if p.find(f".//{W}drawing") is not None or p.find(f".//{W}pict") is not None:
        return False
    if p.find(f".//{W}br") is not None:
        return False
    return True


def _is_underline_only_text(txt: str) -> bool:
    cleaned = txt.strip()
    return bool(cleaned) and bool(re.fullmatch(r"[_\-\s]+", cleaned))


def compact_bank_account_individu_layout(root: ET.Element, values: dict[str, str]) -> None:
    """Compact Borang Maklumat Akaun (Individu) so it stays on 1 clean page with aligned footer rows."""
    parent_map = {child: par for par in root.iter() for child in par}
    target_tbl: ET.Element | None = None
    for tbl in root.iter(f"{W}tbl"):
        if "nama bank/cawangan" in _table_full_text(tbl).lower():
            target_tbl = tbl
            break
    if target_tbl is None:
        return

    # 1. Collapse double blank spacer paragraphs immediately before/after the heading above the table
    tbl_parent = parent_map.get(target_tbl)
    if tbl_parent is not None:
        sibs = list(tbl_parent)
        t_pos = sibs.index(target_tbl)
        to_remove_body: list[ET.Element] = []
        for idx in range(max(0, t_pos - 10), t_pos):
            if idx + 1 < t_pos and _is_empty_spacer_para(sibs[idx]) and _is_empty_spacer_para(sibs[idx + 1]):
                to_remove_body.append(sibs[idx])
        for el in to_remove_body:
            tbl_parent.remove(el)

    rows = target_tbl.findall(f"{W}tr")
    bank_addr_filled = bool(str(values.get("bank_address") or "").strip())

    # 2. Identify & clean Alamat Bank leftover underline rows, empty spacer row, Tandatangan wrap, and R10 split
    rows_to_remove: list[ET.Element] = []
    alamat_bank_idx: int | None = None
    footer_row: ET.Element | None = None

    for r_idx, tr in enumerate(rows):
        tcs = tr.findall(f"{W}tc")
        row_txt = " ".join(_direct_cell_text(tc) for tc in tcs).strip()
        row_low = row_txt.lower()
        if not row_txt:
            rows_to_remove.append(tr)
            continue
        if "alamat bank" in row_low:
            alamat_bank_idx = r_idx
        if "tandatangan" in row_low and len(tcs) >= 5:
            # Trim 27-underscore line to 22 underscores so the trailing '_' never wraps onto a second line
            for p in tcs[4].findall(f"{W}p"):
                pt = _para_text(p).strip()
                if _is_underline_only_text(pt) and len(pt) > 22:
                    r_pr = _extract_para_rpr(p, strip_bold=False)
                    _replace_paragraph_runs_preserving_style(p, "_" * 22, r_pr=r_pr)
        if "no.telefon/fax" in row_low and "email" in row_low:
            footer_row = tr

    if bank_addr_filled and alamat_bank_idx is not None:
        # Remove unused R06 underline-only row and trim R07's leftover underline paragraph
        for off in (1, 2):
            cand_idx = alamat_bank_idx + off
            if not (0 <= cand_idx < len(rows)):
                continue
            cand_tr = rows[cand_idx]
            cand_tcs = cand_tr.findall(f"{W}tc")
            if len(cand_tcs) < 3:
                continue
            c2_ps = cand_tcs[2].findall(f"{W}p")
            if off == 1 and all(_is_underline_only_text(_para_text(p)) or not _para_text(p).strip() for p in c2_ps):
                rows_to_remove.append(cand_tr)
            elif off == 2:
                for p in list(c2_ps):
                    if _is_underline_only_text(_para_text(p)):
                        cand_tcs[2].remove(p)

    for tr in rows_to_remove:
        if tr in list(target_tbl):
            target_tbl.remove(tr)

    # 3. Split fragile multi-paragraph footer row (Alamat / No.Telefon/Fax / Email) into 3 aligned rows
    if footer_row is not None and footer_row in list(target_tbl):
        addr_val = clean_xml_text(str(values.get("bank_applicant_address") or "")).strip()
        phone_val = clean_xml_text(str(values.get("bank_phone") or "")).strip()
        email_val = clean_xml_text(str(values.get("bank_email") or "")).strip()
        footer_specs = [
            ("Alamat", " :", addr_val),
            ("No.Telefon/Fax", " :", phone_val),
            ("Email", " :", email_val),
        ]
        f_pos = list(target_tbl).index(footer_row)
        new_rows: list[ET.Element] = []
        for lbl_txt, colon_txt, val_txt in footer_specs:
            cloned_tr = copy.deepcopy(footer_row)
            # Each copy holds one line of the original 3-line row: drop its full-row minimum height and
            # its empty spacer paragraphs, or the block triples in height and spills onto page 2.
            tr_pr = cloned_tr.find(f"{W}trPr")
            tr_h = tr_pr.find(f"{W}trHeight") if tr_pr is not None else None
            if tr_pr is not None and tr_h is not None:
                tr_pr.remove(tr_h)
            c_tcs = cloned_tr.findall(f"{W}tc")
            for tc in c_tcs[2:5]:
                for extra_p in tc.findall(f"{W}p")[1:]:
                    tc.remove(extra_p)
            if len(c_tcs) >= 5:
                _inject_replace(c_tcs[2], lbl_txt)
                _inject_replace(c_tcs[3], colon_txt)
                _inject_replace(c_tcs[4], val_txt)
                for tc_i in (2, 3, 4):
                    for p in c_tcs[tc_i].findall(f"{W}p"):
                        _set_para_left_align(p)
            new_rows.append(cloned_tr)
        target_tbl.remove(footer_row)
        for offset, nr in enumerate(new_rows):
            target_tbl.insert(f_pos + offset, nr)

    # 4. Left-align filled value cells so Word never stretches short names/addresses with jc="both"
    for tr in target_tbl.findall(f"{W}tr"):
        tcs = tr.findall(f"{W}tc")
        for ci, tc in enumerate(tcs):
            if ci < 2:
                continue
            for p in tc.findall(f"{W}p"):
                pt = _para_text(p).strip()
                if "untuk tujuan pembayaran" in pt.lower():
                    continue
                jc = p.find(f"{W}pPr/{W}jc")
                if jc is not None and jc.get(f"{W}val") == "both":
                    _set_para_left_align(p)


def append_proposal_appendix_to_docx(
    root: ET.Element,
    values: dict[str, str],
    vote_rows: list[tuple[str, str, str]],
) -> bool:
    """
    Append an enclosed Full Research Proposal, Flow Chart, Milestone Gantt Chart & Budget Summary
    Appendix (`LAMPIRAN A`) directly inside the same `.docx` before `<w:body>`'s trailing `<w:sectPr>`.
    """
    body = root.find(f"{W}body")
    if body is None:
        return False

    has_content = any(
        str(values.get(k) or "").strip()
        for k in (
            "project_title",
            "leader_name",
            "proposal_executive_summary",
            "research_background",
            "research_objectives",
            "research_methodology",
            "expected_results",
            "proposal_flowchart",
            "gantt_milestones_rows",
            "proposal_references",
            "requested_budget",
        )
    ) or bool(vote_rows)
    if not has_content:
        return False

    # Detect template font family if present (defaults to Arial Narrow used in official RMC forms)
    font_name = "Arial Narrow"
    first_rfonts = root.find(f".//{W}rFonts")
    if first_rfonts is not None:
        cand = first_rfonts.get(f"{W}ascii") or first_rfonts.get(f"{W}hAnsi")
        if cand:
            font_name = cand

    elements: list[ET.Element] = []

    # Clean page break separating official RMC Form (Sections A-H) and Enclosed Appendix A
    pb_p = ET.Element(f"{W}p")
    pb_r = ET.SubElement(pb_p, f"{W}r")
    pb_br = ET.SubElement(pb_r, f"{W}br")
    pb_br.set(f"{W}type", "page")
    elements.append(pb_p)

    # Banner Heading
    elements.append(
        _make_appendix_para(
            "APPENDIX A / LAMPIRAN A: COMPLETE RESEARCH PROPOSAL & MILESTONE GANTT CHART",
            r_pr=_make_appendix_rpr(font_name=font_name, size_half_pt="24", bold=True, color_hex="1F4E78"),
            space_before="80",
            space_after="40",
            align="center",
        )
    )
    elements.append(
        _make_appendix_para(
            "Kertas Cadangan Penyelidikan Lengkap, Carta Alir Aktiviti & Carta Gantt (Universiti Utara Malaysia — RMC)",
            r_pr=_make_appendix_rpr(font_name=font_name, size_half_pt="18", bold=False, color_hex="475569"),
            space_before="0",
            space_after="160",
            align="center",
        )
    )

    h2_rpr = _make_appendix_rpr(font_name=font_name, size_half_pt="21", bold=True, color_hex="1F4E78")
    body_rpr = _make_appendix_rpr(font_name=font_name, size_half_pt="19", bold=False, color_hex="111827")

    # 1. Project Overview Table
    overview_pairs = [
        ("Title of Proposed Research / Tajuk Penyelidikan", str(values.get("project_title") or "-").strip()),
        (
            "Project Leader & Staff ID / Ketua Projek & No.Per.",
            " — ".join(p for p in (str(values.get("leader_name") or "").strip(), f"Staff ID: {values.get('staff_id')}" if str(values.get("staff_id") or "").strip() else "") if p) or "-",
        ),
        ("School / Pusat Pengajian", str(values.get("school") or "-").strip()),
        (
            "Category & Niche Area / Kategori & Bidang Tujahan",
            " | ".join(p for p in (str(values.get("research_category") or "").strip(), str(values.get("niche_area") or "").strip()) if p) or "-",
        ),
        (
            "FOR & SOE Codes / Kod FOR & SOE",
            " | ".join(p for p in (f"FOR: {values.get('for_code')}" if str(values.get("for_code") or "").strip() else "", f"SOE: {values.get('soe_code')}" if str(values.get("soe_code") or "").strip() else "") if p) or "-",
        ),
        (
            "Duration / Tempoh Penyelidikan",
            " ".join(
                p
                for p in (
                    str(values.get("duration_months") or "").strip(),
                    f"({values.get('duration_from')} – {values.get('duration_to')})"
                    if (str(values.get("duration_from") or "").strip() or str(values.get("duration_to") or "").strip())
                    else "",
                )
                if p
            )
            or "-",
        ),
        ("Target Indexed Journal (Scopus / WoS)", str(values.get("target_journal") or "-").strip()),
        ("Total Requested Budget / Jumlah Dipohon", str(values.get("requested_budget") or "-").strip()),
    ]
    elements.append(_make_appendix_para("1. Project Summary / Ringkasan Projek", r_pr=h2_rpr, space_before="100", space_after="80"))
    overview_rows = [
        [(lbl, "F1F5F9", True, "left"), (val, "", False, "left")]
        for lbl, val in overview_pairs
    ]
    elements.append(_make_bordered_table([], overview_rows, [3200, 6200], font_name=font_name))

    # 2. Consolidated Research Proposal Narrative
    narrative_blocks = [
        ("2.1 Executive Summary / Ringkasan Eksekutif", str(values.get("proposal_executive_summary") or "").strip()),
        ("2.2 Research Background, Problem Statement, Hypothesis & Literature Review", str(values.get("research_background") or "").strip()),
        ("2.3 Research Objectives / Objektif Penyelidikan", str(values.get("research_objectives") or "").strip()),
        ("2.4 Research Methodology / Kaedah Penyelidikan", str(values.get("research_methodology") or "").strip()),
        ("2.5 Expected Results, Publications & Human Capital Benefits", str(values.get("expected_results") or "").strip()),
        ("2.6 Key References / Rujukan Utama", str(values.get("proposal_references") or "").strip()),
    ]
    present_narratives = [(title, txt) for title, txt in narrative_blocks if txt]
    if present_narratives:
        elements.append(_make_appendix_para("2. Complete Research Proposal / Kertas Cadangan Penyelidikan", r_pr=h2_rpr, space_before="180", space_after="60"))
        sub_rpr = _make_appendix_rpr(font_name=font_name, size_half_pt="19", bold=True, color_hex="0F172A")
        for sub_title, txt in present_narratives:
            elements.append(_make_appendix_para(sub_title, r_pr=sub_rpr, space_before="100", space_after="40"))
            elements.append(_make_appendix_para(txt, r_pr=body_rpr, space_before="0", space_after="90"))

    # 3. Research Activities Flow Chart / Phases
    flow_txt = str(values.get("proposal_flowchart") or "").strip()
    if flow_txt:
        elements.append(_make_appendix_para("3. Research Activities Flow Chart / Carta Alir Aktiviti Penyelidikan", r_pr=h2_rpr, space_before="160", space_after="60"))
        flow_lines = [ln.strip() for ln in flow_txt.splitlines() if ln.strip()]
        flow_rows = [
            [(f"Step {i}", "F1F5F9", True, "center"), (line, "", False, "left")]
            for i, line in enumerate(flow_lines, start=1)
        ]
        elements.append(_make_bordered_table(["Stage", "Research Activity & Transition Flow"], flow_rows, [1400, 8000], font_name=font_name))

    # 4. Milestone & Gantt Chart Table
    gantt_items = parse_gantt_milestones(str(values.get("gantt_milestones_rows") or ""))
    if gantt_items:
        elements.append(_make_appendix_para("4. Milestone & Gantt Chart / Carta Gantt & Batu Tanda Penyelidikan", r_pr=h2_rpr, space_before="180", space_after="60"))
        gantt_rows: list[list[tuple[str, str, bool, str]]] = []
        for item in gantt_items:
            q_cells = [
                ("■" if active else "", "DBEAFE" if active else "", True, "center")
                for active in item["quarters"]
            ]
            gantt_rows.append(
                [
                    (str(item["no"]), "", False, "center"),
                    (item["activity"], "", False, "left"),
                    (item["deliverable"] or item["timeline"], "", False, "left"),
                    *q_cells,
                ]
            )
        elements.append(
            _make_bordered_table(
                ["No.", "Research Activity / Milestone", "Deliverable / Output", "Q1\n(M1–3)", "Q2\n(M4–6)", "Q3\n(M7–9)", "Q4\n(M10–12)"],
                gantt_rows,
                [600, 3200, 2400, 800, 800, 800, 800],
                font_name=font_name,
            )
        )

    # 5. Consolidated Budget Summary Table
    if vote_rows or str(values.get("requested_budget") or "").strip():
        elements.append(_make_appendix_para("5. Consolidated Budget Breakdown / Ringkasan Belanjawan Mengikut Vot", r_pr=h2_rpr, space_before="180", space_after="60"))
        b_rows: list[list[tuple[str, str, bool, str]]] = [
            [(v_label, "F8FAFC", True, "left"), (v_detail, "", False, "left"), (v_sub, "", False, "right")]
            for v_label, v_detail, v_sub in vote_rows
        ]
        total_str = str(values.get("requested_budget") or "").strip()
        if total_str:
            b_rows.append(
                [
                    ("TOTAL AMOUNT / JUMLAH BESAR", "E2E8F0", True, "left"),
                    ("Consolidated Requested Grant Amount", "E2E8F0", True, "left"),
                    (total_str, "E2E8F0", True, "right"),
                ]
            )
        elements.append(
            _make_bordered_table(
                ["Vote / Vot", "Expenditure Details & Justification", "Subtotal"],
                b_rows,
                [2100, 5600, 1700],
                font_name=font_name,
            )
        )

    # Insert all appendix elements directly before trailing <w:sectPr>
    body_children = list(body)
    sect_idx = next((i for i, ch in enumerate(body_children) if ch.tag == f"{W}sectPr"), len(body_children))
    for offset, el in enumerate(elements):
        body.insert(sect_idx + offset, el)
    return True


DATE_LABEL_RE = re.compile(r"\s*(date|tarikh)\b", re.IGNORECASE)
SIGNATURE_LABEL_RE = re.compile(r"tandatangan|signature|t\s*/\s*tangan|t\.\s*tangan", re.IGNORECASE)


def build_dynamic_docx_schema_and_mapping(
    docx_path: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Synthesize dynamic UI sections & mapping rules for any unmapped UUM .docx form."""
    info = inspect_docx_structure(docx_path)
    detected = info.get("detected_fields") or []
    if not detected:
        return [], []

    sensitive_re = re.compile(r"(?:ic|kad\s*pengenalan|passport|staff|pekerja|matrik|matric|tel|phone|emel|email|akaun|bank|s/o)", re.IGNORECASE)
    staff_id_re = re.compile(r"(?:staff\s*id|no\.?\s*pekerja|no\.?\s*staf|no\.?\s*per\b)", re.IGNORECASE)
    ui_fields: list[dict[str, Any]] = []
    mapping_specs: list[dict[str, Any]] = []
    for item in detected:
        lbl = str(item["label"])
        is_sens = bool(sensitive_re.search(lbl))
        fld_entry: dict[str, Any] = {
            "key": item["key"],
            "label": lbl,
            "type": "text",
            "placeholder": "Enter Staff ID (No.Per.) or name to autofill" if staff_id_re.search(lbl) else ("Leave blank to fill in Word" if is_sens else f"Enter {lbl[:40]}"),
            "sensitive": is_sens,
        }
        if staff_id_re.search(lbl):
            fld_entry["staff_id_lookup"] = "dynamic_staff"
        if SIGNATURE_LABEL_RE.search(lbl):
            fld_entry["signature"] = True
        elif DATE_LABEL_RE.match(lbl):
            fld_entry["type"] = "date"
        ui_fields.append(fld_entry)
        mapping_specs.append(
            {
                "key": item["key"],
                "table_index": int(item["table_index"]),
                "row_index": int(item["row_index"]),
                "col_index": int(item["col_index"]),
                "mode": str(item["mode"]),
            }
        )

    sections = [
        {
            "title": f"Auto-Detected Word Form Fields ({len(ui_fields)} fields via MS Word MCP)",
            "fields": ui_fields,
        }
    ]
    return sections, mapping_specs


def extract_docx_sections_preview(docx_bytes: bytes, max_items: int = 40) -> list[dict[str, Any]]:
    """Extract a readable summary of non-empty tables and key filled paragraphs from a filled .docx."""
    with zipfile.ZipFile(io.BytesIO(docx_bytes), "r") as zf:
        doc_xml = zf.read("word/document.xml")
    root, _ns, _attrs = parse_docx_xml(doc_xml)

    previews: list[dict[str, Any]] = []
    for t_idx, tbl in enumerate(root.iter(f"{W}tbl")):
        rows_out: list[str] = []
        for tr in tbl.findall(f"{W}tr"):
            cells = [_direct_cell_text(tc) for tc in tr.findall(f"{W}tc")]
            non_empty = [c for c in cells if c]
            if non_empty:
                rows_out.append(" | ".join(non_empty[:6])[:220])
        if rows_out:
            previews.append(
                {
                    "kind": "table",
                    "index": t_idx,
                    "heading": rows_out[0][:90],
                    "lines": rows_out[:12],
                }
            )
        if len(previews) >= max_items:
            break
    return previews


# ==============================================================================
# 4. Standards-Compliant MS Word MCP Server (JSON-RPC 2.0) & Client
# ==============================================================================


class WordMCPServer:
    """
    Model Context Protocol (MCP) JSON-RPC 2.0 server for UUM Microsoft Word (.docx) forms.

    Security guarantees:
    - All template reads are strictly path-jailed inside `allowed_docs_dir`.
    - `allow_disk_output=False` (HTTP transport) rejects any `output_path` argument and runs
      strictly in-memory.
    - `allow_disk_output=True` (local stdio transport) forbids writing inside `allowed_docs_dir`
      (`circular_forms/`) or overwriting any source template, and requires `.docx`.
    """

    def __init__(
        self,
        root_dir: str,
        allowed_docs_dir: str,
        doc_registry_getter: Callable[[], dict[str, dict[str, Any]]],
        schema_getter: Callable[[dict[str, Any]], dict[str, Any]],
        fill_executor: Callable[[str, str, dict[str, str]], tuple[bytes, dict[str, Any]]],
        allow_disk_output: bool = False,
    ) -> None:
        self.root_dir = os.path.realpath(root_dir)
        self.allowed_docs_dir = os.path.realpath(allowed_docs_dir)
        self._doc_registry_getter = doc_registry_getter
        self._schema_getter = schema_getter
        self._fill_executor = fill_executor
        self.allow_disk_output = allow_disk_output

    def _resolve_doc_template(self, doc_id: str) -> tuple[str, dict[str, Any]]:
        registry = self._doc_registry_getter()
        meta = registry.get(doc_id)
        if not meta:
            did_up = doc_id.strip().upper()
            meta = registry.get(did_up)
        if not meta:
            raise KeyError(f"Document ID '{doc_id}' not found in UUM registry.")
        rel_path = str(meta.get("file_path") or "")
        if not rel_path:
            raise FileNotFoundError(f"Document '{doc_id}' has no file_path.")
        resolved = os.path.realpath(os.path.join(self.root_dir, rel_path))
        if not resolved.startswith(self.allowed_docs_dir + os.sep):
            raise PermissionError("Access denied outside circular_forms repository.")
        if not os.path.isfile(resolved):
            raise FileNotFoundError(f"Official file not found on disk: {rel_path}")
        if not resolved.lower().endswith(".docx"):
            raise ValueError(f"Document '{doc_id}' is not a Microsoft Word (.docx) file.")
        return resolved, meta

    def _validate_and_write_output(self, output_path: str, source_path: str, docx_bytes: bytes) -> str:
        if not self.allow_disk_output:
            raise PermissionError(
                "output_path is forbidden on HTTP transport; operate in-memory with return_base64 or preview."
            )
        raw_out = str(output_path or "").strip()
        if not raw_out:
            raise ValueError("output_path cannot be empty.")
        resolved_out = os.path.realpath(raw_out)
        if not resolved_out.lower().endswith(".docx"):
            raise ValueError("output_path must end with .docx")
        if resolved_out == self.allowed_docs_dir or resolved_out.startswith(self.allowed_docs_dir + os.sep):
            raise PermissionError("Writing filled files inside circular_forms/ is forbidden.")
        if resolved_out == os.path.realpath(source_path):
            raise PermissionError("Overwriting an official source template is forbidden.")
        parent_dir = os.path.dirname(resolved_out)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        with open(resolved_out, "wb") as f:
            f.write(docx_bytes)
        return resolved_out

    def get_tool_definitions(self) -> list[dict[str, Any]]:
        """Return MCP `tools/list` schema descriptors."""
        return [
            {
                "name": "word_list_fillable_forms",
                "description": (
                    "List Microsoft Word (.docx) forms in the UUM repository, indicating curated "
                    "deep-mapped forms and dynamically fillable .docx forms."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "department": {"type": "string", "description": "Optional department filter (e.g., RMC, Bendahari, HEA)."},
                        "curated_only": {"type": "boolean", "description": "Return only curated deep-mapped forms."},
                    },
                },
            },
            {
                "name": "word_inspect_docx",
                "description": (
                    "Inspect an official UUM Microsoft Word (.docx) file's tables, nested tables, "
                    "empty value cells, and underscore/dotted placeholder paragraphs."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "doc_id": {"type": "string", "description": "UUM document ID (e.g., FORM-RMC-060, FORM-RMC-073)."},
                    },
                    "required": ["doc_id"],
                },
            },
            {
                "name": "word_get_form_schema",
                "description": (
                    "Return the complete fillable section/field schema and submission checklist for "
                    "a UUM Word (.docx) form (curated deep schema or dynamic MCP schema)."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "doc_id": {"type": "string", "description": "UUM document ID."},
                    },
                    "required": ["doc_id"],
                },
            },
            {
                "name": "word_fill_uum_form",
                "description": (
                    "Fill an official UUM Microsoft Word (.docx) form in-place while preserving "
                    "100% of logos, embedded fonts, styles, and OpenXML namespaces."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "doc_id": {"type": "string", "description": "UUM document ID."},
                        "values": {"type": "object", "description": "Map of form field keys to string values."},
                        "return_base64": {"type": "boolean", "description": "Include base64-encoded filled .docx in result."},
                        "include_preview": {"type": "boolean", "description": "Include text preview of filled Word tables."},
                        "output_path": {
                            "type": "string",
                            "description": "Local stdio-only output .docx path (rejected on HTTP; forbidden inside circular_forms/).",
                        },
                    },
                    "required": ["doc_id", "values"],
                },
            },
            {
                "name": "word_edit_docx_elements",
                "description": (
                    "Low-level MS Word editor: write directly to specific (table_index, row_index, col_index) "
                    "cells or replace dotted/underscore placeholder paragraphs in any UUM .docx template."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "doc_id": {"type": "string", "description": "UUM document ID."},
                        "cell_edits": {
                            "type": "array",
                            "items": {"type": "object"},
                            "description": "List of {table_index, row_index, col_index, value, mode?}.",
                        },
                        "paragraph_replacements": {
                            "type": "array",
                            "items": {"type": "object"},
                            "description": "List of {para_anchor, slot_values?, value?, occurrence?}.",
                        },
                        "return_base64": {"type": "boolean"},
                        "output_path": {"type": "string"},
                    },
                    "required": ["doc_id"],
                },
            },
        ]

    def _call_tool_structured(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if name == "word_list_fillable_forms":
            dept_filter = str(arguments.get("department") or "").strip().lower()
            curated_only = bool(arguments.get("curated_only", False))
            items: list[dict[str, Any]] = []
            for doc_id, meta in sorted(self._doc_registry_getter().items()):
                fp = str(meta.get("file_path") or "")
                if not fp.lower().endswith(".docx"):
                    continue
                dept = str(meta.get("department") or meta.get("college") or "")
                if dept_filter and dept_filter not in dept.lower():
                    continue
                schema = self._schema_getter(meta)
                if curated_only and not schema.get("is_curated"):
                    continue
                items.append(
                    {
                        "doc_id": doc_id,
                        "form_code": schema.get("form_code") or doc_id,
                        "title": meta.get("title") or meta.get("form_title") or doc_id,
                        "department": dept,
                        "fillable": bool(schema.get("fillable")),
                        "fill_mode": schema.get("fill_mode", "curated_mcp" if schema.get("is_curated") else "dynamic_mcp"),
                        "section_count": len(schema.get("sections", [])),
                    }
                )
            return {"count": len(items), "forms": items}

        if name == "word_inspect_docx":
            doc_id = str(arguments.get("doc_id") or "").strip()
            resolved, meta = self._resolve_doc_template(doc_id)
            info = inspect_docx_structure(resolved)
            info["doc_id"] = doc_id
            info["title"] = meta.get("title") or meta.get("form_title") or doc_id
            return info

        if name == "word_get_form_schema":
            doc_id = str(arguments.get("doc_id") or "").strip()
            _resolved, meta = self._resolve_doc_template(doc_id)
            return self._schema_getter(meta)

        if name == "word_fill_uum_form":
            doc_id = str(arguments.get("doc_id") or "").strip()
            raw_vals = arguments.get("values")
            if not isinstance(raw_vals, dict):
                raise ValueError("values must be a JSON object.")
            if arguments.get("output_path") and not self.allow_disk_output:
                raise PermissionError(
                    "output_path is rejected on HTTP transport; use return_base64 or include_preview."
                )
            resolved, _meta = self._resolve_doc_template(doc_id)
            values = {str(k): str(v)[:4000] for k, v in raw_vals.items() if v is not None}
            docx_bytes, report = self._fill_executor(resolved, doc_id, values)
            result: dict[str, Any] = {
                "doc_id": doc_id,
                "report": report,
                "byte_length": len(docx_bytes),
            }
            if arguments.get("output_path"):
                saved = self._validate_and_write_output(str(arguments["output_path"]), resolved, docx_bytes)
                result["output_path"] = saved
            if bool(arguments.get("return_base64", False)):
                result["docx_base64"] = base64.b64encode(docx_bytes).decode("ascii")
            if bool(arguments.get("include_preview", True)):
                result["sections_preview"] = extract_docx_sections_preview(docx_bytes)
            return result

        if name == "word_edit_docx_elements":
            doc_id = str(arguments.get("doc_id") or "").strip()
            if arguments.get("output_path") and not self.allow_disk_output:
                raise PermissionError(
                    "output_path is rejected on HTTP transport; use return_base64 instead."
                )
            resolved, _meta = self._resolve_doc_template(doc_id)
            with zipfile.ZipFile(resolved, "r") as zin:
                orig_xml = zin.read("word/document.xml")
            root, ns_pairs, root_attrs = parse_docx_xml(orig_xml)
            edit_report = apply_generic_docx_edits(
                root,
                cell_edits=arguments.get("cell_edits"),
                paragraph_replacements=arguments.get("paragraph_replacements"),
            )
            new_xml = serialize_docx_xml(root, ns_pairs, root_attrs)
            docx_bytes = rebuild_docx_zip(resolved, new_xml)
            result = {
                "doc_id": doc_id,
                "report": edit_report,
                "byte_length": len(docx_bytes),
                "sections_preview": extract_docx_sections_preview(docx_bytes),
            }
            if arguments.get("output_path"):
                result["output_path"] = self._validate_and_write_output(
                    str(arguments["output_path"]), resolved, docx_bytes
                )
            if bool(arguments.get("return_base64", False)):
                result["docx_base64"] = base64.b64encode(docx_bytes).decode("ascii")
            return result

        raise KeyError(f"Unknown MCP tool: {name}")

    def _list_resources(self) -> list[dict[str, Any]]:
        resources: list[dict[str, Any]] = []
        for doc_id, meta in sorted(self._doc_registry_getter().items()):
            fp = str(meta.get("file_path") or "")
            if not fp.lower().endswith(".docx"):
                continue
            title = str(meta.get("title") or meta.get("form_title") or doc_id)
            resources.append(
                {
                    "uri": f"uum-word://forms/{doc_id}/schema",
                    "name": f"{doc_id} Schema — {title}",
                    "mimeType": "application/json",
                }
            )
            resources.append(
                {
                    "uri": f"uum-word://forms/{doc_id}/structure",
                    "name": f"{doc_id} Word Structure — {title}",
                    "mimeType": "application/json",
                }
            )
            if len(resources) >= 80:
                break
        return resources

    def _read_resource(self, uri: str) -> dict[str, Any]:
        m = re.match(r"^uum-word://forms/([^/]+)/(schema|structure)$", uri.strip())
        if not m:
            raise ValueError(f"Unsupported resource URI: {uri}")
        doc_id, kind = m.group(1), m.group(2)
        resolved, meta = self._resolve_doc_template(doc_id)
        payload = self._schema_getter(meta) if kind == "schema" else inspect_docx_structure(resolved)
        return {
            "contents": [
                {
                    "uri": uri,
                    "mimeType": "application/json",
                    "text": json.dumps(payload, ensure_ascii=False),
                }
            ]
        }

    def handle_request(self, request: dict[str, Any]) -> dict[str, Any] | None:
        """Process a single MCP JSON-RPC 2.0 request object and return the response (or None for notifications)."""
        req_id = request.get("id")
        method = str(request.get("method") or "")
        raw_params = request.get("params")
        params: dict[str, Any] = raw_params if isinstance(raw_params, dict) else {}

        # Notifications have no id and require no JSON-RPC reply
        if method.startswith("notifications/"):
            return None

        def _ok(res: dict[str, Any]) -> dict[str, Any]:
            return {"jsonrpc": "2.0", "id": req_id, "result": res}

        def _err(code: int, message: str) -> dict[str, Any]:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}

        if method == "initialize":
            client_proto = str(params.get("protocolVersion") or MCP_SUPPORTED_PROTOCOLS[0])
            negotiated = client_proto if client_proto in MCP_SUPPORTED_PROTOCOLS else MCP_SUPPORTED_PROTOCOLS[0]
            return _ok(
                {
                    "protocolVersion": negotiated,
                    "capabilities": {
                        "tools": {"listChanged": False},
                        "resources": {"subscribe": False, "listChanged": False},
                    },
                    "serverInfo": MCP_SERVER_INFO,
                }
            )

        if method == "ping":
            return _ok({})

        if method == "tools/list":
            return _ok({"tools": self.get_tool_definitions()})

        if method == "tools/call":
            tool_name = str(params.get("name") or "")
            raw_tool_args = params.get("arguments")
            tool_args: dict[str, Any] = raw_tool_args if isinstance(raw_tool_args, dict) else {}
            try:
                structured = self._call_tool_structured(tool_name, tool_args)
                return _ok(
                    {
                        "content": [{"type": "text", "text": json.dumps(structured, ensure_ascii=False)}],
                        "structuredContent": structured,
                        "isError": False,
                    }
                )
            except PermissionError as exc:
                return _err(-32602, str(exc))
            except (KeyError, ValueError, FileNotFoundError) as exc:
                return _ok(
                    {
                        "content": [{"type": "text", "text": str(exc)}],
                        "isError": True,
                    }
                )

        if method == "resources/list":
            return _ok({"resources": self._list_resources()})

        if method == "resources/read":
            uri = str(params.get("uri") or "")
            try:
                return _ok(self._read_resource(uri))
            except (KeyError, ValueError, FileNotFoundError, PermissionError) as exc:
                return _err(-32602, str(exc))

        return _err(-32601, f"Method not found: {method}")


class WordMCPClient:
    """In-process MCP JSON-RPC 2.0 client calling `WordMCPServer` tools."""

    def __init__(self, server: WordMCPServer) -> None:
        self._server = server
        self._next_id = 1
        self._initialized = False

    def _rpc(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        req_id = self._next_id
        self._next_id += 1
        resp = self._server.handle_request(
            {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}}
        )
        if resp is None:
            return {}
        if "error" in resp:
            err = resp["error"]
            raise RuntimeError(f"MCP error {err.get('code')}: {err.get('message')}")
        return resp.get("result", {})

    def ensure_initialized(self) -> dict[str, Any]:
        if not self._initialized:
            info = self._rpc(
                "initialize",
                {
                    "protocolVersion": MCP_SUPPORTED_PROTOCOLS[0],
                    "capabilities": {},
                    "clientInfo": {"name": "llm-uum-web-client", "version": "1.0.0"},
                },
            )
            self._server.handle_request({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
            self._initialized = True
            return info
        return {"serverInfo": MCP_SERVER_INFO}

    def list_tools(self) -> list[dict[str, Any]]:
        self.ensure_initialized()
        return list(self._rpc("tools/list").get("tools", []))

    def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        self.ensure_initialized()
        res = self._rpc("tools/call", {"name": name, "arguments": arguments})
        if res.get("isError"):
            msg = ""
            content = res.get("content") or []
            if content and isinstance(content[0], dict):
                msg = str(content[0].get("text") or "")
            raise ValueError(msg or f"MCP tool '{name}' failed.")
        structured = res.get("structuredContent")
        if isinstance(structured, dict):
            return structured
        content = res.get("content") or []
        if content and isinstance(content[0], dict):
            return json.loads(str(content[0].get("text") or "{}"))
        return {}
