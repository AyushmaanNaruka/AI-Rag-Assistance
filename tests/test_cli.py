from __future__ import annotations

import json
import os
import subprocess
import sys


def run_cli(args: list[str], env: dict | None = None) -> subprocess.CompletedProcess[str]:
    e = os.environ.copy()
    # Force UTF-8 so help output with unicode doesn't break on Windows codepages
    e.setdefault("PYTHONUTF8", "1")
    e.setdefault("PYTHONIOENCODING", "utf-8")
    if env:
        e.update(env)
    return subprocess.run(
        [sys.executable, "-m", "cli", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
        env=e,
    )


def test_cli_help_works():
    proc = run_cli(["--help"])
    assert proc.returncode == 0, proc.stderr
    assert "Usage" in proc.stdout or "Commands" in proc.stdout


def test_cli_query_on_empty_index_clarify():
    # Force hashing backend to avoid downloading sentence-transformers in CI
    env = {"RAG_USE_HASHING": "1"}
    proc = run_cli(["query", "--q", "what is this project?"], env=env)
    assert proc.returncode == 0, f"stderr={proc.stderr}\nstdout={proc.stdout}"
    data = json.loads(proc.stdout.strip())
    assert data["tool_used"] == "clarify"
    assert "sources" in data
