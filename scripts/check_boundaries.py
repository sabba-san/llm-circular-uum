#!/usr/bin/env python3
"""
Deterministic architectural boundary & anti-pattern checker for llm_uum.

Rules:
  B001: No direct sqlite3 / psycopg2 imports in web/UI layers (web_app.py, app.py).
  B002: No web/UI framework imports (starlette, uvicorn, streamlit) inside src/.
  B003: No global sys.argv mutation outside tests/.
  B004: No silent 'except Exception: pass' in src/, web_app.py, or app.py.
  B005: Every subprocess.run(...) call must pass an explicit timeout= keyword.
  B006: Frontend JavaScript syntax check via `node --check static/app.js`.
  B007: JS/TS anti-slop rules on static/*.js (app, auth, i18n, toast, turn-request) and tests/bombadil/llm_uum.spec.ts
        (no-array-filter-map, no-runtime-typeof, no-known-value-widening,
         require-safety-comment-for-type-assertion).
"""

import ast
import os
import re
import shutil
import subprocess
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB_UI_FILES = {"web_app.py"}
DB_DRIVERS = {"sqlite3", "psycopg2"}
UI_FRAMEWORKS = {"starlette", "uvicorn", "streamlit"}


def iter_python_files():
    targets = []
    for root_file in ("web_app.py",):
        p = os.path.join(ROOT_DIR, root_file)
        if os.path.isfile(p):
            targets.append(root_file)
    for folder in ("src", "eval", "scripts"):
        d = os.path.join(ROOT_DIR, folder)
        if not os.path.isdir(d):
            continue
        for name in sorted(os.listdir(d)):
            if name.endswith(".py"):
                targets.append(os.path.join(folder, name))
    return targets


def check_file(rel_path):
    errors = []
    full_path = os.path.join(ROOT_DIR, rel_path)
    with open(full_path, "r", encoding="utf-8") as f:
        source = f.read()
    tree = ast.parse(source, filename=rel_path)

    is_web_ui = rel_path in WEB_UI_FILES
    is_core_src = rel_path.startswith("src" + os.sep) or rel_path.startswith("src/")

    for node in ast.walk(tree):
        # B001 & B002: Import boundary checks
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            modules = []
            if isinstance(node, ast.Import):
                modules = [alias.name.split(".")[0] for alias in node.names]
            elif node.module:
                modules = [node.module.split(".")[0]]
            for mod in modules:
                if is_web_ui and mod in DB_DRIVERS:
                    errors.append(
                        f"B001 {rel_path}:{node.lineno}: Direct DB driver import '{mod}' in web/UI layer. "
                        f"Move SQL queries into a helper in src/db.py instead of querying the DB from route/UI code."
                    )
                if is_core_src and mod in UI_FRAMEWORKS:
                    errors.append(
                        f"B002 {rel_path}:{node.lineno}: Web/UI framework import '{mod}' inside core package src/. "
                        f"Keep src/ UI-agnostic; return plain data structures and handle HTTP/UI in web_app.py or app.py."
                    )

        # B003: Global sys.argv mutation
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if (
                    isinstance(target, ast.Attribute)
                    and isinstance(target.value, ast.Name)
                    and target.value.id == "sys"
                    and target.attr == "argv"
                ):
                    errors.append(
                        f"B003 {rel_path}:{node.lineno}: Global sys.argv mutation is forbidden. "
                        f"Expose a typed function with explicit parameters in the target module instead of faking CLI argv."
                    )

        # B004: Silent 'except Exception: pass'
        if isinstance(node, ast.ExceptHandler) and (is_core_src or is_web_ui):
            is_broad = node.type is None or (isinstance(node.type, ast.Name) and node.type.id == "Exception")
            is_pass_only = len(node.body) == 1 and isinstance(node.body[0], ast.Pass)
            if is_broad and is_pass_only:
                errors.append(
                    f"B004 {rel_path}:{node.lineno}: Silent 'except Exception: pass' hides runtime failures. "
                    f"Catch a narrow exception type and log with logger.debug/warning or handle the fallback explicitly."
                )

        # B005: subprocess.run() requires timeout=
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if (
                isinstance(node.func.value, ast.Name)
                and node.func.value.id == "subprocess"
                and node.func.attr == "run"
            ):
                has_timeout = any(kw.arg == "timeout" for kw in node.keywords)
                if not has_timeout:
                    errors.append(
                        f"B005 {rel_path}:{node.lineno}: subprocess.run() called without timeout=. "
                        f"Pass timeout=<seconds> (e.g., timeout=20) so malformed PDFs or subprocesses cannot hang."
                    )

    return errors


