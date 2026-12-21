"""Fill-in sheets: re-typed .docx forms that the Word MCP inspector can fill."""

import src.form_fillsheet as fs
from src.word_mcp import build_dynamic_docx_schema_and_mapping

SPEC = {
    "is_fillable_form": True,
    "looks_filled_in": False,
    "title": "Permohonan Cuti Gantian",
    "sections": [
        {"title": "A. BUTIR PERMOHONAN", "fields": [
            {"label": "Nama Pemohon", "type": "text"},
            {"label": "No. Kakitangan", "type": "text"},
            {"label": "Tarikh", "type": "date"},
        ]},
        {"title": "B. KELULUSAN", "fields": [
            {"label": "Keputusan", "type": "choice", "options": ["Diluluskan", "Tidak diluluskan"]},
            {"label": "Tarikh", "type": "date"},
        ]},
    ],
}


def test_fillsheet_typed_fields_are_detected_and_tick_boxes_are_not(tmp_path):
    out = tmp_path / "f.docx"
    out.write_bytes(fs.build_fillsheet_docx(SPEC, "Borang Cuti Gantian.pdf"))
    sections, mapping = build_dynamic_docx_schema_and_mapping(str(out))
    labels = [f["label"] for s in sections for f in s["fields"]]
    assert labels == ["Nama Pemohon", "No. Kakitangan", "Tarikh", "Tarikh"]
    assert len(mapping) == 4


def test_generate_fillsheet_skips_filled_in_and_non_forms(monkeypatch, tmp_path):
    monkeypatch.setattr(fs, "extract_form_text", lambda path: "Nama: Ali bin Abu  No. K/P: 900101-02-1234")
    out = tmp_path / "copy.fillsheet.docx"
    for spec, outcome in (({**SPEC, "looks_filled_in": True}, "looks_filled_in"), ({**SPEC, "is_fillable_form": False}, "not_a_form"), (None, "failed")):
        monkeypatch.setattr(fs, "read_form_fields", lambda text, title, provider=None, s=spec: s)
        assert fs.generate_fillsheet("x.pdf", str(out)) == (outcome, 0)
        assert not out.exists()

    monkeypatch.setattr(fs, "read_form_fields", lambda text, title, provider=None: SPEC)
    assert fs.generate_fillsheet("x.pdf", str(out)) == ("kept", 4)
    assert out.exists()


def test_curated_match_without_official_docx_fills_from_its_copy(tmp_path):
    """A form matching a curated checklist (e.g. HEA Minor) but backed by a fill-in sheet is fillable."""
    from src.form_generator import get_form_template_schema

    rel = "copy.png.fillsheet.docx"
    (tmp_path / rel).write_bytes(fs.build_fillsheet_docx(SPEC, "minor.png"))
    meta = {"doc_id": "CFORM-UNI-005", "title": "HEA Borang Pendaftaran Minor", "file_path": rel,
            "converted_from": "PNG", "converted_kind": "fillsheet"}
    schema = get_form_template_schema(meta, None, str(tmp_path))
    assert schema["is_curated"] is True
    assert schema["fillable"] is True and schema["fill_mode"] == "dynamic_mcp"
    assert schema["converted_kind"] == "fillsheet"
    assert [f["label"] for s in schema["sections"] for f in s["fields"]] == ["Nama Pemohon", "No. Kakitangan", "Tarikh", "Tarikh"]


def test_fillsheet_ignores_malformed_llm_sections_and_fields(tmp_path):
    """LLM output with strings where objects belong is skipped, not a crash for the whole pipeline step."""
    spec = {**SPEC, "sections": ["junk", {"title": "A", "fields": ["oops", None, {"label": "Nama", "type": "text"}]}]}
    out = tmp_path / "f.docx"
    out.write_bytes(fs.build_fillsheet_docx(spec, "x.pdf"))
    sections, _mapping = build_dynamic_docx_schema_and_mapping(str(out))
    assert [f["label"] for s in sections for f in s["fields"]] == ["Nama"]


def test_one_broken_form_does_not_stop_the_rest(monkeypatch, tmp_path):
    """A corrupt file is counted as failed, left out of skipped.json, and later forms still get processed."""
    import scripts.convert_forms_to_docx as conv

    saved = {}
    monkeypatch.setattr(conv, "load_skipped", lambda: {})
    monkeypatch.setattr(conv, "save_skipped", lambda s: saved.update(s))
    monkeypatch.setattr(conv, "form_rows_to_convert", lambda force, skipped, redo: ["a.pdf", "b.pdf"])
    monkeypatch.setattr(conv, "has_copy", lambda rel, redo=False: False)
    monkeypatch.setattr(conv, "_abs", lambda rel: str(tmp_path / rel))
    monkeypatch.setattr(conv, "overlay_pages_rel", lambda rel: rel)
    (tmp_path / "a.pdf").write_bytes(b"x")
    (tmp_path / "b.pdf").write_bytes(b"x")

    def overlay(abs_pages, pages_rel, out_json, name):
        if name == "a.pdf":
            raise OSError("pdftoppm: corrupt file")
        return "kept", 5

    monkeypatch.setattr(conv, "generate_overlay", overlay)
    counts = conv.make_forms_fillable(use_word=False)
    assert counts == {"failed": 1, "overlay": 1}
    assert "a.pdf" not in saved
