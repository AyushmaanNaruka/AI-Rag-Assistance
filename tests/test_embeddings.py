import importlib
from pathlib import Path

import numpy as np
import pytest


def _has(module: str) -> bool:
    try:
        importlib.import_module(module)
        return True
    except Exception:
        return False


def test_hashing_backend_deterministic(tmp_path: Path):
    from embeddings.embeddings import Embeddings, HashingBackend

    texts = ["hello", "world", "hello"]
    emb = Embeddings(backend=HashingBackend(dim=64), cache_dir=tmp_path)
    X = emb.embed(texts)
    assert X.shape == (3, 64)
    # Same input gives same vector
    assert np.allclose(X[0], X[2])
    # Different inputs produce different vectors (very likely)
    assert not np.allclose(X[0], X[1])


def test_cache_roundtrip(tmp_path: Path):
    from embeddings.embeddings import Embeddings, HashingBackend

    texts = ["alpha", "beta"]
    emb = Embeddings(backend=HashingBackend(dim=32), cache_dir=tmp_path)
    A = emb.embed(texts)
    # Second call should hit cache, yielding identical vectors
    B = emb.embed(texts)
    assert np.allclose(A, B)


def test_sentence_transformer_backend_shapes_offline(tmp_path: Path, monkeypatch):
    from embeddings.embeddings import Embeddings, SentenceTransformerBackend

    # Monkeypatch backend to avoid any network/model downloads
    class _FakeModel:
        def encode(self, texts, normalize_embeddings=True, convert_to_numpy=True):
            dim = 12
            arr = np.zeros((len(texts), dim), dtype=np.float32)
            for i, _ in enumerate(texts):
                arr[i, i % dim] = 1.0
            return arr

    def _fake_init(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
        self.model_name = model_name
        self.model = _FakeModel()

    monkeypatch.setattr(SentenceTransformerBackend, "__init__", _fake_init, raising=True)

    texts = ["test one", "test two"]
    be = SentenceTransformerBackend()  # uses fake init
    embs = Embeddings(backend=be, cache_dir=tmp_path).embed(texts)
    assert embs.shape == (2, 12)
    # Different rows should differ given our simple basis pattern
    assert not np.allclose(embs[0], embs[1])
