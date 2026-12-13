"""Unit and .docx integration tests for src/uum_experts.py and Grant Form UUM Experts schemas."""

from __future__ import annotations

import io
import os
import re
import urllib.error
import xml.etree.ElementTree as ET
import zipfile

import pytest

import src.uum_experts as uum_experts
from src.form_generator import W, fill_official_docx, get_form_template_schema
from src.uum_experts import (
    UUMExpertsError,
    clear_uum_experts_cache,
    get_uum_expert_profile,
    infer_grant_position,
    parse_expert_profile_html,
    parse_search_results_html,
    search_uum_experts,
)

SAMPLE_LIST_HTML = """
<table id="ListView1_Table1" class="table-responsive-md">
  <tr id="ListView1_ctrl0_Tr1">
    <td style="width:20%">
      <table class="table-responsive-md" style="width: 100%">
        <tr>
          <td style="width: 7%">
            <img id="ListView1_ctrl0_ctl01_img_staff" src="image_handlerSQL.ashx?nopkj=2822" />
          </td>
          <td style="width: 93%">
            <span id="ListView1_ctrl0_ctl01_lblname">Associate Prof. Dr. Muhamad Dzahir Bin Kasa</span><br />
            <span id="ListView1_ctrl0_ctl01_lblpst_pengajian">Pendidikan</span><br />
            <span id="ListView1_ctrl0_ctl01_Label2">UUM College of Arts and Sciences</span><br />
            <span id="ListView1_ctrl0_ctl01_lblemail">m.dzahir@uum.edu.my</span><br />
            <a href='researcher_info.aspx?nopkj=2822'>View More</a>
          </td>
        </tr>
      </table>
    </td>
    <td style="width:20%">
      <table class="table-responsive-md" style="width: 100%">
        <tr>
          <td style="width: 7%">
            <img id="ListView1_ctrl0_ctl03_img_staff" src="image_handler2.ashx?nopkj=2241" />
          </td>
          <td style="width: 93%">
            <span id="ListView1_ctrl0_ctl03_lblname">Associate Prof. Dr. Noor Hidayah Binti Abu</span><br />
            <span id="ListView1_ctrl0_ctl03_lblpst_pengajian">Pengurusan Teknologi dan Logistik</span><br />
            <span id="ListView1_ctrl0_ctl03_Label2">UUM College of Business</span><br />
            <span id="ListView1_ctrl0_ctl03_lblemail">dayah@uum.edu.my</span><br />
            <a href='researcher_info.aspx?nopkj=2241'>View More</a>
          </td>
        </tr>
      </table>
    </td>
  </tr>
</table>
"""

SAMPLE_INFO_HTML = """
<html><body>
  <span id="lblgelaran">Associate Prof. Dr.</span>
  <span id="lblname">Muhamad Dzahir Bin Kasa</span>
  <span id="lblschool">UUM College of Arts and Sciences</span>
  <span id="lblcurrent_dept">Pendidikan</span>
  <span id="lblemail">m.dzahir@uum.edu.my</span>
  <span id="lblphone">049287600</span>
  <table id="DataList2">
    <tr><td><span id="DataList2_ctl00_lbl_jour">Wang Jing, Prof. Madya Dr. Muhamad Dzahir Bin Kasa, (2025). The effect of professional identity | moderation model.. <i>Acta Psychologica</i>, 261(10576), 1 - 7.</span></td></tr>
    <tr><td><span id="DataList2_ctl01_lbl_jour">Jiang, Yuan, Prof. Madya Dr. Muhamad Dzahir Bin Kasa, (2024). Factors influencing teacher performance in COVID-19 pandemic. <i>International Journal of Evaluation and Research in Education</i>, 14(2), 898 - 909.</span></td></tr>
    <tr><td><span id="DataList2_ctl02_lbl_jour">Prof. Dr. Siti Noor, (2022). Teachers acceptance of mobile technology use. <i>International Journal of Evaluation</i>, 11(1), 120 - 127.</span></td></tr>
  </table>
  <table id="DataList3">
    <tr><td><span id="DataList3_ctl00_lbl_research">AI LITERACY COGNITIVE INTERACTION FRAMEWORK (2026), Leader, KPT</span></td></tr>
    <tr><td><span id="DataList3_ctl01_lbl_research">DIGITAL GOVERNANCE IN PUBLIC UNIVERSITIES (2024), Member, UNIVERSITI</span></td></tr>
    <tr><td><span id="DataList3_ctl02_lbl_research">KAJIAN KOMPETENSI MORAL DALAM MENGHADAPI LEDAKAN MAKLUMAT (2018), Leader, INDUSTRI</span></td></tr>
  </table>
</body></html>
"""

