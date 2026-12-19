"""
Pictures in .docx files: add an image part and build inline or page-anchored picture XML.

Used for original-layout overlays (scanned page as a background picture, signature images) and for
putting an uploaded signature into a table cell of an existing Word form.
"""

import io
import re
import zipfile
import xml.etree.ElementTree as ET

from PIL import Image

from src.word_mcp import W, parse_docx_xml, serialize_docx_xml

EMU_PER_TWIP = 635
REL_IMAGE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"
RELS_PATH = "word/_rels/document.xml.rels"
DRAWING_NS = (
    'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
    'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
    'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture" '
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
)
DRAWING_PREFIXES = [
    ("wp", "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"),
    ("a", "http://schemas.openxmlformats.org/drawingml/2006/main"),
    ("pic", "http://schemas.openxmlformats.org/drawingml/2006/picture"),
    ("r", "http://schemas.openxmlformats.org/officeDocument/2006/relationships"),
]
_EMPTY_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"></Relationships>'
)


def add_image(parts: dict[str, bytes], data: bytes, ext: str = "png") -> str:
    """Add word/media/<name>.<ext> with its relationship and content type to zip parts; return the rId."""
    rels = parts.get(RELS_PATH, _EMPTY_RELS.encode()).decode("utf-8")
    used = {int(n) for n in re.findall(r'Id="rId(\d+)"', rels)}
    rid = f"rId{max(used, default=0) + 1}"
    media = f"media/img{len([p for p in parts if p.startswith('word/media/')]) + 1}_{rid}.{ext}"
    parts[f"word/{media}"] = data
    parts[RELS_PATH] = rels.replace(
        "</Relationships>", f'<Relationship Id="{rid}" Type="{REL_IMAGE}" Target="{media}"/></Relationships>'
    ).encode("utf-8")
    ctypes = parts["[Content_Types].xml"].decode("utf-8")
    mime = "image/png" if ext == "png" else "image/jpeg"
    if f'Extension="{ext}"' not in ctypes:
        ctypes = ctypes.replace("<Default ", f'<Default Extension="{ext}" ContentType="{mime}"/><Default ', 1)
        parts["[Content_Types].xml"] = ctypes.encode("utf-8")
    return rid


def _graphic(rid: str, pic_id: int, cx: int, cy: int) -> str:
    return (
        '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        f'<pic:pic><pic:nvPicPr><pic:cNvPr id="{pic_id}" name="Picture {pic_id}"/><pic:cNvPicPr/></pic:nvPicPr>'
        f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
        f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>'
    )


def anchored_picture_xml(
    rid: str, pic_id: int, x: int, y: int, cx: int, cy: int, behind: bool, relative_to: tuple[str, str] = ("page", "page")
) -> str:
    """A <w:r> with a picture placed at (x, y) EMU from `relative_to` (default: the page's top-left corner), not moving text."""
    return (
        f"<w:r><w:drawing>"
        f'<wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="{pic_id + (0 if behind else 1000)}" '
        f'behindDoc="{1 if behind else 0}" locked="{1 if behind else 0}" layoutInCell="1" allowOverlap="1">'
        '<wp:simplePos x="0" y="0"/>'
        f'<wp:positionH relativeFrom="{relative_to[0]}"><wp:posOffset>{x}</wp:posOffset></wp:positionH>'
        f'<wp:positionV relativeFrom="{relative_to[1]}"><wp:posOffset>{y}</wp:posOffset></wp:positionV>'
        f'<wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent l="0" t="0" r="0" b="0"/><wp:wrapNone/>'
        f'<wp:docPr id="{pic_id}" name="Picture {pic_id}"/><wp:cNvGraphicFramePr/>{_graphic(rid, pic_id, cx, cy)}'
        "</wp:anchor></w:drawing></w:r>"
    )


SIGNATURE_MAX_EMU = (1_620_000, 324_000)  # 4.5 cm x 0.9 cm, floating over a table cell


def _fit_emu(png: bytes, max_cx: int, max_cy: int) -> tuple[int, int]:
    with Image.open(io.BytesIO(png)) as img:
        w, h = img.size
    scale = min(max_cx / w, max_cy / h)
    return round(w * scale), round(h * scale)


def insert_signatures(docx_bytes: bytes, mapping: list[dict], signatures: dict[str, bytes]) -> bytes:
    """Put each signature PNG as an inline picture into its mapped table cell (dynamic Word MCP mapping)."""
    cells = {m["key"]: m for m in mapping if m["key"] in signatures and "table_index" in m}
    if not cells:
        return docx_bytes
    with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zin:
        parts = {info.filename: zin.read(info.filename) for info in zin.infolist()}
    root, ns_pairs, root_attrs = parse_docx_xml(parts["word/document.xml"])
    tables = list(root.iter(f"{W}tbl"))
    pic_id = 9000
    for key, spec in cells.items():
        try:
            tr = tables[spec["table_index"]].findall(f"{W}tr")[spec["row_index"]]
            tc = tr.findall(f"{W}tc")[spec["col_index"]]
        except IndexError:
            continue
        para = tc.find(f"{W}p")
        if para is None:
            para = ET.SubElement(tc, f"{W}p")
        pic_id += 1
        cx, cy = _fit_emu(signatures[key], *SIGNATURE_MAX_EMU)
        # Float over the cell, centred on the row: an inline picture makes short rows taller and can push
        # the rest of an official form onto another page.
        tr_h = tr.find(f"{W}trPr/{W}trHeight")
        row_cy = int(tr_h.get(f"{W}val", "0")) * EMU_PER_TWIP if tr_h is not None else cy
        rid = add_image(parts, signatures[key], "png")
        run = anchored_picture_xml(rid, pic_id, 0, (row_cy - cy) // 2, cx, cy, False, ("column", "paragraph"))
        para.append(ET.fromstring(run.replace("<w:r>", f'<w:r xmlns:w="{W[1:-1]}" {DRAWING_NS}>', 1)))
    ns_pairs = [*ns_pairs, *DRAWING_PREFIXES]
    parts["word/document.xml"] = serialize_docx_xml(root, ns_pairs, root_attrs)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for name, data in parts.items():
            zout.writestr(name, data)
    return out.getvalue()
