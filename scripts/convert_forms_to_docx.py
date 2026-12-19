#!/usr/bin/env python3
"""
Make every uploaded form fillable, keeping the official look wherever possible.

For each non-.docx form row in required_documents_forms / college_forms:
  A. .pdf/.doc: convert with Microsoft Word on the Windows host (WSL only, PDF Reflow). The copy is kept
     under circular_forms/.word_converted/<rel>.docx when the Word MCP inspector finds at least MIN_FIELDS
     readable field labels.
  B. Anything still without a copy (scans, images, Excel, weak conversions): an original-layout overlay
     (src.form_overlay: Gemini vision reads each page's blanks) at .word_converted/<rel>.overlay.json.
     .doc/.xls/.xlsx pages come from an Office-rendered .word_converted/<rel>.render.pdf.
  C. When vision fails: a re-typed fill-in sheet (src.form_fillsheet, OCR/text + LLM field list) at
     .word_converted/<rel>.fillsheet.docx.
Forms the LLM calls "not a form" or "already filled in" are recorded in .word_converted/skipped.json and
not retried until the file changes. The app picks up new copies on its next registry load.

Usage:
    ./venv/bin/python scripts/convert_forms_to_docx.py [--dry-run] [--limit N] [--force] [--no-word] [--redo-junk] [--redo-fillsheets]
"""

import argparse
import json
import os
import pathlib
import re
import shutil
import sqlite3
import subprocess
import sys
import uuid

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from src.db import get_sqlite_path  # noqa: E402
from src.form_fillsheet import generate_fillsheet  # noqa: E402
from src.form_overlay import generate_overlay  # noqa: E402
from src.search import CONVERTED_FORMS_PREFIX, converted_docx_rel_path, fillsheet_docx_rel_path, overlay_json_rel_path  # noqa: E402
from src.word_mcp import build_dynamic_docx_schema_and_mapping  # noqa: E402

BATCH_SIZE = 20
# Fewer readable fields usually means stray tick-box labels, not a form worth filling on screen.
MIN_FIELDS = 4
FORM_EXTS = (".pdf", ".doc", ".png", ".jpg", ".jpeg", ".xlsx", ".xls")
WORD_EXTS = (".pdf", ".doc")
OVERLAY_EXTS = (".pdf", ".png", ".jpg", ".jpeg")
RENDER_EXTS = (".doc", ".xls", ".xlsx")
SKIPPED_JSON = os.path.join(ROOT_DIR, CONVERTED_FORMS_PREFIX, "skipped.json")

OFFICE_BATCH_PS1 = r"""
param([string]$Dir, [string]$Mode)
# Mode "docx": .pdf/.doc -> .docx with Word (PDF Reflow). Mode "pdf": .doc/.docx with Word, .xls/.xlsx with Excel -> .pdf.
$word = $null; $excel = $null
try {
  $files = @(Get-ChildItem -Path $Dir -File | Where-Object { $_.Extension -in ".pdf", ".doc", ".docx", ".xls", ".xlsx" })
  foreach ($f in $files) {
    # Plain strings: Documents.Open hangs when handed a PowerShell-wrapped path object.
    $src = [string]$f.FullName
    $out = [string](Join-Path $Dir ($f.BaseName + $(if ($Mode -eq "pdf") { ".out.pdf" } else { ".out.docx" })))
    try {
      if ($f.Extension -in ".xls", ".xlsx") {
        if ($null -eq $excel) { $excel = New-Object -ComObject Excel.Application; $excel.Visible = $false; $excel.DisplayAlerts = $false }
        $wb = $excel.Workbooks.Open($src, 0, $true)
        $wb.ExportAsFixedFormat(0, $out)
        $wb.Close($false)
      } else {
        if ($null -eq $word) { $word = New-Object -ComObject Word.Application; $word.Visible = $false; $word.DisplayAlerts = 0 }
        $doc = $word.Documents.Open($src, $false, $true)
        $doc.SaveAs2($out, $(if ($Mode -eq "pdf") { 17 } else { 16 }))
        $doc.Close([ref]0)
      }
      Write-Output "$($f.BaseName)=ok"
    } catch {
      Write-Output "$($f.BaseName)=error"
    }
  }
} finally {
  if ($null -ne $word) { $word.Quit() }
  if ($null -ne $excel) { $excel.Quit() }
}
"""


def _abs(rel: str) -> str:
    return os.path.join(ROOT_DIR, rel)


def _file_stamp(rel: str) -> str:
    st = os.stat(_abs(rel))
    return f"{st.st_size}:{int(st.st_mtime)}"


