param(
    [switch]$NoVenv
)

# Prefer project venv if present
if (-not $NoVenv -and (Test-Path .\.venv\Scripts\python.exe)) {
    $py = ".\.venv\Scripts\python.exe"
}
else {
    $py = "python"
}

& $py -m streamlit run ui/streamlit_app.py
