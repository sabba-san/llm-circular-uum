#!/usr/bin/env python3
"""
Standalone stdio MCP Server for UUM Microsoft Word (.docx) Forms.

Strict stdio hygiene:
- All logging, warnings, and initialization stdout from libraries are routed exclusively to stderr.
- Only valid newline-delimited JSON-RPC 2.0 MCP frames are written to stdout.

Usage (Antigravity / Claude Desktop / Cursor MCP config):
    ./venv/bin/python scripts/word_mcp_server.py
"""

from __future__ import annotations

import contextlib
import json
import logging
import os
import sys
import warnings
from typing import Any

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

# Route ALL logging and warnings strictly to stderr before importing project modules
logging.basicConfig(
    level=logging.WARNING,
    stream=sys.stderr,
    format="[word-mcp] %(levelname)s %(name)s: %(message)s",
)
warnings.filterwarnings("default")
warnings.showwarning = lambda msg, cat, fn, lineno, file=None, line=None: sys.stderr.write(
    f"[word-mcp] {cat.__name__}: {msg}\n"
)


def build_stdio_mcp_server() -> Any:
    """Initialize UUMAssistant and WordMCPServer while keeping stdout 100% clean."""
    with contextlib.redirect_stdout(sys.stderr):
        from src.ai_provider import find_root_dir, load_env
        from src.form_generator import create_word_mcp_server
        from src.search import UUMAssistant

        load_env()
        root_dir = os.path.realpath(find_root_dir())
        allowed_docs_dir = os.path.realpath(os.path.join(root_dir, "circular_forms"))
        assistant = UUMAssistant()
        return create_word_mcp_server(
            root_dir=root_dir,
            allowed_docs_dir=allowed_docs_dir,
            doc_registry_getter=lambda: assistant.doc_registry,
            allow_disk_output=True,
        )


def main() -> None:
    real_stdout = sys.stdout
    server = build_stdio_mcp_server()

    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError as exc:
            err_frame = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            real_stdout.write(json.dumps(err_frame, ensure_ascii=False) + "\n")
            real_stdout.flush()
            continue

        if not isinstance(request, dict):
            err_frame = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32600, "message": "Invalid Request: expected JSON object."},
            }
            real_stdout.write(json.dumps(err_frame, ensure_ascii=False) + "\n")
            real_stdout.flush()
            continue

        with contextlib.redirect_stdout(sys.stderr):
            response = server.handle_request(request)

        if response is not None:
            real_stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            real_stdout.flush()


if __name__ == "__main__":
    main()