def load_skipped() -> dict[str, dict[str, str]]:
    if os.path.isfile(SKIPPED_JSON):
        with open(SKIPPED_JSON, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_skipped(skipped: dict[str, dict[str, str]]) -> None:
    os.makedirs(os.path.dirname(SKIPPED_JSON), exist_ok=True)
    with open(SKIPPED_JSON, "w", encoding="utf-8") as f:
        json.dump(skipped, f, ensure_ascii=False, indent=1, sort_keys=True)


def has_copy(rel: str, redo_fillsheets: bool = False) -> bool:
    """True when the form already has a Word copy or overlay (or a fill-in sheet, unless it is being upgraded)."""
    if os.path.isfile(_abs(converted_docx_rel_path(rel))) or os.path.isfile(_abs(overlay_json_rel_path(rel))):
        return True
    return not redo_fillsheets and os.path.isfile(_abs(fillsheet_docx_rel_path(rel)))


def render_pdf_rel_path(rel: str) -> str:
    """Where the Office-rendered PDF of a .doc/.xls/.xlsx form is kept, as page pictures for its overlay."""
    return CONVERTED_FORMS_PREFIX + rel.removeprefix("circular_forms/") + ".render.pdf"


def overlay_pages_rel(rel: str) -> str:
    """The file an overlay's page pictures come from: the form itself, or its rendered PDF."""
    return rel if rel.lower().endswith(OVERLAY_EXTS) else render_pdf_rel_path(rel)


def form_rows_to_convert(force: bool, skipped: dict[str, dict[str, str]] | None = None, redo_fillsheets: bool = False) -> list[str]:
    """Return relative paths of non-.docx forms with no fillable copy and no unchanged skip decision."""
    con = sqlite3.connect(f"file:{get_sqlite_path()}?mode=ro", uri=True)
    try:
        paths = [
            (r[0] or "").replace("\\", "/")
            for table in ("required_documents_forms", "college_forms")
            for r in con.execute(f"SELECT file_path FROM {table}")
        ]
    finally:
        con.close()
    skipped = skipped or {}
    out = []
    for rel in sorted(set(paths)):
        if not rel.lower().endswith(FORM_EXTS) or not os.path.isfile(_abs(rel)):
            continue
        if force or not (has_copy(rel, redo_fillsheets) or skipped.get(rel, {}).get("stamp") == _file_stamp(rel)):
            out.append(rel)
    return out


def office_batch(abs_paths: list[str], mode: str) -> dict[str, bytes]:
    """Run Word/Excel on the Windows host through powershell.exe; return {abs_path: output bytes} for successes.

    mode "docx" converts .pdf/.doc to .docx; mode "pdf" renders .doc/.docx/.xls/.xlsx to PDF.
    """
    win_temp = subprocess.run(
        ["cmd.exe", "/c", "echo %TEMP%"], check=True, capture_output=True, text=True, timeout=30, cwd="/mnt/c"
    ).stdout.strip()
    win_dir = f"{win_temp}\\uum_convert_{uuid.uuid4().hex[:8]}"
    wsl_dir = pathlib.Path(
        subprocess.run(["wslpath", "-u", win_dir], check=True, capture_output=True, text=True, timeout=30).stdout.strip()
    )
    wsl_dir.mkdir(parents=True)
    out_ext = ".out.pdf" if mode == "pdf" else ".out.docx"
    try:
        # Numbered names avoid Windows path-length and character problems in the originals' names.
        names = {f"f{i:04d}": path for i, path in enumerate(abs_paths)}
        for name, path in names.items():
            shutil.copyfile(path, wsl_dir / (name + os.path.splitext(path)[1].lower()))
        (wsl_dir / "office.ps1").write_text(OFFICE_BATCH_PS1, encoding="utf-8")
        subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", f"{win_dir}\\office.ps1", "-Dir", win_dir, "-Mode", mode],
            check=True,
            capture_output=True,
            text=True,
            timeout=60 * len(abs_paths) + 60,
            cwd="/mnt/c",
        )
        return {path: (wsl_dir / f"{name}{out_ext}").read_bytes() for name, path in names.items() if (wsl_dir / f"{name}{out_ext}").is_file()}
    finally:
        shutil.rmtree(wsl_dir, ignore_errors=True)


def readable_field_count(docx_path: str) -> int:
    """Count detected fields with real labels; 0 when junk labels (OCR noise, numbers) dominate."""
    sections, _mapping = build_dynamic_docx_schema_and_mapping(docx_path)
    labels = [f["label"] for s in sections for f in s["fields"]]
    good = sum(1 for lbl in labels if len(re.findall(r"[A-Za-z]", lbl)) >= 3)
    return good if labels and good / len(labels) >= 0.6 else 0


def keep_if_fillable(rel: str, docx_bytes: bytes) -> int:
    """Save the Word copy when it has at least MIN_FIELDS readable fields; return that count."""
    target = pathlib.Path(_abs(converted_docx_rel_path(rel)))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(docx_bytes)
    fields = readable_field_count(str(target))
    if fields < MIN_FIELDS:
        target.unlink()
    return fields


def drop_junk_word_copies() -> int:
    """Delete existing Word copies whose labels fail readable_field_count, so they get a fill-in sheet."""
    dropped = 0
    for path in pathlib.Path(ROOT_DIR, CONVERTED_FORMS_PREFIX).rglob("*.docx"):
        if not path.name.endswith(".fillsheet.docx") and readable_field_count(str(path)) < MIN_FIELDS:
            print(f"  [junk Word copy removed] {path.relative_to(ROOT_DIR)}")
            path.unlink()
            dropped += 1
    return dropped


