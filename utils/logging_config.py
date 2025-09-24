"""
What was failing previously: Ad-hoc logging made it hard to debug and triage issues.
What this file provides: A single setup_logging() helper to set level, console formatter, and optional rotating file output.
Commands to test this file: `pytest -q` (indirect); or import and call in a REPL.

Explain like I'm 12:
This turns on lights so we can see what the app is doing.
"""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from typing import Optional


def setup_logging(level: str = "INFO", log_file: Optional[str] = None) -> None:
    """Configure root logging with console + optional rotating file handler.

    Use level strings: DEBUG, INFO, WARNING, ERROR.
    """
    lvl = getattr(logging, level.upper(), logging.INFO)
    root = logging.getLogger()
    root.setLevel(lvl)

    # Clear existing handlers to avoid duplicate logs in tests
    for h in list(root.handlers):
        root.removeHandler(h)

    fmt = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    ch = logging.StreamHandler()
    ch.setLevel(lvl)
    ch.setFormatter(fmt)
    root.addHandler(ch)

    if log_file:
        fh = RotatingFileHandler(log_file, maxBytes=1_000_000, backupCount=2)
        fh.setLevel(lvl)
        fh.setFormatter(fmt)
        root.addHandler(fh)


__all__ = ["setup_logging"]
