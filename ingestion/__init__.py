"""
Ingestion package initializer.

Fix context:
- Tests previously failed with: ModuleNotFoundError: No module named 'ingestion'

Why this fix works:
- Adding __init__.py marks this directory as a package so imports like
  `from ingestion.pdf_reader import read_pdf` succeed during pytest collection.

Developer note:
- After creating this, you can run `pip install -e .` for editable imports, or
  keep using `pytest -q` with a configured pythonpath.
"""
from __future__ import annotations

__all__ = [
    "pdf_reader",
]