def check_js_syntax():
    node = shutil.which("node")
    if not node:
        nvm_node = "/home/abbas/.nvm/versions/node/v26.1.0/bin/node"
        node = nvm_node if os.path.isfile(nvm_node) and os.access(nvm_node, os.X_OK) else None
    if not node:
        return []
    errors = []
    for rel_js in ("static/app.js", "static/auth.js", "static/i18n.js", "static/toast.js", "static/turn-request.js"):
        js_file = os.path.join(ROOT_DIR, rel_js)
        if not os.path.isfile(js_file):
            continue
        proc = subprocess.run([node, "--check", js_file], capture_output=True, text=True, timeout=10)
        if proc.returncode != 0:
            msg = (proc.stderr or proc.stdout).strip().splitlines()[0] if (proc.stderr or proc.stdout).strip() else "syntax error"
            errors.append(f"B006 {rel_js}: JavaScript syntax error ({msg}). Fix syntax before restarting Docker.")
    return errors


def check_js_ts_anti_slop():
    errors = []
    targets = [
        "static/app.js",
        "static/auth.js",
        "static/i18n.js",
        "static/toast.js",
        "static/turn-request.js",
        "tests/bombadil/llm_uum.spec.ts",
    ]
    filter_map_re = re.compile(r"\.(?:filter|map)\s*\([^;]*?\)\s*\.(?:map|filter)\s*\(", re.DOTALL)
    typeof_re = re.compile(r"\btypeof\s+([A-Za-z0-9_$.]+)\s*([!=]==?)\s*(['\"][A-Za-z]+['\"])")
    widening_re = re.compile(r"\b(?:let|const|var)\s+[A-Za-z0-9_$]+\s*:\s*unknown\[\]\s*=\s*\[\s*\]")
    ts_as_re = re.compile(r"\bas\s+(?!const\b)[A-Z][A-Za-z0-9_<>|\[\]\s&?:{}]*")

    for rel_path in targets:
        full_path = os.path.join(ROOT_DIR, rel_path)
        if not os.path.isfile(full_path):
            continue
        with open(full_path, "r", encoding="utf-8") as f:
            source = f.read()
        lines = source.splitlines()

        for m in filter_map_re.finditer(source):
            lineno = source[: m.start()].count("\n") + 1
            errors.append(
                f"B007 (anti-slop/no-array-filter-map) {rel_path}:{lineno}: "
                f"Disallowed consecutive .filter().map() / .map().filter() pass; use a single-pass helper."
            )

        for idx, line in enumerate(lines, 1):
            stripped = line.strip()
            if stripped.startswith("//") or stripped.startswith("*"):
                continue

            for m in typeof_re.finditer(line):
                rhs = m.group(3).strip("'\"")
                if rhs != "undefined":
                    errors.append(
                        f"B007 (anti-slop/no-runtime-typeof) {rel_path}:{idx}: "
                        f"Disallowed runtime typeof check ({m.group(0)}); decode or narrow at the boundary."
                    )

            if widening_re.search(line):
                errors.append(
                    f"B007 (anti-slop/no-known-value-widening) {rel_path}:{idx}: "
                    f"Explicit unknown[] annotation on empty array literal discards type evidence."
                )

            if rel_path.endswith(".ts") and ts_as_re.search(line):
                prev_line = lines[idx - 2].strip() if idx >= 2 else ""
                if "SAFETY:" not in line and "SAFETY:" not in prev_line:
                    errors.append(
                        f"B007 (anti-slop/require-safety-comment-for-type-assertion) {rel_path}:{idx}: "
                        f"TypeScript 'as' assertion requires an adjacent '// SAFETY: <invariant>' comment or instanceof narrowing."
                    )

    return errors


def main():
    all_errors = []
    for rel_path in iter_python_files():
        all_errors.extend(check_file(rel_path))
    all_errors.extend(check_js_syntax())
    all_errors.extend(check_js_ts_anti_slop())

    if all_errors:
        for err in all_errors:
            print(err)
        sys.exit(1)
    print(f"All boundary checks passed (B001-B007 across {len(iter_python_files())} Python files + JS/TS anti-slop)")


if __name__ == "__main__":
    main()
