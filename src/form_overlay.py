"""
Original-layout Word copies of picture-only forms (scanned PDFs, images, Excel/.doc renders).

Each page of the official form becomes a full-page background picture in a .docx, and each answer
is a positioned Word frame over its blank, so the download looks like the original and the answers
stay editable in Word. Gemini vision reads every page once and returns the fields with the box where
each answer is written; that map is saved as `<rel>.overlay.json` next to the other converted copies.
"""

import base64
import io
import json
import os
import re
import subprocess
import tempfile
import zipfile
from typing import Any
from xml.sax.saxutils import escape

from PIL import Image, ImageChops, ImageOps

from src.ai_provider import AIProvider
from src.docx_images import EMU_PER_TWIP, add_image, anchored_picture_xml

MAX_PAGES = 10
RENDER_DPI = 150
# Long side of A4 at 150 dpi: sharp enough to read and print, small enough for the vision call and the .docx.
MAX_PAGE_PX = 1754
# A blank line's box is just the line; answers need room above it (as a fraction of page height).
MIN_TEXT_BOX_H, MIN_SIGNATURE_BOX_H = 0.016, 0.03
# Narrowest answer space worth moving beside a label, and the gap kept from the label (page fractions).
MIN_BOX_W, LABEL_GAP = 0.08, 0.005
# Fewer usable fields means the vision reply was incomplete; the text-based fill-in sheet is safer.
MIN_OVERLAY_FIELDS = 4
A4_SHORT_TW, MAX_PAGE_TW = 11906, 31680
SIGNATURE_MAX_BYTES = 1024 * 1024
SIGNATURE_MAX_PX = 2000
IMAGE_EXTS = {".png", ".jpg", ".jpeg"}
OVERLAY_SUFFIX = ".overlay.json"

PAGE_READER_PROMPT = """You see one page of a printed university form (Malay or English).
List every blank on THIS page that a person fills in, and where the answer is written.
Reply with one JSON object only:
{"is_fillable_form": true|false,
 "looks_filled_in": true|false,
 "title": "form title as printed on this page, or \\"\\"",
 "fields": [{"label": "short label as printed",
             "section": "section heading as printed, or \\"\\"",
             "type": "text|date|number|long_text|signature",
             "label_box_2d": [ymin, xmin, ymax, xmax],
             "box_2d": [ymin, xmin, ymax, xmax]}]}
Both boxes are one flat list of 4 integers in 0-1000 coordinates of this page.
Rules:
- label_box_2d tightly covers ALL printed text of the label (every line, including an English translation line).
- box_2d is the empty space where the answer goes (the blank or dotted line, empty box or empty part of a cell).
  It must not overlap any printed text: for "Nama : ________" it starts after the colon; for a label inside a
  box or cell, it covers only the empty part beside or below the label.
- is_fillable_form is false for guides, circulars, letters or notices with nothing to fill in.
- looks_filled_in is true when the blanks already hold a specific person's handwritten or typed details.
- Keep labels in the form's own language, under 80 characters. Include name, date and signature lines.
- Skip tick boxes, office-use-only parts ("Untuk Kegunaan Pejabat") and instructions."""

_XML_BAD_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_DATA_URL = re.compile(r"^data:image/(png|jpeg);base64,([A-Za-z0-9+/=\s]+)$")


def _fit(img: Image.Image) -> Image.Image:
    img = img.convert("RGB")
    img.thumbnail((MAX_PAGE_PX, MAX_PAGE_PX))
    return img


def page_images(abs_path: str) -> list[Image.Image]:
    """Render up to MAX_PAGES pages of a PDF (or open one image) as RGB pictures, long side <= MAX_PAGE_PX."""
    ext = os.path.splitext(abs_path)[1].lower()
    if ext in IMAGE_EXTS:
        with Image.open(abs_path) as img:
            return [_fit(ImageOps.exif_transpose(img))]
    if ext != ".pdf":
        raise ValueError(f"No page pictures for {ext} files; render them to PDF first")
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            ["pdftoppm", "-r", str(RENDER_DPI), "-l", str(MAX_PAGES), "-png", abs_path, os.path.join(tmp, "p")],
            capture_output=True, timeout=120, check=True,
        )
        pages = []
        for name in sorted(os.listdir(tmp), key=lambda n: int(re.sub(r"\D", "", n) or 0)):
            with Image.open(os.path.join(tmp, name)) as img:
                pages.append(_fit(img))
        return pages


