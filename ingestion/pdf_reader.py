"""
PDF reader utilities with Windows-friendly robustness and graceful fallbacks.

Original issues addressed:
- Some PDFs fail to extract with pdfplumber; we now try PyMuPDF (fitz) as a fallback.
- We keep behavior predictable on Windows without crashing, returning empty strings when no extractor works.

Why this fixes failures:
- On Windows, system-level PDF dependencies can differ. Trying both engines increases success rate.
- If both fail, we log a clear error and still return structured records (empty text) so upstream code can proceed or warn.

Developer note:
- Default path needs only `pdfplumber` and `pymupdf` (wheels available on Windows).
- For troubleshooting, install optional tools or try opening the PDF with another extractor.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, List

logger = logging.getLogger(__name__)


@dataclass
class PageRecord:
    """Container for per-page extracted text with provenance metadata.

    Attributes:
        filename: Name of the source PDF file (no directory).
        page: 1-based page number.
        total_pages: Total pages in the PDF.
        text: Extracted plain text content for the page.
    """

    filename: str
    page: int
    total_pages: int
    text: str


def read_pdf(path: str | Path, *, max_pages: int | None = None) -> List[PageRecord]:
    """Read a PDF and return a list of page records with metadata.

    Args:
        path: Path to the PDF file.
        max_pages: Optional limit on number of pages to parse (for speed in tests).

    Returns:
        List of PageRecord, one per page up to max_pages.

    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If the file is not a PDF.
    """
    pdf_path = Path(path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")
    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError("Input file must have a .pdf extension")

    records: List[PageRecord] = []
    try:
        # First attempt: pdfplumber (works well for many PDFs; pure-Python)
        import pdfplumber  # type: ignore

        with pdfplumber.open(str(pdf_path)) as pdf:
            total_pages = len(pdf.pages)
            logger.info("Opened PDF '%s' with %d pages (pdfplumber)", pdf_path.name, total_pages)

            n_pages = min(total_pages, max_pages) if max_pages else total_pages
            for i in range(n_pages):
                page = pdf.pages[i]
                text = (page.extract_text() or "").strip()
                logger.debug("[pdfplumber] Extracted %d chars from page %d", len(text), i + 1)
                records.append(PageRecord(filename=pdf_path.name, page=i + 1, total_pages=total_pages, text=text))
        return records
    except Exception as e1:
        # WHY: Some PDFs or environments cause pdfplumber to fail; fallback to PyMuPDF.
        logger.warning("pdfplumber failed for '%s': %s. Trying PyMuPDF fallback...", pdf_path, e1)

    try:
        # Second attempt: PyMuPDF (fast, different text extraction strategy)
        import fitz  # type: ignore  # PyMuPDF

        with fitz.open(str(pdf_path)) as doc:
            total_pages = doc.page_count
            logger.info("Opened PDF '%s' with %d pages (PyMuPDF)", pdf_path.name, total_pages)
            n_pages = min(total_pages, max_pages) if max_pages else total_pages
            for i in range(n_pages):
                page = doc.load_page(i)
                text = (page.get_text("text") or "").strip()
                logger.debug("[PyMuPDF] Extracted %d chars from page %d", len(text), i + 1)
                records.append(PageRecord(filename=pdf_path.name, page=i + 1, total_pages=total_pages, text=text))
        return records
    except Exception as e2:
        # Final fallback: do not crash. Return structured empty records so callers can continue.
        logger.error(
            "Failed to extract text from '%s' with both pdfplumber and PyMuPDF: %s",
            pdf_path,
            e2,
        )
        # We still need the number of pages; best effort with PyMuPDF metadata or default to 1.
        total_pages = 1
        try:
            import fitz  # type: ignore

            with fitz.open(str(pdf_path)) as doc:
                total_pages = doc.page_count or 1
        except Exception:
            total_pages = 1

        n_pages = min(total_pages, max_pages) if max_pages else total_pages
        for i in range(n_pages):
            records.append(PageRecord(filename=pdf_path.name, page=i + 1, total_pages=total_pages, text=""))
        return records

    return records


def iter_pdf(path: str | Path, *, max_pages: int | None = None) -> Iterator[PageRecord]:
    """Yield PageRecord entries one-by-one for large PDFs.

    Helpful for memory efficiency if PDFs are very large.
    """
    for rec in read_pdf(path, max_pages=max_pages):
        yield rec
