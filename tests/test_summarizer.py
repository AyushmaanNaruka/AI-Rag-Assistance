from __future__ import annotations

"""
Tests for summarizer: verify HF path via monkeypatch and TF-IDF fallback behavior.
"""

from tools.summarizer import summarize_texts, _get_hf_summarizer


def test_summarizer_tfidf_fallback_basic(monkeypatch):
    # Force fallback path to avoid any model downloads
    monkeypatch.setattr("tools.summarizer._get_hf_summarizer", lambda: None)
    texts = [
        "Python is a programming language. It is widely used for AI.",
        "NumPy provides arrays. It is fast for math.",
    ]
    out = summarize_texts(texts, length="short")
    assert isinstance(out, str)
    assert len(out) > 0


def test_summarizer_hf_mocked(monkeypatch):
    def fake_hf():
        def run(txt: str) -> str:
            return "HF summary"

        return run

    monkeypatch.setattr("tools.summarizer._get_hf_summarizer", lambda: fake_hf())
    out = summarize_texts(["A", "B"], length="short")
    assert out == "HF summary"
