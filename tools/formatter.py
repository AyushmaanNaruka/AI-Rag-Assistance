"""
What was failing previously: No standardized output format for Slack or Email, and missing provenance made answers hard to trust.
What this file provides: Simple templates for Slack and Email that always include a sources section with provenance.
Commands to test this file: `pytest -q tests/test_formatter.py`

Explain like I'm 12:
We dress up the summary so it looks nice in Slack or Email and show where the info came from.
"""
from __future__ import annotations

import logging
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


def _render_sources(sources: List[Dict]) -> str:
    lines = ["Sources:"]
    for s in sources:
        meta = s.get("metadata", {}) or {}
        filename = str(meta.get("filename", meta.get("source", "unknown.pdf")))
        page = meta.get("page") or meta.get("page_number") or "?"
        chunk_id = s.get("chunk_id", "?")
        score = s.get("score")
        snippet = (s.get("text", "") or "").strip()
        short_snip = (snippet[:160] + "…") if len(snippet) > 160 else snippet
        lines.append(f"- {filename} (p.{page}, chunk {chunk_id}, score: {score:.3f}) — \"{short_snip}\"")
    return "\n".join(lines)


def format_as_slack(summary: str, sources: List[Dict]) -> str:
    """Format a Slack-ready message including a sources section."""
    header = ":memo: Summary"
    body = summary.strip()
    prov = _render_sources(sources)
    return f"{header}\n\n{body}\n\n{prov}"


def format_as_email(summary: str, sources: List[Dict], subject: Optional[str] = None) -> str:
    """Format an email with a subject line and sources section."""
    subj = subject.strip() if subject else "Summary Update"
    lines = [
        f"Subject: {subj}",
        "",
        summary.strip(),
        "",
        _render_sources(sources),
    ]
    return "\n".join(lines)


__all__ = ["format_as_slack", "format_as_email"]
