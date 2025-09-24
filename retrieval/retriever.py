"""
What was failing previously: We had no retrieval layer to turn a user query into ranked, metadata-rich chunks.
What this file provides: A CPU-friendly Retriever that embeds the query, queries the vector store, and re-ranks results with cosine similarity while preserving metadata and original distances.
Commands to test this file: `pytest -q tests/test_retriever.py`

Explain like I'm 12:
We turn your question into numbers, find the closest pieces of text, and then double-check the order with a simple math score.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np

from embeddings.embeddings import Embeddings

logger = logging.getLogger(__name__)


def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Compute cosine similarity between two 1D vectors.

    We add small epsilons to avoid division by zero. Cosine similarity is a safe,
    deterministic way to re-rank results even when the vector store used a
    different scoring function.
    """
    a = a.astype(np.float32).reshape(-1)
    b = b.astype(np.float32).reshape(-1)
    denom = (np.linalg.norm(a) + 1e-12) * (np.linalg.norm(b) + 1e-12)
    return float(np.dot(a, b) / denom)


def rerank_with_cosine(
    query_vec: np.ndarray, candidate_texts: List[str], embeddings: Embeddings
) -> List[float]:
    """Return cosine similarities between the query and each candidate text.

    WHY this approach: Computing fresh embeddings for a handful of candidates is
    cheap and avoids having to store or fetch per-chunk vectors from the
    vectorstore, which keeps adapters simple and optional-deps minimal on Windows.
    Tradeoff: minor extra CPU per query, but predictable and offline-friendly.
    """
    cand_vecs = embeddings.embed(candidate_texts)
    q = query_vec.reshape(1, -1)
    # Vectorized cosine: (A·q)/(|A||q|)
    a = cand_vecs
    denom = (np.linalg.norm(a, axis=1) + 1e-12) * (np.linalg.norm(q) + 1e-12)
    sims = (a @ q.T).ravel() / denom
    return sims.astype(np.float32).tolist()


@dataclass
class Retriever:
    """Retrieve top-k relevant chunks for a query and re-rank using cosine.

    This class wires the existing Embeddings with a VectorStore adapter from
    `vectorstore.factory`. It first asks the vector store for candidates, then
    re-ranks them by cosine similarity to the query embedding.
    """

    embeddings: Embeddings
    vectorstore: object
    top_k: int = 4

    def retrieve(self, query: str, top_k: Optional[int] = None) -> List[Dict]:
        """Return a list of candidates with text, metadata, score, and chunk_id.

        The returned dict for each item contains:
        - text: The chunk text
        - metadata: Any metadata from the vector store
        - chunk_id: The chunk/document id from the vector store (renamed from id)
        - score: Cosine similarity score after re-ranking (higher is better)
        - vs_score: Original vector store score (preserved for transparency)

        We preserve the original vector store distances as `vs_score` while using
        cosine for final ranking, because the store's scoring may vary (e.g.,
        inner product vs. L2). This transparency aids debugging and fairness.
        """
        k = int(top_k) if top_k is not None else int(self.top_k)
        k = max(1, k)

        # 1) Embed the query using the provided embeddings (respects cache/fallbacks)
        q_vec = self.embeddings.embed([query])[0]

        # 2) Ask the vector store for initial candidates. We pass the raw vector
        #    since all adapters implement a numeric embedding interface.
        try:
            vs_results = self.vectorstore.query(q_vec, k) or []
        except Exception as exc:  # pragma: no cover - defensive
            logger.exception("Vector store query failed: %s", exc)
            return []

        if not vs_results:
            return []

        # 3) Re-rank using cosine against candidate texts for determinism and
        #    independence from backend scoring peculiarities.
        texts = [r.get("text", "") for r in vs_results]
        cos_scores = rerank_with_cosine(q_vec, texts, self.embeddings)

        # 4) Build enriched results with preserved metadata and original scores.
        enriched: List[Dict] = []
        for r, c in zip(vs_results, cos_scores):
            enriched.append(
                {
                    "text": r.get("text", ""),
                    "metadata": dict(r.get("metadata", {})),
                    "chunk_id": str(r.get("id", "")),
                    # Final score used for ordering
                    "score": float(c),
                    # Preserve original vector store score for transparency
                    "vs_score": float(r.get("score", 0.0)),
                }
            )

        # 5) Sort by cosine score descending and return top-k (ties handled by order)
        enriched.sort(key=lambda d: d["score"], reverse=True)
        return enriched[:k]


__all__ = ["Retriever", "rerank_with_cosine"]
