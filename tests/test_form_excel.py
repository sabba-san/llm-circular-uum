"""Native original-layout Excel (.xlsx) form filling: values, merges, checkboxes, signatures, and shape preservation."""

import base64
import io
import os

import openpyxl
from PIL import Image

from src.form_excel import count_workbook_drawings, excel_sections, fill_excel_form, load_cellmap_spec, verify_openpyxl_preserves_shapes
from src.form_overlay import load_signature


def _sig_png_bytes() -> bytes:
    img = Image.new("RGB", (180, 60), "white")
    for x in range(20, 160):
        img.putpixel((x, 30), (0, 0, 0))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    url = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    return load_signature(url)


def test_form_ben_032_excel_pilot_preserves_merges_styles_drawings_and_skips_approvers():
    root = os.getcwd()
    src_xlsx = os.path.join(root, "circular_forms/Bedahari/02_forms/borang-permohonan-capaian-sistem-kewangan-8-5-2025-7.xlsx")
    map_json = os.path.join(
        root,
        "circular_forms/.word_converted/Bedahari/02_forms/borang-permohonan-capaian-sistem-kewangan-8-5-2025-7.xlsx.cellmap.json",
    )

    ok, reason = verify_openpyxl_preserves_shapes(src_xlsx)
    assert ok is True and reason == "ok"

    src_wb = openpyxl.load_workbook(src_xlsx)
    src_ws = src_wb["BORANG AKSES"]
    src_merges = {str(r) for r in src_ws.merged_cells.ranges}
    src_b4_border = src_ws["D4"].border.bottom.style
    src_counts = count_workbook_drawings(src_xlsx)
    assert src_counts["media"] >= 1

    spec = load_cellmap_spec(map_json)
    sec_keys = [f["key"] for s in excel_sections(spec) for f in s["fields"]]
    assert "f23_bendahari_peranan_fims" not in sec_keys
    assert "f24_ketua_ptj_tandatangan" not in sec_keys

    values = {
        "f01_nama_pegawai": "Dr. Muhammad Syafiq bin Mohd Pozi",
        "f02_no_pekerja": "5698",
        "f03_nama_ptj": "Pusat Pengajian Pengkomputeran (SOC)",
        "f04_permohonan_baru": "✓",
        "f08_tambah_1_nama_ptj": "SOC",
        "f09_tambah_1_kod_ptj": "210",
        "f10_tambah_1_kod_cost_centre": "CC2101",
        "f11_tambah_1_hak_capaian": "PTJ CHECKER",
        "f12_tambah_1_no_staf": "5698",
        "f13_tambah_1_nama": "Dr. Muhammad Syafiq bin Mohd Pozi",
        "f14_tambah_1_tarikh_kuatkuasa": "01/01/2027",
        "f22_justifikasi": "Lantikan penyelaras kewangan geran penyelidikan SOC.",
        # Approver cells passed maliciously must stay untouched
        "f23_bendahari_peranan_fims": "SHOULD_NOT_WRITE",
        "f25_ketua_ptj_tarikh": "15/12/2026",
    }
    filled_bytes = fill_excel_form(map_json, root, values, {"f24_ketua_ptj_tandatangan": _sig_png_bytes()})

    out_counts = count_workbook_drawings(filled_bytes)
    assert out_counts["media"] == src_counts["media"]
    assert out_counts["drawings"] == src_counts["drawings"]

    out_wb = openpyxl.load_workbook(io.BytesIO(filled_bytes))
    out_ws = out_wb["BORANG AKSES"]
    assert {str(r) for r in out_ws.merged_cells.ranges} == src_merges
    assert out_ws["D4"].border.bottom.style == src_b4_border
    assert out_ws["D4"].value == "Dr. Muhammad Syafiq bin Mohd Pozi"
    assert out_ws["K4"].value == "5698"
    assert out_ws["D5"].value == "Pusat Pengajian Pengkomputeran (SOC)"
    assert out_ws["E6"].value == "✓"
    assert out_ws["E7"].value is None
    assert out_ws["B14"].value == "SOC"
    assert out_ws["E14"].value == "CC2101"
    assert out_ws["I14"].value == "Dr. Muhammad Syafiq bin Mohd Pozi"
    assert out_ws["B29"].value == "Lantikan penyelaras kewangan geran penyelidikan SOC."
    # Approver / Bendahari cells remain empty
    assert out_ws["L14"].value is None
    assert out_ws["D35"].value is None


def test_excel_applicant_signature_scales_and_embeds_into_sheet(tmp_path):
    wb_path = tmp_path / "form.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    ws.merge_cells("C5:E6")
    wb.save(wb_path)

    map_path = tmp_path / "form.xlsx.cellmap.json"
    map_path.write_text(
        '{"_meta": {"workbook": "form.xlsx"}, '
        '"f01_nama": {"sheet": "Sheet1", "cell": "D5", "type": "text", "autofill": true}, '
        '"f02_tt": {"sheet": "Sheet1", "cell": "C8:E9", "type": "signature", "autofill": true}}'
    )
    out = fill_excel_form(str(map_path), str(tmp_path), {"f01_nama": "Siti"}, {"f02_tt": _sig_png_bytes()})
    counts = count_workbook_drawings(out)
    assert counts["media"] == 1
    loaded = openpyxl.load_workbook(io.BytesIO(out))
    assert loaded["Sheet1"]["C5"].value == "Siti"


def test_excel_answers_starting_with_equals_stay_text():
    """A typed '=...' answer must not become a live formula in the workbook sent to the office."""
    root = os.getcwd()
    map_json = os.path.join(
        root,
        "circular_forms/.word_converted/Bedahari/02_forms/borang-permohonan-capaian-sistem-kewangan-8-5-2025-7.xlsx.cellmap.json",
    )
    out = fill_excel_form(map_json, root, {"f22_justifikasi": '=HYPERLINK("http://x","y")'}, {})
    ws = openpyxl.load_workbook(io.BytesIO(out))["BORANG AKSES"]
    cells = [c for row in ws.iter_rows() for c in row if c.value == '=HYPERLINK("http://x","y")']
    assert cells and all(c.data_type == "s" for c in cells)