def _png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def _slug(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")[:30] or "field"


def _parse_2d(box_2d: Any) -> list[float] | None:
    """Gemini [ymin, xmin, ymax, xmax] in 0-1000 (sometimes nested once) -> [x0, y0, x1, y1] in 0-1."""
    if isinstance(box_2d, list) and len(box_2d) == 1 and isinstance(box_2d[0], list):
        box_2d = box_2d[0]
    if not isinstance(box_2d, list) or len(box_2d) != 4:
        return None
    try:
        ymin, xmin, ymax, xmax = (min(max(float(v), 0.0), 1000.0) / 1000 for v in box_2d)
    except (TypeError, ValueError):
        return None
    if xmax - xmin < 0.01 or ymax < ymin:
        return None
    return [xmin, ymin, xmax, ymax]


def _overlaps(a: list[float], b: list[float]) -> bool:
    """True when two boxes share real area (not just touching edges)."""
    iw = min(a[2], b[2]) - max(a[0], b[0])
    ih = min(a[3], b[3]) - max(a[1], b[1])
    return iw > 0.005 and ih > 0.3 * min(a[3] - a[1], b[3] - b[1])


def _box_from_2d(box_2d: Any, ftype: str, label_box_2d: Any = None, page_labels: list[list[float]] | None = None) -> list[float] | None:
    """The answer box in 0-1 page coordinates, or None if unusable.

    Vision boxes sometimes land on printed text (their own label or a neighbour's row). Such a box is rebuilt
    from its own label: beside it on the same row, or just below it when there is no room. Thin boxes
    (a blank line) then grow upwards so the answer or signature sits on the line.
    """
    box = _parse_2d(box_2d)
    if box is None:
        return None
    own = _parse_2d(label_box_2d)
    labels = [*(page_labels or []), *([own] if own else [])]
    if own and any(_overlaps(box, lb) for lb in labels):
        if box[2] - own[2] >= MIN_BOX_W:
            box = [own[2] + LABEL_GAP, own[1], box[2], own[3]]
        else:
            top = own[3] + LABEL_GAP
            box = [box[0], top, box[2], max(box[3], top + MIN_TEXT_BOX_H)]
    x0, y0, x1, y1 = box
    min_h = MIN_SIGNATURE_BOX_H if ftype == "signature" else MIN_TEXT_BOX_H
    y0 = max(0.0, min(y0, y1 - min_h))
    return [round(x0, 4), round(y0, 4), round(x1, 4), round(y1, 4)]


def _page_fields(reply: dict[str, Any], page_no: int) -> list[dict[str, Any]]:
    """Usable fields of one vision reply, with answer boxes kept off printed labels."""
    raw = [f for f in reply.get("fields") or [] if isinstance(f, dict)]
    page_labels = [lb for lb in (_parse_2d(f.get("label_box_2d")) for f in raw) if lb]
    fields = []
    for field in raw:
        label = str(field.get("label") or "").strip()[:90]
        ftype = str(field.get("type")) if field.get("type") in {"text", "date", "number", "long_text", "signature"} else "text"
        box = _box_from_2d(field.get("box_2d"), ftype, field.get("label_box_2d"), page_labels)
        if label and box is not None:
            fields.append({"label": label, "type": ftype, "section": str(field.get("section") or "").strip()[:90], "page": page_no, "box": box})
    return fields


def read_overlay_fields(pages: list[Image.Image], title: str, provider: AIProvider | None = None) -> dict[str, Any] | None:
    """Ask Gemini vision for each page's fields and boxes. None if a page got no answer twice."""
    provider = provider or AIProvider()
    spec: dict[str, Any] = {"title": "", "is_fillable_form": False, "looks_filled_in": False, "fields": []}
    for page_no, page in enumerate(pages, start=1):
        reply: dict[str, Any] | None = None
        fields: list[dict[str, Any]] = []
        # Vision replies vary run to run (empty text, no usable boxes); one more try usually gets a full answer.
        for _attempt in range(2):
            reply = provider.complete_json(
                PAGE_READER_PROMPT, f"File name: {title}\nThis is page {page_no} of {len(pages)}.", images=[_png(page)]
            )
            fields = _page_fields(reply, page_no) if reply else []
            if fields or (reply is not None and not reply.get("is_fillable_form")):
                break
        if reply is None:
            return None
        spec["title"] = spec["title"] or str(reply.get("title") or "").strip()
        spec["is_fillable_form"] |= bool(reply.get("is_fillable_form"))
        spec["looks_filled_in"] |= bool(reply.get("looks_filled_in"))
        for field in fields:
            spec["fields"].append({"key": f"f{len(spec['fields']) + 1:02d}_{_slug(field['label'])}", **field})
    return spec


def _page_size_tw(img: Image.Image) -> tuple[int, int]:
    """Page size in twips: the short side is A4's, the long side keeps the picture's aspect."""
    w, h = img.size
    if w <= h:
        pw, ph = A4_SHORT_TW, round(A4_SHORT_TW * h / w)
    else:
        pw, ph = round(A4_SHORT_TW * w / h), A4_SHORT_TW
    scale = min(1.0, MAX_PAGE_TW / max(pw, ph))
    return round(pw * scale), round(ph * scale)


def _font_half_points(text: str, box_w_tw: int, box_h_tw: int, multiline: bool) -> int:
    """Pick 7-11 pt so a single-line answer fits its blank (Arial averages ~0.5 em per character)."""
    size_pt = 9.0 if multiline else min(11.0, max(7.0, box_h_tw / 20 * 0.7))
    if not multiline:
        while size_pt > 7 and len(text) * size_pt * 0.5 > box_w_tw / 20:
            size_pt -= 0.5
    return round(size_pt * 2)


def _frame_paragraph(text: str, box: list[float], page_tw: tuple[int, int], multiline: bool) -> str:
    pw, ph = page_tw
    x0, y0, x1, y1 = round(box[0] * pw), round(box[1] * ph), round(box[2] * pw), round(box[3] * ph)
    hp = _font_half_points(text, x1 - x0, y1 - y0, multiline)
    line_tw = round(hp * 10 * 1.2)
    # Single-line answers sit on the blank's line (bottom of the box), like handwriting would.
    top = y0 if multiline else max(y0, y1 - line_tw)
    height = (y1 - y0) if multiline else line_tw
    rpr = f'<w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:cs="Arial"/><w:color w:val="1F3A93"/><w:sz w:val="{hp}"/><w:szCs w:val="{hp}"/></w:rPr>'
    lines = [escape(_XML_BAD_CHARS.sub("", ln)) for ln in text.split("\n")]
    runs = "".join(
        (f"<w:r>{rpr}<w:br/></w:r>" if i else "") + f'<w:r>{rpr}<w:t xml:space="preserve">{ln}</w:t></w:r>'
        for i, ln in enumerate(lines)
    )
    return (
        f'<w:p><w:pPr><w:framePr w:w="{max(x1 - x0, 200)}" w:h="{height}" w:hRule="atLeast" w:wrap="around" '
        f'w:hAnchor="page" w:vAnchor="page" w:x="{x0}" w:y="{top}"/>'
        f'<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>{runs}</w:p>'
    )


def _sect_pr(page_tw: tuple[int, int]) -> str:
    pw, ph = page_tw
    orient = ' w:orient="landscape"' if pw > ph else ""
    return (
        f'<w:sectPr><w:type w:val="nextPage"/><w:pgSz w:w="{pw}" w:h="{ph}"{orient}/>'
        '<w:pgMar w:top="0" w:right="0" w:bottom="0" w:left="0" w:header="0" w:footer="0" w:gutter="0"/></w:sectPr>'
    )


# Empty flow paragraphs are 1 pt so frames and pictures never push a page onto the next one.
_TINY_PPR = '<w:spacing w:before="0" w:after="0" w:line="20" w:lineRule="exact"/>'
_TINY_RPR = '<w:rPr><w:sz w:val="2"/></w:rPr>'

_DOC_OPEN = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
    'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
    'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
    'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture" '
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><w:body>'
)
_CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/word/document.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>'
)
_ROOT_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Target="word/document.xml" '
    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"/></Relationships>'
)