SAMPLE_PRINT_HTML = """
<html><body>
  <span id="lblname">Muhamad Dzahir Bin Kasa</span>
  <span id="lblphone">049287600</span>
  <span id="lblemail">m.dzahir@uum.edu.my</span>
  <span id="lblschool">UUM College of Arts and Sciences</span>
  <span id="lblcurrent_dept">Pendidikan</span>
  <span id="lblsubs_post"></span>

  <table id="DataList6">
    <tr><td><span id="DataList6_ctl00_lbl">Wang Jing, Prof. Madya Dr. Muhamad Dzahir Bin Kasa, (2025). The Effect Of Professional Identity | Moderation Model.. <i>Acta Psychologica</i>, 261(10576), 1 - 7.</span></td></tr>
    <tr><td><span id="DataList6_ctl01_lbl">Prof. Dr. Siti Noor, (2022). Teachers Acceptance Of Mobile Technology Use. <i>International Journal Of Evaluation</i>, 11(1), 120 - 127.</span></td></tr>
  </table>

  <table id="DataList7">
    <tr><td><span id="DataList7_ctl00_lbl">Hishamudin Mohamad, (2024). Kemahiran Pemikiran Strategik Guru Sekolah. Seminar Kebangsaan Pendidikan, (), 128 - 135.</span></td></tr>
  </table>

  <table id="DataList8">
    <tr><td><span id="DataList8_ctl00_lbl">(2023). <i>FUNGSI KEKELUARGAAN DAN KETAHANAN DIRI</i>, KUALA TERENGGANU:PENERBIT UNISZA</span></td></tr>
    <tr><td><span id="DataList8_ctl01_lbl">(2021). <i>BUDAYA ORGANISASI MODEL DAN PRAKTIK</i>, TANJONG MALIM:UPSI PRESS</span></td></tr>
  </table>

  <table id="DataList9">
    <tr><td><span id="DataList9_ctl00_lbl">Muhamad Dzahir Kasa, (2024). Moral Reasoning In Higher Education In <i>Handbook Of Malaysian Education</i>, Sintok:UUM Press</span></td></tr>
  </table>

  <table id="DataList10">
    <tr><td><span id="DataList10_ctl00_Label14">AI LITERACY COGNITIVE INTERACTION FRAMEWORK (2026), Leader, KPT</span></td></tr>
    <tr><td><span id="DataList10_ctl01_Label14">DIGITAL GOVERNANCE IN PUBLIC UNIVERSITIES (2024), Member, UNIVERSITI</span></td></tr>
    <tr><td><span id="DataList10_ctl02_Label14">KAJIAN KOMPETENSI MORAL DALAM MENGHADAPI LEDAKAN MAKLUMAT (2018), Leader, INDUSTRI</span></td></tr>
  </table>
</body></html>
"""


def _cell_text(tc: ET.Element) -> str:
    return re.sub(r"\s+", " ", "".join(t.text or "" for t in tc.iter(f"{W}t"))).strip()


def test_parse_search_results_html_multi_column_listview():
    cards = parse_search_results_html(SAMPLE_LIST_HTML)
    assert len(cards) == 2
    assert cards[0] == {
        "staff_id": "2822",
        "name": "Associate Prof. Dr. Muhamad Dzahir Bin Kasa",
        "department": "Pendidikan",
        "college": "UUM College of Arts and Sciences",
        "school": "Pendidikan, UUM College of Arts and Sciences",
        "email": "m.dzahir@uum.edu.my",
    }
    assert cards[1]["staff_id"] == "2241"
    assert cards[1]["name"] == "Associate Prof. Dr. Noor Hidayah Binti Abu"
    assert cards[1]["email"] == "dayah@uum.edu.my"


