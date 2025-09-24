"""
What was failing previously: No centralized configuration or .env handling made behavior inconsistent across environments.
What this file provides: A small Config dataclass with dotenv-backed loader for embedding model, vectorstore backend, paths, and flags.
Commands to test this file: `pytest -q` (used indirectly by CLI/controller tests)

Explain like I'm 12:
This keeps our settings in one place so we don’t have to remember them everywhere.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

try:
    from dotenv import load_dotenv  # type: ignore
except Exception:
    def load_dotenv(*args, **kwargs):  # type: ignore
        return False


@dataclass
class Config:
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    VECTORSTORE_BACKEND: str = "auto"  # auto|faiss|chroma|numpy
    PERSIST_PATH: Optional[str] = None
    TOP_K: int = 4
    SUMMARIZER_MODEL: Optional[str] = None
    USE_OPTIONAL_LLM: bool = False
    OPTIONAL_LLM_PREFERENCE: str = "auto"  # gpt4all|llama_cpp|auto
    USE_HASHING_BACKEND: bool = False  # Force hashing backend for offline/CI


def load_config() -> Config:
    """Load config from environment variables (via .env) with sensible defaults."""
    load_dotenv()
    cfg = Config(
        EMBEDDING_MODEL=os.getenv("EMBEDDING_MODEL", Config.EMBEDDING_MODEL),
        VECTORSTORE_BACKEND=os.getenv("VECTORSTORE_BACKEND", Config.VECTORSTORE_BACKEND),
        PERSIST_PATH=os.getenv("PERSIST_PATH", None),
        TOP_K=int(os.getenv("TOP_K", str(Config.TOP_K))),
        SUMMARIZER_MODEL=os.getenv("SUMMARIZER_MODEL", None),
        USE_OPTIONAL_LLM=os.getenv("USE_OPTIONAL_LLM", "false").lower() in {"1", "true", "yes"},
        OPTIONAL_LLM_PREFERENCE=os.getenv("OPTIONAL_LLM_PREFERENCE", Config.OPTIONAL_LLM_PREFERENCE),
        USE_HASHING_BACKEND=os.getenv("RAG_USE_HASHING", "false").lower() in {"1", "true", "yes"},
    )
    return cfg


__all__ = ["Config", "load_config"]