def build_overlay_docx(
    pages: list[Image.Image],
    fields: list[dict[str, Any]],
    values: dict[str, str],
    signatures: dict[str, bytes] | None = None,
) -> bytes:
    """One section per page: the page picture behind the text, a frame per filled answer, signature pictures."""
    parts: dict[str, bytes] = {"[Content_Types].xml": _CONTENT_TYPES.encode(), "_rels/.rels": _ROOT_RELS.encode()}
    signatures = signatures or {}
    body: list[str] = []
    pic_id = 0
    for page_no, page in enumerate(pages, start=1):
        page_tw = _page_size_tw(page)
        pw, ph = page_tw
        jpg = io.BytesIO()
        page.save(jpg, "JPEG", quality=72, optimize=True)
        pic_id += 1
        anchors = [anchored_picture_xml(add_image(parts, jpg.getvalue(), "jpeg"), pic_id, 0, 0, pw * EMU_PER_TWIP, ph * EMU_PER_TWIP, behind=True)]
        frames = []
        for f in (f for f in fields if f.get("page") == page_no):
            box = f["box"]
            if f["key"] in signatures:
                sig = Image.open(io.BytesIO(signatures[f["key"]]))
                bw, bh = (box[2] - box[0]) * pw, (box[3] - box[1]) * ph
                scale = min(bw / sig.width, bh / sig.height)
                cw, ch = sig.width * scale, sig.height * scale
                x, y = box[0] * pw + (bw - cw) / 2, box[1] * ph + (bh - ch) / 2
                pic_id += 1
                rid = add_image(parts, signatures[f["key"]], "png")
                anchors.append(anchored_picture_xml(rid, pic_id, round(x * EMU_PER_TWIP), round(y * EMU_PER_TWIP), round(cw * EMU_PER_TWIP), round(ch * EMU_PER_TWIP), behind=False))
            text = str(values.get(f["key"]) or "").strip()
            if text:
                frames.append(_frame_paragraph(text, box, page_tw, f.get("type") == "long_text" or "\n" in text))
        body.append(f"<w:p><w:pPr>{_TINY_PPR}</w:pPr>{''.join(anchors)}</w:p>")
        body.extend(frames)
        if page_no < len(pages):
            body.append(f"<w:p><w:pPr>{_TINY_PPR}{_sect_pr(page_tw)}</w:pPr><w:r>{_TINY_RPR}</w:r></w:p>")
        else:
            body.append(_sect_pr(page_tw))
    parts["word/document.xml"] = (_DOC_OPEN + "".join(body) + "</w:body></w:document>").encode("utf-8")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in parts.items():
            z.writestr(name, data)
    return buf.getvalue()