def test_infer_grant_position_variants():
    assert infer_grant_position("Associate Prof. Dr.", "") == "Associate Professor / Prof. Madya"
    assert infer_grant_position("Prof. Madya Dr.", "") == "Associate Professor / Prof. Madya"
    assert infer_grant_position("Prof. Dr.", "") == "Professor / Profesor"
    assert infer_grant_position("", "Dr. Ali Ahmad", "DS52 Pensyarah Kanan") == "Senior Lecturer / Pensyarah Kanan"
    assert infer_grant_position("Dr.", "Siti Aminah") == "Lecturer / Pensyarah"


def test_search_uum_experts_numeric_staff_id_and_caching(monkeypatch):
    clear_uum_experts_cache()
    calls: list[str] = []

    def fake_fetch(path: str, timeout: float = 10.0) -> str:
        calls.append(path)
        return SAMPLE_INFO_HTML

    monkeypatch.setattr(uum_experts, "_fetch_expert_html", fake_fetch)

    res1 = search_uum_experts("2822")
    res2 = search_uum_experts("2822")
    assert len(calls) == 1
    assert calls[0] == "/researcher_info.aspx?nopkj=2822"
    assert res1 == res2
    assert res1[0]["staff_id"] == "2822"
    assert res1[0]["name"] == "Associate Prof. Dr. Muhamad Dzahir Bin Kasa"

    with pytest.raises(ValueError):
        search_uum_experts("a")


def test_profile_strict_3yr_vs_all_years_and_zero_fabrication(monkeypatch):
    clear_uum_experts_cache()
    monkeypatch.setattr(uum_experts, "_fetch_expert_html", lambda path, timeout=15.0: SAMPLE_INFO_HTML)

    prof_3yr = get_uum_expert_profile("2822", years_window=3, current_year=2026)
    assert prof_3yr["staff_id"] == "2822"
    assert prof_3yr["name"] == "Associate Prof. Dr. Muhamad Dzahir Bin Kasa"
    assert prof_3yr["position"] == "Associate Professor / Prof. Madya"
    assert prof_3yr["school"] == "Pendidikan, UUM College of Arts and Sciences"
    assert prof_3yr["office_phone"] == "049287600"
    assert prof_3yr["email"] == "m.dzahir@uum.edu.my"

    # Strict 3-year window (2023..2026): excludes 2018 grant and 2022 journal
    assert len(prof_3yr["research_projects"]) == 2
    assert prof_3yr["total_projects_all_years"] == 3
    assert prof_3yr["research_projects"][0] == {
        "title": "AI LITERACY COGNITIVE INTERACTION FRAMEWORK",
        "grant_name": "KPT",
        "role": "Ketua",
        "start_year": "2026",
        "end_year": "",
        "status": "",
    }
    assert prof_3yr["research_projects"][1]["role"] == "Ahli"
    assert prof_3yr["research_projects"][1]["grant_name"] == "Universiti"

    assert len(prof_3yr["publications"]) == 2
    assert prof_3yr["total_publications_all_years"] == 3
    pub_titles = [p["title"] for p in prof_3yr["publications"]]
    # Pipe inside title sanitized to '/' and original casing ('COVID-19') preserved
    assert "The effect of professional identity / moderation model" in pub_titles
    assert "Factors influencing teacher performance in COVID-19 pandemic" in pub_titles

    # years_window=0 includes older UUM Experts records
    prof_all = get_uum_expert_profile("2822", years_window=0, current_year=2026)
    assert len(prof_all["research_projects"]) == 3
    assert len(prof_all["publications"]) == 3

    # Also verify print_html parser supports categorized Books, Chapters, and Proceedings
    prof_cv = parse_expert_profile_html("2822", SAMPLE_INFO_HTML, SAMPLE_PRINT_HTML, years_window=3, current_year=2026)
    cv_pub_titles = [p["title"] for p in prof_cv["publications"]]
    assert "FUNGSI KEKELUARGAAN DAN KETAHANAN DIRI" in cv_pub_titles
    assert "Moral Reasoning In Higher Education" in cv_pub_titles
    assert "Kemahiran Pemikiran Strategik Guru Sekolah" in cv_pub_titles


