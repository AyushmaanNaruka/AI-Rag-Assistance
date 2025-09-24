import base64
from pathlib import Path

import pytest

from ingestion.pdf_reader import PageRecord, read_pdf

# A tiny 1-page PDF ("Hello PDF") generated for tests.
# Base64 of minimal vector PDF; safe to embed in repo for offline test.
MINI_PDF_B64 = (
    b"JVBERi0xLjQKJeLjz9MKMSAwIG9iago8PC9UeXBlIC9DYXRhbG9nL1BhZ2VzIDIgMCBSCj4+CmVuZG9iago"
    b"yIDAgb2JqCjw8L1R5cGUgL1BhZ2VzL0tpZHMgWzMgMCBSXS9Db3VudCAxCj4+CmVuZG9iagozIDAgb2JqCjw8"
    b"L1R5cGUgL1BhZ2UvUGFyZW50IDIgMCBSL01lZGlhQm94IFswIDAgNjEyIDc5Ml0vQ29udGVudHMgNCAwIFIKPj4K"
    b"ZW5kb2JqCjQgMCBvYmoKPDwvTGVuZ3RoIDY0Pj4Kc3RyZWFtCkJUCjcwIDcwIFRECi9GMSAxMiBUZgovVGYgMTIgVGYKKEhlbGxvIFBERikgVGoKRVQKZW5kc3RyZWFtCmVuZG9iagp4cmVmCjAgNQowMDAwMDAwMDAwIDY1NTM1IGYgCjAwMDAwMDAwMTUgMDAwMDAgbiAKMDAwMDAwMDA2NyAwMDAwMCBuIAowMDAwMDAwMTQ1IDAwMDAwIG4gCjAwMDAwMDAyMjIgMDAwMDAgbiAKdHJhaWxlcgo8PC9TaXplIDUvUm9vdCAxIDAgUi9JRCBbPDEwYzY1Y2Y2ZDRmN2FhNjA5NzFlYjQ2OGUyZjY4YzY2OT48MTA"
    b"zZjJlODg1Y2M5NzczZTFjNDM5YjE5OTdmY2Q4Y2E+XT4+CnN0YXJ0eHJlZgozMzYKJSVFT0YK"
)


def write_mini_pdf(tmp_path: Path) -> Path:
    pdf_path = tmp_path / "mini.pdf"
    with open(pdf_path, "wb") as f:
        f.write(base64.b64decode(MINI_PDF_B64))
    return pdf_path


def test_read_pdf_basic(tmp_path: Path):
    pdf_path = write_mini_pdf(tmp_path)
    records = read_pdf(pdf_path)

    assert isinstance(records, list)
    assert len(records) == 1
    rec = records[0]

    assert isinstance(rec, PageRecord)
    assert rec.filename == "mini.pdf"
    assert rec.page == 1
    assert rec.total_pages == 1
    # Text may be empty depending on extractor, but type should be str
    assert isinstance(rec.text, str)


def test_read_pdf_max_pages(tmp_path: Path):
    pdf_path = write_mini_pdf(tmp_path)
    records = read_pdf(pdf_path, max_pages=1)
    assert len(records) == 1


def test_read_pdf_errors(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        read_pdf(tmp_path / "missing.pdf")

    not_pdf = tmp_path / "file.txt"
    not_pdf.write_text("hello")
    with pytest.raises(ValueError):
        read_pdf(not_pdf)