def _office_batch_or_empty(abs_paths: list[str], mode: str) -> dict[str, bytes]:
    """office_batch, but a failed or timed-out Office run leaves this batch for the overlay/fill-in sheet steps."""
    try:
        return office_batch(abs_paths, mode)
    except (subprocess.SubprocessError, OSError) as exc:
        print(f"  [office {mode} batch failed] {len(abs_paths)} form(s): {exc}")
        return {}


def make_forms_fillable(
    force: bool = False, limit: int = 0, use_word: bool = True, dry_run: bool = False, redo_fillsheets: bool = False
) -> dict[str, int]:
    """Give every non-.docx form a Word copy, an original-layout overlay or a fill-in sheet; returns outcome counts."""
    skipped = load_skipped()
    todo = form_rows_to_convert(force, skipped, redo_fillsheets)
    if limit:
        todo = todo[:limit]
    print(f"[*] {len(todo)} form(s) without a fillable copy")
    counts: dict[str, int] = {}
    if dry_run or not todo:
        print("\n".join(todo))
        return counts

    office = use_word and shutil.which("powershell.exe") is not None
    word_todo = [r for r in todo if r.lower().endswith(WORD_EXTS) and not has_copy(r, redo_fillsheets)] if office else []
    for start in range(0, len(word_todo), BATCH_SIZE):
        batch = word_todo[start : start + BATCH_SIZE]
        converted = _office_batch_or_empty([_abs(r) for r in batch], "docx")
        for rel in batch:
            fields = keep_if_fillable(rel, converted[_abs(rel)]) if _abs(rel) in converted else 0
            if fields >= MIN_FIELDS:
                counts["word_copy"] = counts.get("word_copy", 0) + 1
                print(f"  [Word copy] {rel} ({fields} fields)")

    render_todo = [r for r in todo if r.lower().endswith(RENDER_EXTS) and not has_copy(r, redo_fillsheets)] if office else []
    render_todo = [r for r in render_todo if force or not os.path.isfile(_abs(render_pdf_rel_path(r)))]
    for start in range(0, len(render_todo), BATCH_SIZE):
        batch = render_todo[start : start + BATCH_SIZE]
        rendered = _office_batch_or_empty([_abs(r) for r in batch], "pdf")
        for rel in batch:
            if _abs(rel) in rendered:
                target = pathlib.Path(_abs(render_pdf_rel_path(rel)))
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(rendered[_abs(rel)])

    for rel in todo:
        if has_copy(rel, redo_fillsheets):
            continue
        fillsheet = _abs(fillsheet_docx_rel_path(rel))
        pages_rel = overlay_pages_rel(rel)
        outcome, fields = "no_pages", 0
        try:
            if os.path.isfile(_abs(pages_rel)):
                outcome, fields = generate_overlay(_abs(pages_rel), pages_rel, _abs(overlay_json_rel_path(rel)), os.path.basename(rel))
            if outcome == "kept":
                outcome = "overlay"
                if os.path.isfile(fillsheet):
                    os.remove(fillsheet)
            elif os.path.isfile(fillsheet):
                outcome = f"kept_fillsheet ({outcome})"
            elif outcome not in ("not_a_form", "looks_filled_in"):
                # No page pictures or no vision answer: the text-based fill-in sheet still makes the form fillable.
                outcome, fields = generate_fillsheet(_abs(rel), fillsheet)
        except (subprocess.SubprocessError, OSError, ValueError) as exc:
            # A corrupt file must not stop every later form; it is not recorded, so the next run tries it again.
            counts["failed"] = counts.get("failed", 0) + 1
            print(f"  [failed] {rel}: {exc}")
            continue
        counts[outcome] = counts.get(outcome, 0) + 1
        print(f"  [{outcome}] {rel}" + (f" ({fields} fields)" if fields else ""))
        if outcome in ("not_a_form", "looks_filled_in", "no_fields"):
            skipped[rel] = {"outcome": outcome, "stamp": _file_stamp(rel)}
            save_skipped(skipped)
    print(f"[*] {counts}")
    return counts


def main():
    parser = argparse.ArgumentParser(description="Make every UUM form fillable: Word copy or re-typed fill-in sheet.")
    parser.add_argument("--dry-run", action="store_true", help="List the forms that would be processed.")
    parser.add_argument("--limit", type=int, default=0, help="Process at most N forms.")
    parser.add_argument("--force", action="store_true", help="Process again even when a copy or skip decision exists.")
    parser.add_argument("--no-word", action="store_true", help="Skip Microsoft Word; build fill-in sheets only.")
    parser.add_argument("--redo-junk", action="store_true", help="First remove existing Word copies with unreadable labels.")
    parser.add_argument("--redo-fillsheets", action="store_true", help="Upgrade re-typed fill-in sheets to original-layout overlays.")
    args = parser.parse_args()
    if args.redo_junk and not args.dry_run:
        print(f"[*] removed {drop_junk_word_copies()} junk Word copies")
    make_forms_fillable(args.force, args.limit, use_word=not args.no_word, dry_run=args.dry_run, redo_fillsheets=args.redo_fillsheets)


if __name__ == "__main__":
    main()
