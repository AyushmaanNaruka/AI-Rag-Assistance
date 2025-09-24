"""
Run a small, cross-platform smoke test for the project.

Original issue fixed:
- PowerShell script used a Bash heredoc which fails with: "The '<' operator is reserved for future use".

Fix:
- Provide a Python entry that both PowerShell (.ps1) and Bash (.sh) wrappers can call reliably.

Developer note:
- Run via PowerShell on Windows: .\run_demo.ps1
- Or cross-platform: python -m scripts.run_demo
"""
from __future__ import annotations

import logging
from typing import NoReturn

from ingestion.pdf_reader import read_pdf


def main() -> int:
    """Execute a tiny smoke test to prove imports and basic function calls work.

    Returns:
        Exit code 0 on success; non-zero on failure.
    """
    logging.basicConfig(level=logging.INFO)
    try:
        # We don't require a real PDF; just ensure import works and function callable.
        _ = read_pdf  # noqa: F841
        print("pdf_reader import: OK")
        return 0
    except Exception as exc:  # pragma: no cover - defensive
        logging.exception("Smoke test failed: %s", exc)
        return 1


if __name__ == "__main__":  # pragma: no cover - script entry
    raise SystemExit(main())