def load_signature(data_url: str) -> bytes:
    """Validate an uploaded signature data URL and return a transparent-background PNG. Never touches disk."""
    m = _DATA_URL.match(str(data_url or "").strip())
    if not m:
        raise ValueError("Signature must be a PNG or JPG image.")
    try:
        raw = base64.b64decode(re.sub(r"\s", "", m.group(2)), validate=True)
    except ValueError as exc:
        raise ValueError("Signature image data is not valid.") from exc
    if len(raw) > SIGNATURE_MAX_BYTES:
        raise ValueError("Signature image is larger than 1 MB.")
    try:
        with Image.open(io.BytesIO(raw)) as probe:
            if probe.format not in {"PNG", "JPEG"}:
                raise ValueError("Signature must be a PNG or JPG image.")
            if max(probe.size) > SIGNATURE_MAX_PX:
                raise ValueError("Signature image is larger than 2000 x 2000 pixels.")
            probe.verify()
        with Image.open(io.BytesIO(raw)) as img:
            rgba = ImageOps.exif_transpose(img).convert("RGBA")
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError("Signature image could not be read.") from exc
    # Paper-white background becomes transparent so the signature sits on the form's line.
    r, g, b, alpha = rgba.split()
    paper = ImageChops.darker(ImageChops.darker(r, g), b).point(lambda v: 255 if v > 225 else 0)
    rgba.putalpha(ImageChops.subtract(alpha, paper))
    bbox = rgba.getbbox()
    if bbox is None:
        raise ValueError("Signature image is blank.")
    return _png(rgba.crop(bbox))


