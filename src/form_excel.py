"""
Original-layout Excel (.xlsx / .xls) form filling via openpyxl.

Loads a `<name>.xlsx.cellmap.json` map and writes applicant answers directly into the
mapped cells of the official workbook, preserving borders, merged cells, logos, column
widths, print area, and page setup. Approver and office-use cells ("autofill": false)
are never modified.
"""

import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from copy import copy
from typing import Any

import openpyxl
from openpyxl.drawing.image import Image as OpenpyxlImage
from openpyxl.styles import Alignment, Font
from openpyxl.utils import coordinate_to_tuple, get_column_letter
from PIL import Image

EXCEL_CELLMAP_SUFFIX = ".cellmap.json"
EXCEL_MIME_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
_TRUTHY_CHECKBOX = {"1", "true", "yes", "ya", "y", "x", "✓", "✔", "checked", "on"}
_FALSY_CHECKBOX = {"", "0", "false", "no", "tidak", "tiada", "off"}


def count_workbook_drawings(xlsx_source: str | bytes) -> dict[str, int]:
    """Count media images, DrawingML parts, and legacy VML/form-control parts in an .xlsx zip."""
    zf = zipfile.ZipFile(io.BytesIO(xlsx_source)) if isinstance(xlsx_source, bytes) else zipfile.ZipFile(xlsx_source)
    with zf:
        names = zf.namelist()
        media = sum(1 for n in names if n.startswith("xl/media/"))
        drawings = sum(1 for n in names if re.match(r"^xl/drawings/drawing\d+\.xml$", n))
        vml = sum(1 for n in names if re.match(r"^xl/drawings/vmlDrawing\d+\.vml$", n))
        ctrl_props = sum(1 for n in names if n.startswith("xl/ctrlProps/"))
    return {"media": media, "drawings": drawings, "vml": vml, "ctrl_props": ctrl_props}


def verify_openpyxl_preserves_shapes(xlsx_path: str) -> tuple[bool, str]:
    """Verify an openpyxl load/save roundtrip does not drop images, drawings, or form controls."""
    before = count_workbook_drawings(xlsx_path)
    wb = openpyxl.load_workbook(xlsx_path)
    buf = io.BytesIO()
    wb.save(buf)
    after = count_workbook_drawings(buf.getvalue())
    if after["media"] < before["media"] or after["drawings"] < before["drawings"] or after["vml"] < before["vml"] or after["ctrl_props"] < before["ctrl_props"]:
        return False, "skipped (openpyxl loses shapes)"
    return True, "ok"


def convert_xls_to_xlsx_libreoffice(abs_xls: str, abs_target_xlsx: str) -> None:
    """Convert legacy .xls to .xlsx via LibreOffice headless so styles, merges, and logos survive."""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        raise RuntimeError("LibreOffice (soffice) is required to convert .xls workbooks to .xlsx.")
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            [soffice, "--headless", "--convert-to", "xlsx", "--outdir", tmp, abs_xls],
            check=True,
            capture_output=True,
            timeout=90,
        )
        produced = next((os.path.join(tmp, n) for n in os.listdir(tmp) if n.lower().endswith(".xlsx")), "")
        if not produced:
            raise RuntimeError(f"LibreOffice produced no .xlsx output for {os.path.basename(abs_xls)}.")
        os.makedirs(os.path.dirname(abs_target_xlsx), exist_ok=True)
        shutil.copyfile(produced, abs_target_xlsx)


def load_cellmap_spec(abs_json: str) -> dict[str, Any]:
    """Load `<name>.xlsx.cellmap.json`, supporting either `{key: {...}}` or `{\"fields\": {key: {...}}}`."""
    with open(abs_json, encoding="utf-8") as f:
        raw = json.load(f)
    if not isinstance(raw, dict):
        raise ValueError("Invalid Excel cellmap JSON.")
    if "fields" in raw and isinstance(raw["fields"], dict):
        meta = {k: v for k, v in raw.items() if k != "fields"}
        fields_map = raw["fields"]
    else:
        meta = dict(raw.get("_meta") or {}) if isinstance(raw.get("_meta"), dict) else {}
        fields_map = {k: v for k, v in raw.items() if not str(k).startswith("_") and isinstance(v, dict)}
    return {"meta": meta, "fields": fields_map}


