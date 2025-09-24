"""
What was failing previously: No command-line interface to orchestrate ingest, indexing, querying, and demo.
What this file provides: A Typer CLI with ingest/build-index/query/run-demo using our modules, Windows-friendly and CPU-only by default.
Commands to test this file: `pytest -q tests/test_cli.py` or run `python -m cli --help`.

Explain like I'm 12:
This is a remote control for the app—you press buttons like ingest or query.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import List, Optional

import typer

from config import Config, load_config
from embeddings.embeddings import Embeddings, HashingBackend, SentenceTransformerBackend
from retrieval.retriever import Retriever
from utils.logging_config import setup_logging
from vectorstore.factory import get_vectorstore

app = typer.Typer(add_completion=False, no_args_is_help=True)


def _get_embeddings(cfg: Config, cache_dir: Path) -> Embeddings:
    if cfg.USE_HASHING_BACKEND:
        logging.info("Using hashing embeddings backend (offline/CI mode)")
        return Embeddings(backend=HashingBackend(dim=256), cache_dir=cache_dir)
    # Try ST backend
    try:
        return Embeddings(backend=SentenceTransformerBackend(cfg.EMBEDDING_MODEL), cache_dir=cache_dir)
    except Exception as exc:
        logging.info("SentenceTransformer failed (%s); using hashing backend", exc)
        return Embeddings(backend=HashingBackend(dim=256), cache_dir=cache_dir)


@app.callback()
def main(verbose: bool = typer.Option(False, "--verbose", help="INFO level logging"), debug: bool = typer.Option(False, "--debug", help="DEBUG level logging")):
    level = "DEBUG" if debug else ("INFO" if verbose else "WARNING")
    setup_logging(level)


@app.command()
def ingest(path: str = typer.Option(..., "--path", help="Path to PDF file")):
    """Extract text per page; prints json count and a small preview."""
    # Lazy import to avoid pulling pdfplumber when CLI help is invoked
    from ingestion.pdf_reader import read_pdf  # noqa: WPS433

    pages = read_pdf(path)
    typer.echo(json.dumps({"pages": len(pages), "sample": pages[0].text[:120] if pages else ""}))


@app.command("build-index")
def build_index(
    docs: str = typer.Option(..., "--docs", help="Path to folder with text files to index (one chunk per line)"),
    persist: Optional[str] = typer.Option(None, "--persist", help="Optional persistence path for vectorstore"),
):
    """Index text files into the vector store (each line = a chunk)."""
    cfg = load_config()
    cache_dir = Path(".cache/embeddings"); cache_dir.mkdir(parents=True, exist_ok=True)
    emb = _get_embeddings(cfg, cache_dir)
    store = get_vectorstore(cfg.VECTORSTORE_BACKEND if cfg.VECTORSTORE_BACKEND != "auto" else None, persist_path=persist or cfg.PERSIST_PATH)

    def gen_docs() -> List[dict]:
        items: List[dict] = []
        for txtf in Path(docs).glob("**/*.txt"):
            for i, line in enumerate(txtf.read_text(encoding="utf-8").splitlines()):
                if not line.strip():
                    continue
                vec = emb.embed([line])[0]
                items.append({"id": f"{txtf.name}-{i}", "text": line, "metadata": {"filename": txtf.name, "line": i + 1}, "embedding": vec})
        return items

    items = gen_docs()
    store.add_documents(items)
    typer.echo(json.dumps({"indexed": len(items)}))


@app.command()
def query(
    q: str = typer.Option(..., "--q", help="Query text"),
    mode: str = typer.Option("summary", "--mode", help="summary|slack|email"),
    topk: int = typer.Option(4, "--topk", help="Top-k results"),
):
    """Query the vector store and print JSON results (answer, tool_used, sources)."""
    from agent.controller import decide_action  # lazy import to avoid cycles
    from tools.summarizer import summarize_texts
    from tools.formatter import format_as_email, format_as_slack

    cfg = load_config()
    cache_dir = Path(".cache/embeddings"); cache_dir.mkdir(parents=True, exist_ok=True)
    emb = _get_embeddings(cfg, cache_dir)
    store = get_vectorstore(cfg.VECTORSTORE_BACKEND if cfg.VECTORSTORE_BACKEND != "auto" else None, persist_path=cfg.PERSIST_PATH)
    retriever = Retriever(embeddings=emb, vectorstore=store, top_k=cfg.TOP_K)

    res = retriever.retrieve(q, top_k=topk)
    contexts = [{"text": r["text"], "metadata": r["metadata"], "chunk_id": r["chunk_id"], "score": r["score"]} for r in res]

    action, params = decide_action(q, contexts)
    sources = contexts
    if action == "clarify":
        output = {"answer": "Could you clarify your request?", "tool_used": action, "sources": sources}
    elif action == "format_slack":
        summ = summarize_texts([c["text"] for c in contexts], length=params.get("length", "short"))
        formatted = format_as_slack(summ, sources)
        output = {"answer": formatted, "tool_used": action, "sources": sources}
    elif action == "format_email":
        summ = summarize_texts([c["text"] for c in contexts], length=params.get("length", "short"))
        formatted = format_as_email(summ, sources, subject=params.get("subject"))
        output = {"answer": formatted, "tool_used": action, "sources": sources}
    else:  # summarize
        summ = summarize_texts([c["text"] for c in contexts], length=params.get("length", "short"))
        output = {"answer": summ, "tool_used": action, "sources": sources}

    typer.echo(json.dumps(output))


@app.command("run-demo")
def run_demo():
    import runpy

    runpy.run_module("scripts.run_demo", run_name="__main__")


@app.command("ingest-pdf-to-txt")
def ingest_pdf_to_txt(
    path: str = typer.Option(..., "--path", help="Path to PDF file"),
    out: Optional[str] = typer.Option(None, "--out", help="Output .txt path (default: <pdfname>.txt)"),
):
    """Convert a PDF to a .txt file with one page per line (preserving order)."""
    from ingestion.pdf_reader import read_pdf  # lazy import

    pages = read_pdf(path)
    out_path = Path(out) if out else Path(path).with_suffix(".txt")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="\n") as f:
        for rec in pages:
            line = rec.text.replace("\r\n", " ").replace("\n", " ").strip()
            f.write(line + "\n")
    typer.echo(str(out_path))


if __name__ == "__main__":
    app()
