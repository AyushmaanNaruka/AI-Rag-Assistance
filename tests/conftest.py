"""
Pytest configuration to ensure top-level imports work without editable install.

Why:
- On some setups, `ModuleNotFoundError: No module named 'ingestion'` occurred.
- We also provide pytest.ini with pythonpath=., but this adds a belt-and-suspenders approach.

Developer note:
- Prefer running `pip install -e .` to avoid import surprises.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("PYTHONUTF8", "1")
