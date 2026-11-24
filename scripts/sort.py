#!/usr/bin/env python3
"""
UUM Tracker Auto-Sorter CLI Entrypoint
Usage:
    python3 scripts/sort.py [--clean] [--force-ocr]
"""

import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from src.tracker_sorter import main  # noqa: E402

if __name__ == "__main__":
    main()

