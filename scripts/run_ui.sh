#!/usr/bin/env bash
set -euo pipefail

PY=python
if [[ -x ./.venv/Scripts/python.exe ]]; then
  PY=./.venv/Scripts/python.exe
elif [[ -x ./.venv/bin/python ]]; then
  PY=./.venv/bin/python
fi

"$PY" -m streamlit run ui/streamlit_app.py
