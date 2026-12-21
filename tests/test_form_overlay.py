"""Original-layout overlays: page picture behind the text, answers in positioned frames, e-signatures."""

import base64
import io
import json
import zipfile

import pytest
from PIL import Image

import src.form_overlay as fo
from src.docx_images import insert_signatures
from src.form_fillsheet import build_fillsheet_docx
from src.word_mcp import build_dynamic_docx_schema_and_mapping

FIELDS = [
    {"key": "f01_nama", "label": "Nama", "type": "text", "section": "A. Butir", "page": 1, "box": [0.3, 0.2, 0.9, 0.24]},
    {"key": "f02_tarikh", "label": "Tarikh", "type": "date", "section": "A. Butir", "page": 1, "box": [0.3, 0.3, 0.6, 0.34]},
    {"key": "f03_tandatangan", "label": "Tandatangan", "type": "signature", "section": "B", "page": 2, "box": [0.5, 0.7, 0.9, 0.78]},
]


def _png_bytes(size=(200, 80), color="white", mark=True) -> bytes:
    img = Image.new("RGB", size, color)
    if mark:
        for x in range(20, 180):
            img.putpixel((x, 40), (0, 0, 120))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def _data_url(data: bytes, mime="image/png") -> str:
    return f"data:{mime};base64," + base64.b64encode(data).decode()


def test_overlay_docx_has_page_pictures_frames_and_signature():
    pages = [Image.new("RGB", (620, 877), "white"), Image.new("RGB", (620, 877), "white")]
    sig = fo.load_signature(_data_url(_png_bytes()))
    data = fo.build_overlay_docx(pages, FIELDS, {"f01_nama": "Siti & Ali", "f02_tarikh": ""}, {"f03_tandatangan": sig})

    z = zipfile.ZipFile(io.BytesIO(data))
    media = [n for n in z.namelist() if n.startswith("word/media/")]
    assert sum(n.endswith(".jpeg") for n in media) == 2 and sum(n.endswith(".png") for n in media) == 1
    doc = z.read("word/document.xml").decode()
    assert "Siti &amp; Ali" in doc
    # Nama box starts 30% across an A4-wide page; empty Tarikh gets no frame.
    assert doc.count("<w:framePr") == 1 and 'w:x="3572"' in doc
    assert doc.count('behindDoc="1"') == 2 and doc.count('behindDoc="0"') == 1
    assert doc.count("<w:sectPr>") == 2
    assert 'Extension="jpeg"' in z.read("[Content_Types].xml").decode()


def test_load_signature_validates_and_clears_white_background():
    out = Image.open(io.BytesIO(fo.load_signature(_data_url(_png_bytes()))))
    assert out.mode == "RGBA"
    assert out.size[1] < 10  # cropped to the ink line
    with pytest.raises(ValueError):
        fo.load_signature("data:image/gif;base64,R0lGODlh")
    with pytest.raises(ValueError):
        fo.load_signature(_data_url(b"not an image"))
    with pytest.raises(ValueError):
        fo.load_signature(_data_url(b"\x89PNG" + b"0" * (fo.SIGNATURE_MAX_BYTES + 1)))
    with pytest.raises(ValueError):
        fo.load_signature(_data_url(_png_bytes(mark=False)))
    with pytest.raises(ValueError):
        fo.load_signature(_data_url(_png_bytes(size=(2100, 50))))


def test_box_from_2d_accepts_nested_and_lifts_thin_line_boxes():
    assert fo._box_from_2d([[200, 100, 210, 500]], "text") == [0.1, 0.194, 0.5, 0.21]
    assert fo._box_from_2d([600, 100, 602, 400], "signature") == [0.1, 0.572, 0.4, 0.602]
    assert fo._box_from_2d([1, 2, 3], "text") is None
    assert fo._box_from_2d(["a", 1, 2, 3], "text") is None
    # Answer box drawn over a two-line label moves right of it; with no room it moves below it.
    assert fo._box_from_2d([100, 80, 160, 950], "text", [100, 80, 150, 350]) == [0.355, 0.1, 0.95, 0.15]
    # Box drawn on the next row (over a neighbour's label) goes back beside its own label.
    neighbour = fo._parse_2d([212, 89, 243, 342])
    assert fo._box_from_2d([212, 82, 237, 936], "text", [177, 88, 209, 277], [neighbour]) == [0.282, 0.177, 0.936, 0.209]
    assert fo._box_from_2d([100, 80, 160, 400], "text", [100, 80, 120, 350]) == [0.08, 0.125, 0.4, 0.16]
    assert fo._box_from_2d([100, 500, 120, 900], "text", [100, 80, 120, 350]) == [0.5, 0.1, 0.9, 0.12]


def test_read_overlay_fields_merges_pages_and_drops_unusable_boxes():
    class FakeProvider:
        def __init__(self):
            self.calls = 0

        def complete_json(self, system_prompt, user_content, images=None):
            self.calls += 1
            assert images and images[0].startswith(b"\x89PNG")
            return {"is_fillable_form": True, "looks_filled_in": False, "title": "Borang X" if self.calls == 1 else "",
                    "fields": [{"label": f"Nama {self.calls}", "type": "text", "box_2d": [100, 300, 120, 900]},
                               {"label": "Bad", "type": "text", "box_2d": None}]}

    spec = fo.read_overlay_fields([Image.new("RGB", (60, 80)), Image.new("RGB", (60, 80))], "x.pdf", FakeProvider())
    assert spec["title"] == "Borang X" and spec["is_fillable_form"] is True
    assert [(f["key"], f["page"]) for f in spec["fields"]] == [("f01_nama_1", 1), ("f02_nama_2", 2)]


