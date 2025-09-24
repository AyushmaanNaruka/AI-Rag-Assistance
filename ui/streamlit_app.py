"""
Minimal Streamlit UI for the local agentic RAG flow.

Features:
- Upload PDFs or TXT files, or paste text to index
- Choose embeddings backend (hashing vs sentence-transformers)
- Choose vectorstore (auto/faiss/chroma/numpy) and optional persistence
- Ask a question and see the answer with sources and provenance

CPU-only, Windows-friendly. Heavy imports are lazy where possible.
"""
from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Dict, List, Optional

import streamlit as st

from config import Config, load_config
from utils.logging_config import setup_logging
from embeddings.embeddings import Embeddings, HashingBackend, SentenceTransformerBackend
from retrieval.retriever import Retriever
from vectorstore.factory import get_vectorstore, NumpyVectorStore


def _get_embeddings(use_hashing: bool, model_name: str, cache_dir: Path) -> Embeddings:
    if use_hashing:
        return Embeddings(backend=HashingBackend(dim=256), cache_dir=cache_dir)
    try:
        return Embeddings(backend=SentenceTransformerBackend(model_name), cache_dir=cache_dir)
    except Exception:
        # Fallback to hashing if sentence-transformers missing or model unavailable
        return Embeddings(backend=HashingBackend(dim=256), cache_dir=cache_dir)


def _ensure_store(store_kind: str, persist_path: Optional[str]):
    try:
        return get_vectorstore(store_kind if store_kind != "auto" else None, persist_path=persist_path)
    except Exception:
        # Fallback to in-memory NumPy store
        return NumpyVectorStore()


def _index_documents(emb: Embeddings, store, docs: List[Dict]) -> int:
    # docs: list of {id, text, metadata}
    texts = [d["text"] for d in docs]
    if not texts:
        return 0
    vectors = emb.embed(texts)
    for i, d in enumerate(docs):
        d["embedding"] = vectors[i]
    store.add_documents(docs)
    return len(docs)


def _ingest_uploaded_file(f) -> List[Dict]:
    name = f.name
    suffix = Path(name).suffix.lower()
    if suffix == ".pdf":
        from ingestion.pdf_reader import read_pdf  # lazy import

        # Save to a temp buffer file as read_pdf expects a path
        tmp_path = Path(st.session_state.get("_tmp_dir", ".")).joinpath(f"_st_upload_{name}")
        tmp_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path.write_bytes(f.getvalue())
        pages = read_pdf(tmp_path)
        docs = []
        for p in pages:
            docs.append(
                {
                    "id": f"{name}-p{p.page}",
                    "text": p.text or "",
                    "metadata": {"filename": name, "page": p.page, "total_pages": p.total_pages},
                }
            )
        return docs
    # Treat as text; each non-empty line as a chunk
    try:
        content = f.getvalue().decode("utf-8", errors="ignore")
    except Exception:
        content = f.read().decode("utf-8", errors="ignore")
    docs = []
    for i, line in enumerate(content.splitlines()):
        line = line.strip()
        if not line:
            continue
        docs.append({"id": f"{name}-{i}", "text": line, "metadata": {"filename": name, "line": i + 1}})
    return docs


def _render_sources(sources: List[Dict]):
    if not sources:
        st.info("No sources available.")
        return
    for i, s in enumerate(sources, start=1):
        with st.expander(f"Source {i} – score {s.get('score', 0):.3f}"):
            meta = s.get("metadata", {})
            st.write("Text:")
            st.write(s.get("text", ""))
            st.write("Metadata:")
            st.json(meta)



