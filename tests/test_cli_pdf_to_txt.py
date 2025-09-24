from __future__ import annotations

import base64
import os
import subprocess
import sys
from pathlib import Path


MINI_PDF_B64 = (
    b"JVBERi0xLjQKJeLjz9MKMSAwIG9iago8PC9UeXBlIC9DYXRhbG9nL1BhZ2VzIDIgMCBSCj4+CmVuZG9iago"
    b"yIDAgb2JqCjw8L1R5cGUgL1BhZ2VzL0tpZHMgWzMgMCBSXS9Db3VudCAxCj4+CmVuZG9iagozIDAgb2JqCjw8"
    b"L1R5cGUgL1BhZ2UvUGFyZW50IDIgMCBSL01lZGlhQm94IFswIDAgNjEyIDc5Ml0vQ29udGVudHMgNCAwIFIKPj4K"
    b"ZW5kb2JqCjQgMCBvYmoKPDwvTGVuZ3RoIDY0Pj4Kc3RyZWFtCkJUCjcwIDcwIFRECi9GMSAxMiBUZgovVGYgMTIgVGYKKEhlbGxvIFBERikgVGoKRVQKZW5kc3RyZWFtCmVuZG9iagp4cmVmCjAgNQowMDAwMDAwMDAwIDY1NTM1IGYgCjAwMDAwMDAwMTUgMDAwMDAgbiAKMDAwMDAwMDA2NyAwMDAwMCBuIAowMDAwMDAwMTQ1IDAwMDAwIG4gCjAwMDAwMDAyMjIgMDAwMDAgbiAKdHJhaWxlcgo8PC9TaXplIDUvUm9vdCAxIDAgUi9JRCBbPDEwYzY1Y2Y2ZDRmN2FhNjA5NzFlYjQ2OGUyZjY4YzY2OT48MTA"
    b"zZjJlODg1Y2M5NzczZTFjNDM5YjE5OTdmY2Q4Y2E+XT4+CnN0YXJ0eHJlZgozMzYKJSVFT0YK"
)


def _run_cli(args: list[str]) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    return subprocess.run([sys.executable, "-m", "cli", *args], capture_output=True, text=True, encoding="utf-8", errors="ignore", env=env)


def test_ingest_pdf_to_txt(tmp_path: Path):
    pdf_path = tmp_path / "mini.pdf"
    pdf_path.write_bytes(base64.b64decode(MINI_PDF_B64))
    out_path = tmp_path / "mini.txt"

    proc = _run_cli(["ingest-pdf-to-txt", "--path", str(pdf_path), "--out", str(out_path)])
    assert proc.returncode == 0, f"stderr={proc.stderr}\nstdout={proc.stdout}"

    p = Path(proc.stdout.strip())
    assert p.exists()
    txt = p.read_text(encoding="utf-8")
    # Even if extraction yields empty, the file should have 1 line
    assert len(txt.splitlines()) == 1