def test_network_error_raises_uum_experts_error(monkeypatch):
    clear_uum_experts_cache()

    def broken_urlopen(*args, **kwargs):
        raise urllib.error.URLError("DNS lookup failed")

    monkeypatch.setattr(urllib.request, "urlopen", broken_urlopen)
    with pytest.raises(UUMExpertsError):
        search_uum_experts("Dzahir")


def test_curated_schemas_expose_uum_experts_metadata():
    gu = get_form_template_schema(
        {
            "doc_id": "FORM-RMC-073",
            "title": "Borang Permohonan Geran Universiti",
            "file_path": "circular_forms/RMC/01_Circulars/Borang Permohonan Geran Universiti.docx",
            "file_format": "DOCX",
        }
    )
    sec_b_fields = {f["key"]: f for f in gu["sections"][0]["fields"]}
    sec_c_fields = {f["key"]: f for f in gu["sections"][1]["fields"]}
    sec_d = gu["sections"][2]

    assert sec_b_fields["leader_name"]["expert_lookup"] == "grant_leader"
    assert "staff_id_lookup" not in sec_b_fields["staff_id"]
    assert sec_c_fields["co_researchers_rows"]["widget"] == "co_researchers_picker"
    assert sec_c_fields["co_researchers_rows"]["max_rows"] == 5
    assert sec_d["expert_track_record"] is True

    rmc008 = get_form_template_schema(
        {
            "doc_id": "FORM-RMC-060",
            "title": "RMC 008",
            "file_path": "circular_forms/RMC/01_Forms/RMC_008_Borang_Permohonan_RA_GRA_01122022.docx",
            "file_format": "DOCX",
        }
    )
    rmc008_fields = {f["key"]: f for f in rmc008["sections"][0]["fields"]}
    assert rmc008_fields["pi_name"]["expert_lookup"] == "rmc008_pi"
    assert "staff_id_lookup" not in rmc008_fields["staff_id"]

    rmc001 = get_form_template_schema(
        {
            "doc_id": "FORM-RMC-069",
            "title": "RMC 001",
            "file_path": "circular_forms/RMC/01_Forms/Borang_Pendaftaran_Projek_Penyelidikan_dalam_RaIIS__2_2_2026.docx",
            "file_format": "DOCX",
        }
    )
    rmc001_fields = {f["key"]: f for f in rmc001["sections"][0]["fields"]}
    assert rmc001_fields["pi_name"]["expert_lookup"] == "rmc001_pi"
    assert "staff_id_lookup" not in rmc001_fields["staff_id"]


def test_profile_fetches_print_view_and_supports_short_numeric_staff_id(monkeypatch):
    clear_uum_experts_cache()
    fetched: list[str] = []

    def fake_fetch(path: str, timeout: float = 15.0) -> str:
        fetched.append(path)
        if "researcher_print.aspx" in path:
            return SAMPLE_PRINT_HTML
        return SAMPLE_INFO_HTML

    monkeypatch.setattr(uum_experts, "_fetch_expert_html", fake_fetch)

    # Single-digit numeric Staff ID allowed in search
    short_hits = search_uum_experts("7")
    assert len(short_hits) == 1
    assert short_hits[0]["staff_id"] == "7"

    # Full profile fetches both info and print pages for categorized books/chapters/proceedings
    prof = get_uum_expert_profile("2822", years_window=3, current_year=2026)
    assert "/researcher_info.aspx?nopkj=2822" in fetched
    assert "/researcher_print.aspx?nopkj=2822" in fetched
    pub_titles = [p["title"] for p in prof["publications"]]
    assert "FUNGSI KEKELUARGAAN DAN KETAHANAN DIRI" in pub_titles

    # Graceful fallback when print page fails
    clear_uum_experts_cache()

    def info_only_fetch(path: str, timeout: float = 15.0) -> str:
        if "researcher_print.aspx" in path:
            raise UUMExpertsError("print timeout")
        return SAMPLE_INFO_HTML

    monkeypatch.setattr(uum_experts, "_fetch_expert_html", info_only_fetch)
    fallback_prof = get_uum_expert_profile("2822", years_window=3, current_year=2026)
    assert fallback_prof["name"] == "Associate Prof. Dr. Muhamad Dzahir Bin Kasa"
    assert len(fallback_prof["publications"]) == 2