def main():
    st.set_page_config(page_title="Local Agentic RAG", layout="wide")
    st.title("Agentic RAG (Local, Zero-Budget)")
    st.caption("Upload PDFs or text, build a local index, and ask questions. CPU-only.")

    # Sidebar settings
    with st.sidebar:
        st.header("Settings")
        cfg = load_config()
        use_hashing = st.checkbox("Use hashing embeddings (offline)", value=True)
        embed_model = st.text_input("Embedding model", value=cfg.EMBEDDING_MODEL)
        store_kind = st.selectbox("Vectorstore backend", ["auto", "faiss", "chroma", "numpy"], index=0)
        persist_path = st.text_input("Persist path (Chroma)", value=cfg.PERSIST_PATH or "")
        top_k = st.slider("Top-K", 1, 10, cfg.TOP_K)
        verbose = st.checkbox("Verbose logs (INFO)", value=False)
        debug = st.checkbox("Debug logs (DEBUG)", value=False)
        if debug:
            setup_logging("DEBUG")
        elif verbose:
            setup_logging("INFO")
        else:
            setup_logging("WARNING")

        # Initialize/reinitialize store and embeddings on demand
        if "emb" not in st.session_state or st.button("Recreate embeddings"):
            cache_dir = Path(".cache/embeddings")
            cache_dir.mkdir(parents=True, exist_ok=True)
            st.session_state["emb"] = _get_embeddings(use_hashing, embed_model, cache_dir)

        if "store" not in st.session_state or st.button("Reset index (new store)"):
            st.session_state["store"] = _ensure_store(store_kind, persist_path or None)
            st.session_state["indexed_count"] = 0

    # Ingest & index section
    st.subheader("1) Ingest and Build Index")
    files = st.file_uploader("Upload PDFs or TXT files", type=["pdf", "txt"], accept_multiple_files=True)
    extra_text = st.text_area("Optional: Paste additional text (each line becomes a chunk)", height=100)

    # --- Load sample button ---
    sample_text = "Python is a programming language.\nSlack messages are short and to the point.\nEmails often have a subject and body."
    if st.button("Load sample doc"):
        # Clear previous index
        st.session_state["store"] = _ensure_store(store_kind, persist_path or None)
        st.session_state["indexed_count"] = 0
        docs = []
        for i, line in enumerate(sample_text.split("\n")):
            docs.append({"id": f"sample-{i}", "text": line, "metadata": {"source": "sample", "line": i + 1}})
        added = _index_documents(st.session_state["emb"], st.session_state["store"], docs)
        st.session_state["indexed_count"] = added
        st.success(f"Loaded and indexed {added} sample chunks.")

    if st.button("Index content"):
        docs: List[Dict] = []
        for f in files or []:
            docs.extend(_ingest_uploaded_file(f))
        if extra_text.strip():
            for i, line in enumerate(extra_text.splitlines()):
                line = line.strip()
                if not line:
                    continue
                docs.append({"id": f"pasted-{i}", "text": line, "metadata": {"source": "pasted"}})

        if not docs:
            st.warning("No documents to index.")
        else:
            added = _index_documents(st.session_state["emb"], st.session_state["store"], docs)
            st.session_state["indexed_count"] = st.session_state.get("indexed_count", 0) + added
            st.success(f"Indexed {added} chunks. Total: {st.session_state['indexed_count']}")

    # Query section
    st.subheader("2) Ask a Question")
    q = st.text_input("Your question")
    ask = st.button("Ask")
    if ask and q.strip():
        retriever = Retriever(embeddings=st.session_state["emb"], vectorstore=st.session_state["store"], top_k=top_k)
        res = retriever.retrieve(q, top_k=top_k)
        contexts = [
            {"text": r["text"], "metadata": r["metadata"], "chunk_id": r["chunk_id"], "score": r["score"], "vs_score": r.get("vs_score")}
            for r in res
        ]

        from agent.controller import decide_action  # lazy to avoid import cycles at startup
        from tools.summarizer import summarize_texts
        from tools.formatter import format_as_email, format_as_slack

        action, params = decide_action(q, contexts)
        if action == "clarify":
            answer = "Could you clarify your request?"
        elif action == "format_slack":
            summ = summarize_texts([c["text"] for c in contexts], length=params.get("length", "short"))
            answer = format_as_slack(summ, contexts)
        elif action == "format_email":
            summ = summarize_texts([c["text"] for c in contexts], length=params.get("length", "short"))
            answer = format_as_email(summ, contexts, subject=params.get("subject"))
        else:
            answer = summarize_texts([c["text"] for c in contexts], length=params.get("length", "short"))

        st.markdown("### Answer")
        st.write(answer)
        st.markdown(f"_Tool used_: `{action}`")

        st.markdown("### Sources")
        _render_sources(contexts)


if __name__ == "__main__":
    main()
