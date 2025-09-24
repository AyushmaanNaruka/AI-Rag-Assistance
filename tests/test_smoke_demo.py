from __future__ import annotations

import subprocess
import sys


def test_imports_succeed():
    # Ensure we can import our modules without errors
    import ingestion.pdf_reader as _  # noqa: F401


def test_run_demo_script():
    # Run the demo via python -m scripts.run_demo (portable across OS)
    proc = subprocess.run([sys.executable, "-m", "scripts.run_demo"], capture_output=True, text=True)
    assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
    assert "pdf_reader import: OK" in proc.stdout
