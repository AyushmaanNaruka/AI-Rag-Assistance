from __future__ import annotations

from tools.formatter import format_as_email, format_as_slack


def _sources():
    return [
        {
            "chunk_id": "c1",
            "text": "This is a long snippet that should possibly be truncated if it exceeds the maximum length for display in the sources section.",
            "score": 0.87,
            "metadata": {"filename": "mini.pdf", "page": 1},
        },
        {
            "chunk_id": "c2",
            "text": "Another snippet",
            "score": 0.65,
            "metadata": {"filename": "mini.pdf", "page": 2},
        },
    ]


def test_format_as_slack_contains_provenance():
    s = format_as_slack("Summary body", _sources())
    assert ":memo:" in s
    assert "Sources:" in s
    assert "mini.pdf" in s
    assert "chunk c1" in s and "chunk c2" in s


def test_format_as_email_contains_subject_and_sources():
    s = format_as_email("Email body", _sources(), subject="Q3 Update")
    assert s.startswith("Subject: Q3 Update")
    assert "Email body" in s
    assert "Sources:" in s
    assert "mini.pdf" in s
    assert "chunk c1" in s