def resolve_workbook_path(abs_json: str, spec: dict[str, Any], root_dir: str) -> str:
    """Locate the .xlsx workbook to open (converting a legacy .xls via LibreOffice when needed)."""
    meta = spec.get("meta") or {}
    rel_xlsx = str(meta.get("workbook") or meta.get("source") or "").strip()
    if rel_xlsx:
        cand = rel_xlsx if os.path.isabs(rel_xlsx) else os.path.join(root_dir, rel_xlsx)
        if cand.lower().endswith(".xlsx") and os.path.isfile(cand):
            return cand
        if cand.lower().endswith(".xls") and os.path.isfile(cand):
            converted = abs_json[: -len(EXCEL_CELLMAP_SUFFIX)]
            if not os.path.isfile(converted):
                convert_xls_to_xlsx_libreoffice(cand, converted)
            return converted
    # Infer from `<prefix>/<rel>.xlsx.cellmap.json`
    stem = abs_json[: -len(EXCEL_CELLMAP_SUFFIX)]
    if stem.lower().endswith(".xlsx") and os.path.isfile(stem):
        return stem
    prefix = os.path.join(root_dir, "circular_forms", ".word_converted") + os.sep
    if stem.startswith(prefix):
        orig_rel = os.path.join("circular_forms", stem[len(prefix) :])
        orig_abs = os.path.join(root_dir, orig_rel)
        if os.path.isfile(orig_abs):
            return orig_abs
        orig_xls = re.sub(r"\.xlsx$", ".xls", orig_abs, flags=re.IGNORECASE)
        if os.path.isfile(orig_xls):
            convert_xls_to_xlsx_libreoffice(orig_xls, stem)
            return stem
    raise FileNotFoundError(f"Source Excel workbook not found for {os.path.basename(abs_json)}.")


def _human_label(key: str, entry: dict[str, Any]) -> str:
    lbl = str(entry.get("label") or "").strip()
    if lbl:
        return lbl
    cleaned = re.sub(r"^f\d+_", "", key).replace("_", " ").strip()
    return cleaned[:1].upper() + cleaned[1:] if cleaned else key


def excel_sections(spec: dict[str, Any]) -> list[dict[str, Any]]:
    """Form Studio sections for an Excel cellmap (applicant fields only)."""
    default_sec = str((spec.get("meta") or {}).get("title") or "Excel Form")
    sections: dict[str, list[dict[str, Any]]] = {}
    for key, entry in (spec.get("fields") or {}).items():
        if entry.get("autofill") is False:
            continue
        ftype = str(entry.get("type") or "text").lower()
        label = _human_label(key, entry)
        ui_field: dict[str, Any] = {
            "key": key,
            "label": label,
            "type": {"long_text": "textarea", "checkbox": "select", "date": "date"}.get(ftype, "text"),
            "autofill": True,
        }
        if ftype == "checkbox":
            ui_field["options"] = ["", "✓"]
        elif ftype == "date":
            ui_field["placeholder"] = "DD/MM/YYYY"
        else:
            ui_field["placeholder"] = f"Enter {label[:40]}"
        if ftype == "signature":
            ui_field["signature"] = True
            ui_field["type"] = "text"
        sec_title = str(entry.get("section") or entry.get("sheet") or default_sec)
        sections.setdefault(sec_title, []).append(ui_field)
    return [{"title": title, "fields": fields} for title, fields in sections.items()]


def excel_signature_keys(spec: dict[str, Any]) -> set[str]:
    return {
        k
        for k, entry in (spec.get("fields") or {}).items()
        if entry.get("autofill") is not False and str(entry.get("type") or "").lower() == "signature"
    }


def excel_sections_preview(spec: dict[str, Any], values: dict[str, str], signed: set[str]) -> list[dict[str, Any]]:
    """Preview blocks matching overlay_sections_preview for Form Studio."""
    previews = []
    for idx, section in enumerate(excel_sections(spec)):
        lines = []
        for f in section["fields"]:
            if f.get("signature"):
                lines.append(f"{f['label']} | {'e-signature attached' if f['key'] in signed else 'sign on paper'}")
            elif str(values.get(f["key"]) or "").strip():
                lines.append(f"{f['label']} | {str(values[f['key']]).strip()[:200]}")
        if lines:
            previews.append({"kind": "table", "index": idx, "heading": section["title"][:90], "lines": lines[:12]})
    return previews


def _resolve_target_cell(ws: Any, cell_ref: str) -> tuple[str, tuple[int, int, int, int]]:
    """Return (top_left_coord, (min_col, min_row, max_col, max_row)) for a cell or merged range."""
    ref = cell_ref.split(":")[0].strip().upper()
    row, col = coordinate_to_tuple(ref)
    for rng in ws.merged_cells.ranges:
        if rng.min_row <= row <= rng.max_row and rng.min_col <= col <= rng.max_col:
            tl = f"{get_column_letter(rng.min_col)}{rng.min_row}"
            return tl, (rng.min_col, rng.min_row, rng.max_col, rng.max_row)
    if ":" in cell_ref:
        p0, p1 = (p.strip().upper() for p in cell_ref.split(":", 1))
        r0, c0 = coordinate_to_tuple(p0)
        r1, c1 = coordinate_to_tuple(p1)
        return p0, (min(c0, c1), min(r0, r1), max(c0, c1), max(r0, r1))
    return ref, (col, row, col, row)


