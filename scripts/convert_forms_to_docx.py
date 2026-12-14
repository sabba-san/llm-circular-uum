#!/usr/bin/env python3
"""
Make fillable Word copies of .pdf and .doc forms with Microsoft Word on the Windows host (WSL only).

Each form row in required_documents_forms / college_forms is converted by Word (PDF Reflow for PDFs).
A copy is kept under circular_forms/.word_converted/ only when the Word MCP inspector finds fillable
table cells in it; scanned PDFs come out as pictures, so they are dropped and stay download-only.
The app picks up kept copies on its next registry load (src/search.py _load_doc_registry).

Usage:
    ./venv/bin/python scripts/convert_forms_to_docx.py [--dry-run] [--limit N] [--force]
"""

import argparse
import os
import pathlib
import shutil
import sqlite3
import subprocess
import sys
import uuid

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from src.db import get_sqlite_path  # noqa: E402
from src.search import converted_docx_rel_path  # noqa: E402
from src.word_mcp import build_dynamic_docx_schema_and_mapping  # noqa: E402

BATCH_SIZE = 20
# Fewer detected fields usually means stray tick-box labels, not a form worth filling on screen.
MIN_FIELDS = 4

WORD_CONVERT_PS1 = r"""
param([string]$Dir)
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
  $files = @(Get-ChildItem -Path $Dir -File | Where-Object { $_.Extension -in ".pdf", ".doc" })
  foreach ($f in $files) {
    # Plain strings: Documents.Open hangs when handed a PowerShell-wrapped path object.
    $src = [string]$f.FullName
    $out = [string](Join-Path $Dir ($f.BaseName + ".docx"))
    try {
      $doc = $word.Documents.Open($src, $false, $true)
      $doc.SaveAs2($out, 16)
      $doc.Close([ref]0)
      Write-Output "$($f.BaseName)=ok"
    } catch {
      Write-Output "$($f.BaseName)=error"
    }
  }
} finally { $word.Quit() }
"""


def form_rows_to_convert(force: bool) -> list[str]:
    """Return relative paths of .pdf/.doc forms that have no Word copy yet (or all of them with force)."""
    con = sqlite3.connect(f"file:{get_sqlite_path()}?mode=ro", uri=True)
    try:
        paths = [
            (r[0] or "").replace("\\", "/")
            for table in ("required_documents_forms", "college_forms")
            for r in con.execute(f"SELECT file_path FROM {table}")
        ]
    finally:
        con.close()
    out = []
    for rel in sorted(set(paths)):
        if not rel.lower().endswith((".pdf", ".doc")) or not os.path.isfile(os.path.join(ROOT_DIR, rel)):
            continue
        if force or not os.path.isfile(os.path.join(ROOT_DIR, converted_docx_rel_path(rel))):
            out.append(rel)
    return out


def convert_batch_with_word(rel_paths: list[str]) -> dict[str, bytes]:
    """Convert files with Word through powershell.exe; return {rel_path: docx bytes} for successes."""
    win_temp = subprocess.run(
        ["cmd.exe", "/c", "echo %TEMP%"], check=True, capture_output=True, text=True, timeout=30, cwd="/mnt/c"
    ).stdout.strip()
    win_dir = f"{win_temp}\\uum_convert_{uuid.uuid4().hex[:8]}"
    wsl_dir = pathlib.Path(
        subprocess.run(["wslpath", "-u", win_dir], check=True, capture_output=True, text=True, timeout=30).stdout.strip()
    )
    wsl_dir.mkdir(parents=True)
    try:
        # Numbered names avoid Windows path-length and character problems in the originals' names.
        names = {f"f{i:04d}": rel for i, rel in enumerate(rel_paths)}
        for name, rel in names.items():
            shutil.copyfile(os.path.join(ROOT_DIR, rel), wsl_dir / (name + os.path.splitext(rel)[1].lower()))
        (wsl_dir / "convert.ps1").write_text(WORD_CONVERT_PS1, encoding="utf-8")
        subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", f"{win_dir}\\convert.ps1", "-Dir", win_dir],
            check=True,
            capture_output=True,
            text=True,
            timeout=60 * len(rel_paths) + 60,
            cwd="/mnt/c",
        )
        return {rel: (wsl_dir / f"{name}.docx").read_bytes() for name, rel in names.items() if (wsl_dir / f"{name}.docx").is_file()}
    finally:
        shutil.rmtree(wsl_dir, ignore_errors=True)


def keep_if_fillable(rel: str, docx_bytes: bytes) -> int:
    """Save the Word copy when the inspector finds at least MIN_FIELDS fields; return the field count."""
    target = pathlib.Path(ROOT_DIR, converted_docx_rel_path(rel))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(docx_bytes)
    sections, _mapping = build_dynamic_docx_schema_and_mapping(str(target))
    fields = sum(len(s["fields"]) for s in sections)
    if fields < MIN_FIELDS:
        target.unlink()
    return fields


def main():
    parser = argparse.ArgumentParser(description="Make fillable Word copies of .pdf/.doc UUM forms using Microsoft Word.")
    parser.add_argument("--dry-run", action="store_true", help="List the forms that would be converted.")
    parser.add_argument("--limit", type=int, default=0, help="Convert at most N forms.")
    parser.add_argument("--force", action="store_true", help="Convert again even when a Word copy exists.")
    args = parser.parse_args()

    todo = form_rows_to_convert(args.force)
    if args.limit:
        todo = todo[: args.limit]
    print(f"[*] {len(todo)} form(s) to convert")
    if args.dry_run:
        print("\n".join(todo))
        return
    if not todo:
        return
    if not shutil.which("powershell.exe"):
        sys.exit("powershell.exe not found: run this from WSL on a Windows machine with Microsoft Word.")

    kept = dropped = failed = 0
    for start in range(0, len(todo), BATCH_SIZE):
        batch = todo[start : start + BATCH_SIZE]
        converted = convert_batch_with_word(batch)
        for rel in batch:
            if rel not in converted:
                failed += 1
                print(f"  [fail] {rel}")
                continue
            fields = keep_if_fillable(rel, converted[rel])
            if fields >= MIN_FIELDS:
                kept += 1
                print(f"  [kept] {rel} ({fields} fields)")
            else:
                dropped += 1
                print(f"  [too few fields: {fields}] {rel}")
    print(f"[*] kept {kept}, too few fields {dropped}, Word failed {failed}")


if __name__ == "__main__":
    main()