def test_uum_experts_end_to_end_grant_docx_fill(monkeypatch):
    clear_uum_experts_cache()
    monkeypatch.setattr(
        uum_experts,
        "_fetch_expert_html",
        lambda path, timeout=15.0: SAMPLE_INFO_HTML,
    )
    prof = get_uum_expert_profile("2822", years_window=3, current_year=2026)

    grant_docx = "circular_forms/RMC/01_Circulars/Borang Permohonan Geran Universiti.docx"
    assert os.path.isfile(grant_docx)

    values = dict(prof["form_values"])
    values["project_title"] = "Automated UUM Experts Grant Form Integration"
    values["co_researchers_rows"] = (
        "Associate Prof. Dr. Noor Hidayah Binti Abu | 2241 | Yes\n"
        "Prof. Dr. Ram Al Jaffri Bin Saad | 2242 | No"
    )

    filled_bytes, report = fill_official_docx(grant_docx, "FORM-RMC-073", values)
    assert report["skipped"] == []

    with zipfile.ZipFile(io.BytesIO(filled_bytes), "r") as zf:
        xml_bytes = zf.read("word/document.xml")
        xml_str = xml_bytes.decode("utf-8")
        assert not re.search(r"\bns\d+:", xml_str)

    root = ET.fromstring(xml_bytes)
    all_rows_cells = [
        [_cell_text(tc) for tc in tr.findall(f"{W}tc")]
        for tbl in root.iter(f"{W}tbl")
        for tr in tbl.findall(f"{W}tr")
    ]
    flat_text = " ".join(" ".join(r) for r in all_rows_cells)

    # Section B: Project Leader Name & Staff ID from UUM Experts
    assert "Associate Prof. Dr. Muhamad Dzahir Bin Kasa" in flat_text
    assert "2822" in flat_text

    # Section C(vi): Co-researcher Name, Staff ID, and single Next Appointed Leader tick
    assert any("Associate Prof. Dr. Noor Hidayah Binti Abu" in r and "2241" in r and "√" in r for r in all_rows_cells)
    assert any("Prof. Dr. Ram Al Jaffri Bin Saad" in r and "2242" in r and "√" not in r for r in all_rows_cells)

    # Section D(i) & D(ii): Grants & Publications from UUM Experts
    assert any("AI LITERACY COGNITIVE INTERACTION FRAMEWORK" in r and "KPT" in r and "Ketua" in r for r in all_rows_cells)
    assert any(
        "Factors influencing teacher performance in COVID-19 pandemic" in r
        and "International Journal of Evaluation and Research in Education" in r
        and "2024" in r
        for r in all_rows_cells
    )


def test_ssl_context_enforces_strict_verification_with_intermediate_ca():
    import ssl

    assert os.path.isfile(uum_experts._INTERMEDIATE_CA_PATH)
    ctx = uum_experts._build_ssl_context()
    assert ctx.verify_mode == ssl.CERT_REQUIRED
    assert ctx.check_hostname is True