def test_overlay_schema_and_preview_flag_signatures(tmp_path):
    from src.form_generator import form_signature_keys, get_form_template_schema

    rel = "circular_forms/.word_converted/x.png.overlay.json"
    (tmp_path / rel).parent.mkdir(parents=True)
    (tmp_path / rel).write_text(json.dumps({"title": "Borang X", "pages_from": "circular_forms/x.png", "fields": FIELDS}))
    meta = {"doc_id": "FORM-T-9", "title": "Borang X", "file_path": rel, "converted_from": "PNG", "converted_kind": "overlay"}
    schema = get_form_template_schema(meta, None, str(tmp_path))
    assert schema["fillable"] is True and schema["fill_mode"] == "overlay"
    assert [s["title"] for s in schema["sections"]] == ["A. Butir", "B"]
    assert schema["sections"][1]["fields"][0]["signature"] is True
    assert form_signature_keys("FORM-T-9", str(tmp_path / rel)) == {"f03_tandatangan"}

    spec = fo.load_overlay_spec(str(tmp_path / rel))
    preview = fo.overlay_sections_preview(spec, {"f01_nama": "Siti"}, {"f03_tandatangan"})
    assert preview[0]["lines"] == ["Nama | Siti"] and preview[1]["lines"] == ["Tandatangan | e-signature attached"]


def test_insert_signatures_puts_picture_in_word_signature_cell(tmp_path):
    spec = {"title": "T", "sections": [{"title": "", "fields": [{"label": "Nama", "type": "text"}, {"label": "Tandatangan Pemohon", "type": "signature"}]}]}
    path = tmp_path / "f.docx"
    path.write_bytes(build_fillsheet_docx(spec, "t.pdf"))
    sections, mapping = build_dynamic_docx_schema_and_mapping(str(path))
    sig_fields = [f for f in sections[0]["fields"] if f.get("signature")]
    assert [f["label"] for f in sig_fields] == ["Tandatangan Pemohon"]

    out = insert_signatures(path.read_bytes(), mapping, {sig_fields[0]["key"]: fo.load_signature(_data_url(_png_bytes()))})
    z = zipfile.ZipFile(io.BytesIO(out))
    doc = z.read("word/document.xml").decode()
    # Floats over its cell so the official layout never reflows
    assert doc.count("<wp:anchor") == 1 and 'relativeFrom="column"' in doc and "r:embed=" in doc
    assert any(n.startswith("word/media/") for n in z.namelist())
    assert "image/png" in z.read("[Content_Types].xml").decode()


def test_read_overlay_fields_asks_again_when_a_page_reply_is_empty():
    replies = [None, None, {"is_fillable_form": True, "fields": []},
               {"is_fillable_form": True, "fields": [{"label": "Nama", "box_2d": [100, 300, 120, 900]}]}]

    class FlakyProvider:
        def complete_json(self, system_prompt, user_content, images=None):
            return replies.pop(0)

    page = Image.new("RGB", (60, 80))
    assert fo.read_overlay_fields([page], "x.pdf", FlakyProvider()) is None  # no answer twice
    spec = fo.read_overlay_fields([page], "x.pdf", FlakyProvider())  # empty fields, then a usable reply
    assert [f["label"] for f in spec["fields"]] == ["Nama"]


def test_overlay_uses_arial_10pt_black_and_skips_approver_fields(caplog):
    pages = [Image.new("RGB", (620, 877), "white")]
    fields = [
        {"key": "f01_nama", "label": "Nama", "type": "text", "section": "A", "page": 1, "box": [0.3, 0.2, 0.9, 0.24], "autofill": True},
        {"key": "f02_sebab", "label": "Sebab", "type": "long_text", "section": "A", "page": 1, "box": [0.3, 0.3, 0.7, 0.34], "autofill": True},
        {"key": "f03_kelulusan", "label": "Kelulusan Ketua PTJ", "type": "text", "section": "B", "page": 1, "box": [0.3, 0.6, 0.9, 0.64], "autofill": False},
    ]
    assert [f["key"] for s in fo.overlay_sections({"title": "T", "fields": fields}) for f in s["fields"]] == ["f01_nama", "f02_sebab"]
    long_reason = " ".join(["Permohonan menghadiri bengkel penilaian penyelidikan"] * 12)
    with caplog.at_level("WARNING", logger="FormOverlay"):
        data = fo.build_overlay_docx(pages, fields, {"f01_nama": "Siti", "f02_sebab": long_reason, "f03_kelulusan": "LULUS"})
    doc = zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml").decode()
    assert 'w:color w:val="000000"' in doc
    assert 'w:sz w:val="20"' in doc
    assert "LULUS" not in doc
    assert doc.count("<w:framePr") == 2
    assert any("truncated" in rec.message for rec in caplog.records)


def test_image_page_layout_picks_a4_or_letter_and_centers():
    a4_page, a4_canvas = fo._image_page_layout(Image.new("RGB", (1000, 1414), "white"))
    assert a4_page == (fo.A4_SHORT_TW, fo.A4_LONG_TW) and a4_canvas[0] <= 2
    letter_page, letter_canvas = fo._image_page_layout(Image.new("RGB", (1000, 1250), "white"))
    assert letter_page == (fo.LETTER_SHORT_TW, fo.LETTER_LONG_TW) and letter_canvas[2] <= fo.LETTER_SHORT_TW



def test_overlay_answer_with_lone_surrogate_is_cleaned_not_a_crash():
    """JSON can carry '\\ud800'; it is dropped like other characters XML cannot hold."""
    pages = [Image.new("RGB", (620, 877), "white"), Image.new("RGB", (620, 877), "white")]
    data = fo.build_overlay_docx(pages, FIELDS, {"f01_nama": "Siti\ud800 Ali"})
    doc = zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml").decode()
    assert "Siti Ali" in doc
