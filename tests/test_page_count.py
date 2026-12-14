"""Filled official forms must render to the same page count as their blank templates.

For RMC-APP-GU only the official form pages count, not the Appendix A that follows them.
Rendering needs a real Word layout engine, so this is opt-in (UUM_RENDER_TESTS=1, or
`./scripts/verify --render`). It uses LibreOffice when installed, otherwise Microsoft Word
through PowerShell when running under WSL with Word on the Windows side.
"""

import json
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import uuid

import pytest

from src.form_generator import fill_official_docx

pytestmark = pytest.mark.skipif(
    os.environ.get("UUM_RENDER_TESTS") != "1",
    reason="page-count rendering is opt-in: set UUM_RENDER_TESTS=1 or run ./scripts/verify --render",
)

FORMS = {
    "FORM-RMC-073": ("01_RMC-APP-GU.md", "circular_forms/RMC/01_Circulars/Borang Permohonan Geran Universiti.docx"),
    "FORM-RMC-069": ("02_RMC-001.md", "circular_forms/RMC/01_Forms/Borang_Pendaftaran_Projek_Penyelidikan_dalam_RaIIS__2_2_2026.docx"),
    "FORM-RMC-060": ("03_RMC-008.md", "circular_forms/RMC/01_Forms/RMC_008_Borang_Permohonan_RA_GRA_01122022.docx"),
    "FORM-BEN-036": ("04_BEN-EFT-IND.md", "circular_forms/RMC/01_Forms/brgmaklumatakaun individu.docx"),
}
VARIATIONS = sorted(p.name for p in pathlib.Path("test").glob("variation_*"))

WORD_BATCH_PS1 = r"""
param([string]$Dir)
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
  Get-ChildItem -Path $Dir -Filter *.docx | ForEach-Object {
    $doc = $word.Documents.Open($_.FullName, $false, $true)
    $doc.Repaginate()
    $pages = $doc.ComputeStatistics(2)
    $range = $doc.Content
    if ($range.Find.Execute("APPENDIX A / LAMPIRAN A")) { $pages = $range.Information(3) - 1 }
    Write-Output "$($_.BaseName)=$pages"
    $doc.Close([ref]0)
  }
} finally { $word.Quit() }
"""


def _test_pack_values(md_name, variation):
    text = (pathlib.Path("test") / variation / md_name).read_text(encoding="utf-8")
    block = re.search(r"## Auto-Fill Form.*?```json\s*(\{.*?\})\s*```", text, re.S)
    return json.loads(block.group(1))


APPENDIX_MARKER = "APPENDIX A / LAMPIRAN A"


def _form_pages_from_pdf(pdf_path, pdftotext):
    """Pages before Appendix A (all pages when there is no appendix)."""
    total = len(re.findall(rb"/Type\s*/Page(?!s)", pdf_path.read_bytes()))
    for page in range(1, total + 1):
        text = subprocess.run(
            [pdftotext, "-f", str(page), "-l", str(page), str(pdf_path), "-"],
            check=True, capture_output=True, text=True, timeout=60,
        ).stdout
        if APPENDIX_MARKER in text:
            return page - 1
    return total


def _render_with_libreoffice(docs, soffice):
    pdftotext = shutil.which("pdftotext")
    if not pdftotext:
        pytest.skip("pdftotext (poppler-utils) is needed to find where Appendix A starts")
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = pathlib.Path(tmp)
        for name, data in docs.items():
            (tmp_dir / f"{name}.docx").write_bytes(data)
        subprocess.run(
            [soffice, "--headless", "--convert-to", "pdf", "--outdir", tmp, *sorted(str(p) for p in tmp_dir.glob("*.docx"))],
            check=True,
            capture_output=True,
            timeout=900,
        )
        return {name: _form_pages_from_pdf(tmp_dir / f"{name}.pdf", pdftotext) for name in docs}


def _render_with_word_via_wsl(docs):
    win_temp = subprocess.run(
        ["cmd.exe", "/c", "echo %TEMP%"], check=True, capture_output=True, text=True, timeout=30, cwd="/mnt/c"
    ).stdout.strip()
    win_dir = f"{win_temp}\\uum_pagecount_{uuid.uuid4().hex[:8]}"
    wsl_dir = pathlib.Path(
        subprocess.run(["wslpath", "-u", win_dir], check=True, capture_output=True, text=True, timeout=30).stdout.strip()
    )
    wsl_dir.mkdir(parents=True)
    try:
        for name, data in docs.items():
            (wsl_dir / f"{name}.docx").write_bytes(data)
        (wsl_dir / "batch.ps1").write_text(WORD_BATCH_PS1, encoding="utf-8")
        out = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", f"{win_dir}\\batch.ps1", "-Dir", win_dir],
            check=True,
            capture_output=True,
            text=True,
            timeout=900,
            cwd="/mnt/c",
        ).stdout
    finally:
        shutil.rmtree(wsl_dir, ignore_errors=True)
    counts = dict(line.strip().rsplit("=", 1) for line in out.splitlines() if "=" in line)
    return {name: int(counts[name]) for name in docs}


@pytest.fixture(scope="module")
def page_counts():
    docs = {}
    for doc_id, (md_name, path) in FORMS.items():
        docs[f"blank_{doc_id}"] = pathlib.Path(path).read_bytes()
        for variation in VARIATIONS:
            # RMC-APP-GU appends Appendix A on purpose; only the pages before it are compared.
            values = _test_pack_values(md_name, variation)
            docs[f"filled_{doc_id}_{variation}"], _report = fill_official_docx(path, doc_id, values)

    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice:
        return _render_with_libreoffice(docs, soffice)
    if shutil.which("powershell.exe") and shutil.which("wslpath"):
        return _render_with_word_via_wsl(docs)
    pytest.skip("no renderer: install LibreOffice, or run under WSL with Microsoft Word installed")


@pytest.mark.parametrize("variation", VARIATIONS)
@pytest.mark.parametrize("doc_id", list(FORMS))
def test_filled_form_has_same_page_count_as_blank(page_counts, doc_id, variation):
    blank = page_counts[f"blank_{doc_id}"]
    filled = page_counts[f"filled_{doc_id}_{variation}"]
    assert filled == blank, f"{doc_id} {variation}: filled renders {filled} pages, blank template {blank}"
