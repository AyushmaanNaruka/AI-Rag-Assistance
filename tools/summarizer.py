"""
What was failing previously: No summarization utility existed; heavy models could cause downloads or fail on Windows if not guarded.
What this file provides: A CPU-friendly summarize_texts() that prefers a small HF pipeline if available, with a robust TF-IDF extractive fallback.
Commands to test this file: `pytest -q tests/test_summarizer.py`

Explain like I'm 12:
We make a short version of lots of text. If a fancy model is around, we use it; if not, we pick the most important sentences ourselves.
"""
from __future__ import annotations

import logging
import re
from typing import Callable, Iterable, List, Literal, Optional

logger = logging.getLogger(__name__)


def _get_hf_summarizer() -> Optional[Callable[[str], str]]:
    """Return a callable that summarizes text using transformers.pipeline if available.

    Wrapped in a function so tests can monkeypatch easily. If unavailable or
    initialization fails (e.g., model downloads blocked), returns None and we
    fall back to the extractive method.
    """
    try:
        from transformers import pipeline  # type: ignore
    except Exception as exc:
        logger.info(
            "transformers not available (%s). Using TF-IDF fallback. See optional-requirements.txt for extras.",
            exc,
        )
        return None

    try:
        # A small, widely used summarization model; CPU-friendly for short texts
        nlp = pipeline("summarization", model="sshleifer/distilbart-cnn-12-6", device=-1)
    except Exception as exc:  # pragma: no cover - environment-specific
        logger.info(
            "HF pipeline init failed (%s). Falling back to TF-IDF. You can install optional tools; see scripts/install_optional_tools.ps1.",
            exc,
        )
        return None

    def _run(text: str) -> str:
        # Keep inputs modest to avoid long CPU times and respect model limits
        text = text.strip()
        if not text:
            return ""
        # Heuristic truncation to ~1200 chars
        chunk = text[:1200]
        out = nlp(chunk, max_length=140, min_length=40, do_sample=False)
        if isinstance(out, list) and out:
            return str(out[0].get("summary_text", "")).strip()
        return ""

    return _run


def _sent_tokenize(text: str) -> List[str]:
    # Lightweight sentence split: split on ., !, ?, and newlines
    parts = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    # Remove empty and very short fragments
    return [p.strip() for p in parts if p and len(p.strip()) > 1]


def _extractive_tfidf_summary(texts: List[str], length: Literal["short", "long"]) -> str:
    """Simple extractive summary based on TF-IDF sentence scoring.

    WHY: Pure-Python + scikit-learn approach works offline and on Windows.
    Tradeoff: Not abstractive; it picks existing sentences, but it's fast and reliable.
    """
    from sklearn.feature_extraction.text import TfidfVectorizer
    import numpy as np

    joined = "\n".join(t for t in texts if t)
    if not joined.strip():
        return ""

    sentences = _sent_tokenize(joined)
    if not sentences:
        return ""

    # Vectorize sentences and score by TF-IDF norm
    vectorizer = TfidfVectorizer(max_features=2000)
    try:
        X = vectorizer.fit_transform(sentences)
    except ValueError:
        # Fallback: if all sentences identical or too small, just pick first N
        X = None

    n = 3 if length == "short" else 8
    n = max(1, min(n, len(sentences)))

    if X is None:
        chosen = list(range(n))
    else:
        scores = (X.power(2)).sum(axis=1)  # sentence energy by TF-IDF
        scores = np.asarray(scores).ravel()
        # Pick top-n by score, then sort by original order for readability
        top_idx = scores.argsort()[::-1][:n]
        chosen = sorted(top_idx.tolist())

    return " ".join(sentences[i] for i in chosen).strip()


def summarize_texts(contexts: List[str], length: Literal["short", "long"] = "short") -> str:
    """Summarize a list of context strings into a single summary.

    Prefers HuggingFace transformers pipeline if available; otherwise uses a
    TF-IDF extractive method. Designed to be CPU-only and zero-budget.
    """
    # 1) Try HF pipeline
    hf = _get_hf_summarizer()
    if hf is not None:
        try:
            joined = "\n".join(c for c in contexts if c)
            # Adjust target length by heuristics
            if length == "short":
                return hf(joined)
            # For long summaries, run HF on a slightly larger chunk and append top TF-IDF sentences
            base = hf(joined)
            extra = _extractive_tfidf_summary(contexts, length="short")
            return (base + ("\n" + extra if extra else "")).strip()
        except Exception as exc:  # pragma: no cover - defensive
            logger.info("HF summarize failed (%s). Falling back to TF-IDF.", exc)

    # 2) Fallback: TF-IDF extractive
    return _extractive_tfidf_summary(contexts, length)


__all__ = ["summarize_texts", "_get_hf_summarizer"]
