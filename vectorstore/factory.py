"""
What was failing previously: There was no runtime vector store selection; native builds could fail on Windows by default.
What this file does: Provides a small interface and a factory that prefers FAISS, supports optional Chroma, and falls back to a pure NumPy index.
Commands to test this file: `pytest -q tests/test_vectorstore_factory.py`

Explain like I'm 12:
We need a smart box to remember text as numbers. If the fancy box isn't there, we use a simpler box that still works.
"""
from __future__ import annotations

import importlib
import logging
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Protocol, Tuple

import numpy as np

logger = logging.getLogger(__name__)


class VectorStoreInterface(Protocol):
    """Tiny protocol describing the methods we need from a vector store.

    Methods:
        add_documents(docs): Add a list of documents with fields:
            - "id": str (unique id for the chunk)
            - "embedding": np.ndarray (1D)
            - "text": str
            - "metadata": Dict[str, Any]
        query(query_embedding, top_k): Return a list of results, each a dict:
            {"id", "text", "metadata", "score"} where score is distance/similarity.
    """

    def add_documents(self, docs: List[Dict[str, Any]]) -> None:
        ...

    def query(self, query_embedding: np.ndarray, top_k: int) -> List[Dict[str, Any]]:
        ...


# --------------------------- NumPy fallback store --------------------------- #


@dataclass
class _NumpyRecord:
    id: str
    embedding: np.ndarray
    text: str
    metadata: Dict[str, Any]


class NumpyVectorStore:
    """Pure NumPy cosine-similarity index as a last-resort fallback.

    This avoids any native builds and works on all platforms. It's not as fast or
    feature-rich as FAISS/Chroma but is reliable for tests and small demos.
    """

    def __init__(self) -> None:
        self._records: List[_NumpyRecord] = []
        self._matrix: Optional[np.ndarray] = None
        self._ids: List[str] = []

    def add_documents(self, docs: List[Dict[str, Any]]) -> None:
        for d in docs:
            emb = np.asarray(d["embedding"], dtype=np.float32).reshape(-1)
            self._records.append(
                _NumpyRecord(id=str(d["id"]), embedding=emb, text=str(d["text"]), metadata=dict(d.get("metadata", {})))
            )
        # Build/update dense matrix for fast batched similarity
        self._matrix = np.vstack([r.embedding for r in self._records]) if self._records else None
        self._ids = [r.id for r in self._records]

    def query(self, query_embedding: np.ndarray, top_k: int) -> List[Dict[str, Any]]:
        if self._matrix is None or not self._records:
            return []
        q = np.asarray(query_embedding, dtype=np.float32).reshape(1, -1)
        # Cosine similarity: (A.B)/(||A||*||B||)
        a = self._matrix
        denom = (np.linalg.norm(a, axis=1, keepdims=True) * np.linalg.norm(q))
        denom[denom == 0.0] = 1.0
        sims = (a @ q.T).ravel() / denom.ravel()
        idx = np.argsort(-sims)[:top_k]
        results: List[Dict[str, Any]] = []
        for i in idx:
            r = self._records[int(i)]
            results.append({"id": r.id, "text": r.text, "metadata": r.metadata, "score": float(sims[int(i)])})
        return results


# ----------------------------- FAISS adapter ------------------------------- #


class FaissVectorStore:
    """A minimal FAISS wrapper implementing VectorStoreInterface.

    Requires faiss-cpu (optional). If import fails, the factory should not build
    this and instead choose another backend.
    """

    def __init__(self, dim: int) -> None:
        import faiss  # type: ignore

        self.faiss = faiss
        self.dim = dim
        self.index = faiss.IndexFlatIP(dim)  # inner product for cosine with normalized vectors
        self._meta: Dict[int, Tuple[str, str, Dict[str, Any]]] = {}  # idx -> (id, text, metadata)
        self._next = 0

    def add_documents(self, docs: List[Dict[str, Any]]) -> None:
        vectors = []
        for d in docs:
            emb = np.asarray(d["embedding"], dtype=np.float32).reshape(-1)
            # Normalize to make inner product equivalent to cosine sim
            norm = np.linalg.norm(emb)
            if norm > 0:
                emb = emb / norm
            vectors.append(emb)
            self._meta[self._next] = (str(d["id"]), str(d["text"]), dict(d.get("metadata", {})))
            self._next += 1
        if vectors:
            mat = np.vstack(vectors).astype(np.float32)
            self.index.add(mat)

    def query(self, query_embedding: np.ndarray, top_k: int) -> List[Dict[str, Any]]:
        if self.index.ntotal == 0:
            return []
        q = np.asarray(query_embedding, dtype=np.float32).reshape(1, -1)
        norm = np.linalg.norm(q)
        if norm > 0:
            q = q / norm
        D, I = self.index.search(q, top_k)
        results: List[Dict[str, Any]] = []
        for dist, idx in zip(D[0], I[0]):
            if idx == -1:
                continue
            _id, text, meta = self._meta.get(int(idx), ("", "", {}))
            results.append({"id": _id, "text": text, "metadata": meta, "score": float(dist)})
        return results


# ----------------------------- Chroma adapter ------------------------------ #