def overlay_pages_for(spec: dict[str, Any], root_dir: str) -> list[Image.Image]:
    """Page pictures for a saved overlay map (from its source PDF/image or the stored .render.pdf)."""
    return page_images(os.path.join(root_dir, spec["pages_from"]))


def load_overlay_spec(abs_json: str) -> dict[str, Any]:
    with open(abs_json, encoding="utf-8") as f:
        return json.load(f)


def generate_overlay(abs_pages_source: str, rel_pages_source: str, abs_target_json: str, title: str, provider: AIProvider | None = None) -> tuple[str, int]:
    """Write `<rel>.overlay.json` for one form. Returns (outcome, field_count); only "kept" writes a file."""
    pages = page_images(abs_pages_source)
    spec = read_overlay_fields(pages, title, provider)
    if spec is None:
        return "failed", 0
    if not spec["is_fillable_form"]:
        return "not_a_form", 0
    if spec["looks_filled_in"]:
        return "looks_filled_in", 0
    if len(spec["fields"]) < MIN_OVERLAY_FIELDS:
        return "no_fields", 0
    spec = {"title": spec["title"] or title, "pages_from": rel_pages_source, "fields": spec["fields"]}
    os.makedirs(os.path.dirname(abs_target_json), exist_ok=True)
    with open(abs_target_json, "w", encoding="utf-8") as f:
        json.dump(spec, f, ensure_ascii=False, indent=1)
    return "kept", len(spec["fields"])


def overlay_sections(spec: dict[str, Any]) -> list[dict[str, Any]]:
    """Form Studio sections from an overlay map, grouped by printed section in page order."""
    sections: dict[str, list[dict[str, Any]]] = {}
    for f in spec.get("fields") or []:
        entry: dict[str, Any] = {
            "key": f["key"],
            "label": f["label"],
            "type": "textarea" if f["type"] == "long_text" else "text",
            "placeholder": "DD/MM/YYYY" if f["type"] == "date" else f"Enter {f['label'][:40]}",
        }
        if f["type"] == "signature":
            entry["signature"] = True
        sections.setdefault(f.get("section") or str(spec.get("title") or "Form"), []).append(entry)
    return [{"title": title, "fields": fields} for title, fields in sections.items()]


def signature_keys(sections: list[dict[str, Any]]) -> set[str]:
    return {f["key"] for s in sections for f in s.get("fields", []) if f.get("signature")}


def parse_signatures(raw: Any, allowed_keys: set[str]) -> dict[str, bytes]:
    """Validate the request's {field_key: data URL} signatures; keys that are not signature fields are ignored."""
    if not isinstance(raw, dict):
        return {}
    return {str(k): load_signature(str(v)) for k, v in raw.items() if str(k) in allowed_keys and v}


def fill_overlay_form(abs_json: str, root_dir: str, values: dict[str, str], signatures: dict[str, bytes]) -> bytes:
    spec = load_overlay_spec(abs_json)
    return build_overlay_docx(overlay_pages_for(spec, root_dir), spec["fields"], values, signatures)


def overlay_sections_preview(spec: dict[str, Any], values: dict[str, str], signed: set[str]) -> list[dict[str, Any]]:
    """Same shape as word_mcp.extract_docx_sections_preview: one block per section, `label | value` lines."""
    previews = []
    for idx, section in enumerate(overlay_sections(spec)):
        lines = []
        for f in section["fields"]:
            if f.get("signature"):
                lines.append(f"{f['label']} | {'e-signature attached' if f['key'] in signed else 'sign on paper'}")
            elif str(values.get(f["key"]) or "").strip():
                lines.append(f"{f['label']} | {str(values[f['key']]).strip()[:200]}")
        if lines:
            previews.append({"kind": "table", "index": idx, "heading": section["title"][:90], "lines": lines[:12]})
    return previews