def _range_pixel_bounds(ws: Any, bounds: tuple[int, int, int, int]) -> tuple[int, int]:
    """Approximate pixel width and height of a cell or merged range for scaling signature PNGs."""
    c0, r0, c1, r1 = bounds
    width_px = 0.0
    for c in range(c0, c1 + 1):
        col_dim = ws.column_dimensions.get(get_column_letter(c))
        w_chars = float(col_dim.width) if col_dim and col_dim.width else 8.43
        width_px += w_chars * 7.0 + 5.0
    height_px = 0.0
    for r in range(r0, r1 + 1):
        row_dim = ws.row_dimensions.get(r)
        h_pt = float(row_dim.height) if row_dim and row_dim.height else 15.0
        height_px += h_pt * (96.0 / 72.0)
    return max(40, int(width_px)), max(20, int(height_px))


def _coerce_number(val: str) -> int | float | str:
    cleaned = val.replace(",", "").strip()
    if re.fullmatch(r"-?\d+", cleaned):
        if len(cleaned.lstrip("-")) > 1 and cleaned.lstrip("-").startswith("0"):
            return val
        return int(cleaned)
    if re.fullmatch(r"-?\d+\.\d+", cleaned):
        return float(cleaned)
    return val


def fill_excel_form(
    abs_json: str,
    root_dir: str,
    values: dict[str, str],
    signatures: dict[str, bytes] | None = None,
) -> bytes:
    """Fill applicant values and transparent PNG signatures into the original .xlsx workbook in memory."""
    spec = load_cellmap_spec(abs_json)
    xlsx_path = resolve_workbook_path(abs_json, spec, root_dir)
    wb = openpyxl.load_workbook(xlsx_path)
    signatures = signatures or {}

    for key, entry in (spec.get("fields") or {}).items():
        if entry.get("autofill") is False:
            continue
        sheet_name = str(entry.get("sheet") or wb.sheetnames[0])
        ws = wb[sheet_name] if sheet_name in wb.sheetnames else wb[wb.sheetnames[0]]
        cell_ref = str(entry.get("cell") or "").strip()
        if not cell_ref:
            continue
        tl_coord, bounds = _resolve_target_cell(ws, cell_ref)
        ftype = str(entry.get("type") or "text").lower()

        if key in signatures:
            with Image.open(io.BytesIO(signatures[key])) as pil_sig:
                sw, sh = pil_sig.size
            bw, bh = _range_pixel_bounds(ws, bounds)
            scale = min((bw * 0.92) / max(sw, 1), (bh * 0.92) / max(sh, 1))
            ox_img = OpenpyxlImage(io.BytesIO(signatures[key]))
            ox_img.width = max(12, round(sw * scale))
            ox_img.height = max(8, round(sh * scale))
            ws.add_image(ox_img, tl_coord)
            continue

        raw_val = str(values.get(key) or "").strip()
        if not raw_val:
            continue

        cell = ws[tl_coord]
        if ftype == "checkbox":
            low = raw_val.lower()
            if low in _FALSY_CHECKBOX:
                continue
            if low in _TRUTHY_CHECKBOX or raw_val:
                cell.value = "✓"
                cur_align = copy(cell.alignment) if cell.alignment else Alignment()
                cell.alignment = Alignment(
                    horizontal="center",
                    vertical="center",
                    wrap_text=cur_align.wrap_text,
                )
            continue

        if ftype == "number":
            cell.value = _coerce_number(raw_val)
        else:
            cell.value = raw_val
        if isinstance(cell.value, str):
            # openpyxl stores text starting with "=" as a live formula; an answer is always plain text.
            cell.data_type = "s"

        # Preserve workbook font geometry while ensuring readable Arial 10pt black answers.
        cur_font = cell.font
        cell.font = Font(
            name="Arial",
            size=10,
            bold=bool(cur_font.bold) if cur_font else False,
            italic=bool(cur_font.italic) if cur_font else False,
            color="000000",
        )
        if ftype == "long_text" or "\n" in raw_val or bounds[3] > bounds[1]:
            cur_align = copy(cell.alignment) if cell.alignment else Alignment()
            cell.alignment = Alignment(
                horizontal=cur_align.horizontal or "left",
                vertical="top" if ftype == "long_text" else (cur_align.vertical or "center"),
                wrap_text=True,
            )

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
