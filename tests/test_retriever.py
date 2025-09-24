from __future__ import annotations

"""
Tests for the Retriever with a fake vector store adapter.

We avoid any heavy dependencies by using the HashingBackend for embeddings
and a deterministic fake vector store that returns fixed texts and scores.
"""

from typing import Any, Dict, List

import numpy as np

from embeddings.embeddings import Embeddings
from retrieval.retriever import Retriever


class _FakeVectorStore:
    """A minimal adapter with the same interface as our vectorstore factory.

    Returns three deterministic candidates so that reranking can be validated.
    """

    def __init__(self) -> None:
        # texts chosen so that 'hello world' is closer to 'hello' than others
        self._items = [
            {"id": "c1", "text": "hello world", "metadata": {"page": 1}, "score": 0.1},
            {"id": "c2", "text": "unrelated text", "metadata": {"page": 2}, "score": 0.9},
            {"id": "c3", "text": "greetings planet", "metadata": {"page": 3}, "score": 0.5},
        ]

    def add_documents(self, docs: List[Dict[str, Any]]) -> None:  # pragma: no cover - not used here
        pass

    def query(self, query_embedding: np.ndarray, top_k: int) -> List[Dict[str, Any]]:
        # Return first N items ignoring the actual query, to test reranking effect
        return self._items[:top_k]


def test_retriever_reranks_and_preserves_metadata(tmp_path):
    class _FakeBackend:
        """Maps known texts to fixed vectors for deterministic cosine scores."""

        def embed(self, texts):
            def map_one(t: str):
                # Query 'hello' -> [1,0,0], 'hello world' -> [0.9,0,0] close to query
                # Others orthogonal to enforce ordering
                if t == "hello":
                    return np.array([1.0, 0.0, 0.0], dtype=np.float32)
                if t == "hello world":
                    return np.array([0.9, 0.0, 0.0], dtype=np.float32)
                if t == "unrelated text":
                    return np.array([0.0, 1.0, 0.0], dtype=np.float32)
                if t == "greetings planet":
                    return np.array([0.0, 0.0, 1.0], dtype=np.float32)
                return np.zeros(3, dtype=np.float32)

            arr = np.stack([map_one(t) for t in texts]).astype(np.float32)
            return arr

    emb = Embeddings(backend=_FakeBackend(), cache_dir=tmp_path)
    store = _FakeVectorStore()
    r = Retriever(embeddings=emb, vectorstore=store, top_k=3)

    res = r.retrieve("hello", top_k=3)
    assert len(res) == 3

    # Expect 'hello world' to rank above others after cosine reranking
    ids = [x["chunk_id"] for x in res]
    assert ids[0] == "c1"

    # Check presence of required fields and that metadata is preserved
    for item in res:
        assert "text" in item and isinstance(item["text"], str)
        assert "metadata" in item and isinstance(item["metadata"], dict)
        assert "score" in item and isinstance(item["score"], float)
        assert "vs_score" in item and isinstance(item["vs_score"], float)
        assert "chunk_id" in item and isinstance(item["chunk_id"], str)