class ChromaVectorStore:
    """A minimal Chroma wrapper implementing VectorStoreInterface.

    Requires chromadb (and optionally hnswlib). The factory ensures imports are
    available; otherwise it will raise with instructions to install optional deps.
    """

    def __init__(self, persist_path: Optional[str] = None) -> None:
        import chromadb  # type: ignore

        self.client = chromadb.Client(chromadb.config.Settings(persist_directory=persist_path))
        self.collection = self.client.get_or_create_collection(name="rag_chunks")

    def add_documents(self, docs: List[Dict[str, Any]]) -> None:
        ids = [str(d["id"]) for d in docs]
        texts = [str(d["text"]) for d in docs]
        metas = [dict(d.get("metadata", {})) for d in docs]
        embs = [np.asarray(d["embedding"], dtype=float).tolist() for d in docs]
        self.collection.add(ids=ids, documents=texts, metadatas=metas, embeddings=embs)

    def query(self, query_embedding: np.ndarray, top_k: int) -> List[Dict[str, Any]]:
        q = np.asarray(query_embedding, dtype=float).reshape(1, -1).tolist()
        res = self.collection.query(query_embeddings=q, n_results=top_k)
        results: List[Dict[str, Any]] = []
        for _id, doc, meta, dist in zip(res.get("ids", [[]])[0], res.get("documents", [[]])[0], res.get("metadatas", [[]])[0], res.get("distances", [[]])[0]):
            results.append({"id": _id, "text": doc, "metadata": meta or {}, "score": float(dist)})
        return results


# ------------------------------- Factory API ------------------------------- #


def _is_available(module: str) -> bool:
    try:
        importlib.import_module(module)
        return True
    except Exception:
        return False


def get_vectorstore(store_name: Optional[str] = None, persist_path: Optional[str] = None) -> VectorStoreInterface:
    """Return a vector store adapter based on availability and preference.

    Selection logic:
    - If store_name == "chroma": try chromadb; if missing, raise descriptive error.
    - Otherwise (default): try faiss-cpu; if unavailable, fall back to NumpyVectorStore.

    Args:
        store_name: Explicit store preference ("faiss", "chroma"). None -> auto.
        persist_path: Optional path for Chroma persistence.

    Returns:
        An instance implementing VectorStoreInterface.

    Raises:
        RuntimeError: If chroma explicitly requested but not installed.
    """

    name = (store_name or "faiss").lower()
    if name == "chroma":
        if not _is_available("chromadb"):
            raise RuntimeError(
                "Chroma requested, but 'chromadb' is not installed. Install optional dependencies via 'pip install -r optional-requirements.txt'. On Windows, see scripts/install_optional_tools.ps1 for build tools if needed."
            )
        logger.info("Using Chroma vector store%s", f" (persist: {persist_path})" if persist_path else "")
        return ChromaVectorStore(persist_path=persist_path)

    # Default path: FAISS if present; else NumPy fallback
    if _is_available("faiss") or _is_available("faiss_cpu") or _is_available("faiss-cpu"):
        try:
            import faiss  # type: ignore

            # We cannot infer dim here; the adapter will grow as docs are added.
            # Start with a dummy dim and create index lazily. Simpler approach: capture dim on first add.
            # For simplicity, we delay the adapter creation until first add; but here we need an object now.
            # We'll implement a small wrapper that sets up the FAISS index on first add based on embedding dims.

            class _LazyFaiss(FaissVectorStore):
                def __init__(self) -> None:
                    self.faiss = faiss
                    self.index = None
                    self.dim = None
                    self._meta: Dict[int, Tuple[str, str, Dict[str, Any]]] = {}
                    self._next = 0

                def add_documents(self, docs: List[Dict[str, Any]]) -> None:  # type: ignore[override]
                    vectors = []
                    for d in docs:
                        emb = np.asarray(d["embedding"], dtype=np.float32).reshape(-1)
                        if self.dim is None:
                            self.dim = emb.shape[0]
                            self.index = self.faiss.IndexFlatIP(self.dim)
                        # normalize for cosine
                        n = np.linalg.norm(emb)
                        if n > 0:
                            emb = emb / n
                        vectors.append(emb)
                        self._meta[self._next] = (str(d["id"]), str(d["text"]), dict(d.get("metadata", {})))
                        self._next += 1
                    if vectors:
                        mat = np.vstack(vectors).astype(np.float32)
                        self.index.add(mat)  # type: ignore[union-attr]

                def query(self, query_embedding: np.ndarray, top_k: int) -> List[Dict[str, Any]]:  # type: ignore[override]
                    if self.index is None or self.index.ntotal == 0:  # type: ignore[union-attr]
                        return []
                    q = np.asarray(query_embedding, dtype=np.float32).reshape(1, -1)
                    n = np.linalg.norm(q)
                    if n > 0:
                        q = q / n
                    D, I = self.index.search(q, top_k)  # type: ignore[union-attr]
                    results: List[Dict[str, Any]] = []
                    for dist, idx in zip(D[0], I[0]):
                        if idx == -1:
                            continue
                        _id, text, meta = self._meta.get(int(idx), ("", "", {}))
                        results.append({"id": _id, "text": text, "metadata": meta, "score": float(dist)})
                    return results

            logger.info("Using FAISS vector store")
            return _LazyFaiss()
        except Exception as e:  # pragma: no cover - defensive
            logger.warning("FAISS import detected but failed to initialize: %s; falling back to NumPy store", e)
            return NumpyVectorStore()

    logger.info("Using NumPy fallback vector store")
    return NumpyVectorStore()


__all__ = [
    "VectorStoreInterface",
    "NumpyVectorStore",
    "FaissVectorStore",
    "ChromaVectorStore",
    "get_vectorstore",
]
