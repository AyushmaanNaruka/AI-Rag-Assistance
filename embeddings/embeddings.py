from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Protocol

import numpy as np


class EmbeddingBackend(Protocol):
    def embed(self, texts: List[str]) -> np.ndarray:
        ...


def _safe_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class HashingBackend:
    """Pure-Python fallback embeddings backend using hashing projections.

    Not semantically meaningful, but deterministic and fast with no external deps.
    Useful for offline tests and environments without model downloads.
    """

    def __init__(self, dim: int = 256) -> None:
        self.dim = dim

    def embed(self, texts: List[str]) -> np.ndarray:
        vecs = np.zeros((len(texts), self.dim), dtype=np.float32)
        for i, t in enumerate(texts):
            h = hashlib.blake2b(t.encode("utf-8"), digest_size=32).digest()
            # Expand/cycle bytes to dim
            arr = np.frombuffer(h, dtype=np.uint8).astype(np.float32)
            reps = int(np.ceil(self.dim / arr.shape[0]))
            tiled = np.tile(arr, reps)[: self.dim]
            # Center and normalize
            v = (tiled - 127.5) / 127.5
            n = np.linalg.norm(v)
            if n > 0:
                v = v / n
            vecs[i] = v
        return vecs


class SentenceTransformerBackend:
    """SentenceTransformers backend (optional dependency)."""

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2") -> None:
        from sentence_transformers import SentenceTransformer  # type: ignore

        self.model_name = model_name
        self.model = SentenceTransformer(model_name, device="cpu")

    def embed(self, texts: List[str]) -> np.ndarray:
        embs = self.model.encode(texts, normalize_embeddings=True, convert_to_numpy=True)
        return embs.astype(np.float32)


@dataclass
class Embeddings:
    backend: EmbeddingBackend
    cache_dir: Optional[Path] = None

    def __post_init__(self) -> None:
        if isinstance(self.cache_dir, (str, os.PathLike)):
            self.cache_dir = Path(self.cache_dir)
        if self.cache_dir:
            self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _cache_path(self, text: str) -> Optional[Path]:
        if not self.cache_dir:
            return None
        h = _safe_hash(text)
        return self.cache_dir / f"emb-{h}.json"

    def _read_cache(self, text: str) -> Optional[np.ndarray]:
        p = self._cache_path(text)
        if not p or not p.exists():
            return None
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            arr = np.array(data.get("v", []), dtype=np.float32)
            return arr if arr.size > 0 else None
        except Exception:
            return None

    def _write_cache(self, text: str, vec: np.ndarray) -> None:
        p = self._cache_path(text)
        if not p:
            return
        try:
            payload = {"v": vec.astype(float).tolist()}
            p.write_text(json.dumps(payload), encoding="utf-8")
        except Exception:
            pass

    def embed(self, texts: List[str]) -> np.ndarray:
        # Attempt per-text cache for simplicity
        out: List[np.ndarray] = []
        to_compute_idx: List[int] = []
        to_compute_texts: List[str] = []

        for i, t in enumerate(texts):
            cached = self._read_cache(t)
            if cached is not None and cached.size > 0:
                out.append(cached)
            else:
                out.append(None)  # type: ignore[arg-type]
                to_compute_idx.append(i)
                to_compute_texts.append(t)

        if to_compute_texts:
            new_vecs = self.backend.embed(to_compute_texts)
            for j, idx in enumerate(to_compute_idx):
                out[idx] = new_vecs[j]
                self._write_cache(texts[idx], new_vecs[j])

        # Stack
        return np.vstack(out).astype(np.float32)