def test_staff_id_prefix_title_stripping_email_and_identity_resolution(monkeypatch):
    clear_uum_experts_cache()
    assert uum_experts.extract_staff_id_token("5698") == "5698"
    assert uum_experts.extract_staff_id_token("Staff ID: 5698") == "5698"
    assert uum_experts.extract_staff_id_token("No.Per. 2822") == "2822"
    assert uum_experts.extract_staff_id_token("#1442") == "1442"
    assert uum_experts.extract_staff_id_token("Azizi") == ""

    assert uum_experts.strip_academic_titles("Associate Prof. Dr. Muhamad Dzahir Bin Kasa") == "Muhamad Dzahir Bin Kasa"
    assert uum_experts.strip_academic_titles("Prof. Madya Ts. Dr. Muhammad Syafiq") == "Muhammad Syafiq"

    seen_paths: list[str] = []

    def fake_fetch(path: str, timeout: float = 15.0) -> str:
        seen_paths.append(path)
        if "nopkj=2822" in path:
            return SAMPLE_PRINT_HTML if "researcher_print.aspx" in path else SAMPLE_INFO_HTML
        return SAMPLE_LIST_HTML

    monkeypatch.setattr(uum_experts, "_fetch_expert_html", fake_fetch)

    # Prefixed Staff ID routes directly to researcher_info.aspx?nopkj=2822
    by_prefix = search_uum_experts("Staff ID: 2822")
    assert len(by_prefix) == 1 and by_prefix[0]["staff_id"] == "2822"

    # Academic title stripped before hitting list_researcher.aspx
    by_titled_name = search_uum_experts("Associate Prof. Dr. Muhamad Dzahir")
    assert len(by_titled_name) == 2
    assert any("kod=Muhamad%20Dzahir" in p for p in seen_paths)

    # Exact @uum.edu.my email resolves unambiguously to Staff ID 2822
    prof_email = uum_experts.resolve_uum_expert_identity(email="m.dzahir@uum.edu.my", current_year=2026)
    assert prof_email is not None and prof_email["staff_id"] == "2822"

    # Ambiguous partial name matching 2 researchers returns None (never guesses)
    assert uum_experts.resolve_uum_expert_identity(name="Muhamad Dzahir", current_year=2026) is None




# Markup served by experts.uum.edu.my since late 2026: <div class="rc-card"> instead of <td> tables.
SAMPLE_LIST_HTML_RC_CARD = """
<div class="rc-grid">
  <div class="rc-card">
    <a class="rc-photo" href='researcher_info.aspx?nopkj=3264' aria-hidden="true" tabindex="-1">
      <img id="ListView1_ctrl0_img_staff" class="rc-img" alt="" src="image_handlerSQL.ashx?nopkj=3264" />
    </a>
    <div class="rc-body">
      <span id="ListView1_ctrl0_lblname" class="rc-name">Associate Prof. Dr. Nurakmal binti Ahmad Mustaffa</span>
      <span id="ListView1_ctrl0_lblpst_pengajian" class="rc-dept">Othman Yeop Abdullah Graduate School of Business</span>
      <span class="rc-line"><span id="ListView1_ctrl0_Label2">Othman Yeop Abdullah Graduate School of Business</span></span>
      <span class="rc-line"><span id="ListView1_ctrl0_lblemail" class="rc-email">nurakmal@uum.edu.my</span></span>
    </div>
  </div>
  <div class="rc-card">
    <a class="rc-photo" href='researcher_info.aspx?nopkj=860'><img id="ListView1_ctrl1_img_staff" src="image_handlerSQL.ashx?nopkj=860" /></a>
    <div class="rc-body">
      <span id="ListView1_ctrl1_lblname" class="rc-name">  Zalinah Bt Ahmad</span>
      <span id="ListView1_ctrl1_lblpst_pengajian" class="rc-dept">Kerajaan</span>
      <span id="ListView1_ctrl1_Label2">UUM College of Law, Government and International Studies</span>
      <span id="ListView1_ctrl1_lblemail" class="rc-email">zalinah@uum.edu.my</span>
    </div>
  </div>
</div>
"""


def test_parse_search_results_html_rc_card_layout():
    cards = parse_search_results_html(SAMPLE_LIST_HTML_RC_CARD)
    assert [c["staff_id"] for c in cards] == ["3264", "860"]
    assert cards[0]["name"] == "Associate Prof. Dr. Nurakmal binti Ahmad Mustaffa"
    assert cards[0]["school"] == "Othman Yeop Abdullah Graduate School of Business"
    assert cards[1] == {
        "staff_id": "860",
        "name": "Zalinah Bt Ahmad",
        "department": "Kerajaan",
        "college": "UUM College of Law, Government and International Studies",
        "school": "Kerajaan, UUM College of Law, Government and International Studies",
        "email": "zalinah@uum.edu.my",
    }
