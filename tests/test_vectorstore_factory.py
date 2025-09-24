import importlib
import sys
from typing import List

import numpy as np
import pytest


def _has(module: str) -> bool:
    try:
        importlib.import_module(module)
        return True
    except Exception:
        return False


def _make_docs(n: int = 5, dim: int = 8):
    docs = []
    for i in range(n):
        emb = np.random.RandomState(i).randn(dim).astype(np.float32)
        docs.append({
            "id": f"d{i}",
            "embedding": emb,
            "text": f"text {i}",
            "metadata": {"i": i},
        })
    return docs


def test_numpy_fallback_when_no_faiss():
    # Force import state check: we won't uninstall faiss if present, so only run when faiss is missing
    if _has("faiss") or _has("faiss_cpu") or _has("faiss-cpu"):
        pytest.skip("FAISS is installed in this environment; skip pure fallback test")

    from vectorstore.factory import get_vectorstore, NumpyVectorStore

    store = get_vectorstore()
    assert isinstance(store, NumpyVectorStore)

    docs = _make_docs(n=4, dim=8)
    store.add_documents(docs)
    q = docs[0]["embedding"]
    res = store.query(q, top_k=2)
    assert len(res) >= 1
    assert res[0]["id"] in {d["id"] for d in docs}


@pytest.mark.skipif(not (_has("faiss") or _has("faiss_cpu") or _has("faiss-cpu")), reason="FAISS not installed")
def test_faiss_path_if_available():
    from vectorstore.factory import get_vectorstore, FaissVectorStore

    store = get_vectorstore()
    # Depending on implementation, we may get a lazy wrapper subclass; isinstance check via base class name
    assert isinstance(store, FaissVectorStore) or store.__class__.__name__.lower().endswith("faiss")

    docs = _make_docs(n=6, dim=16)
    store.add_documents(docs)
    q = docs[0]["embedding"]
    res = store.query(q, top_k=3)
    assert len(res) > 0
    ids: List[str] = [r["id"] for r in res]
    assert any(i in ids for i in ["d0", "d1", "d2"])  # sanity


def test_chroma_requested_but_missing():
    if _has("chromadb"):
        pytest.skip("Chroma is installed in this environment; skipping missing-dep test")
    from vectorstore.factory import get_vectorstore

    with pytest.raises(RuntimeError) as ei:
        get_vectorstore("chroma", persist_path=None)
    assert "chromadb" in str(ei.value)
