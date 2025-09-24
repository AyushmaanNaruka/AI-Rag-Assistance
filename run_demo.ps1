<#
PowerShell demo runner (Windows-friendly)

Original issue fixed:
- Using a Bash-style heredoc in PowerShell caused errors like:
	The '<' operator is reserved for future use

Fix:
- Call a Python module entrypoint instead of inline code.

Developer note:
- Ensure your venv is activated, then run:
	.\run_demo.ps1
#>

$ErrorActionPreference = 'Stop'

$repoRoot = $PSScriptRoot
$venvPy = Join-Path $repoRoot ".venv/Scripts/python.exe"

if (Test-Path $venvPy) {
    & $venvPy -m scripts.run_demo
}
else {
    Write-Host "No .venv detected at $repoRoot\.venv. Using system Python."
    Write-Host "Tip: Activate venv first: .\\.venv\\Scripts\\Activate.ps1"
    python -m scripts.run_demo
}

if ($LASTEXITCODE -ne 0) {
    Write-Error "Demo failed with exit code $LASTEXITCODE"
    exit $LASTEXITCODE
}
Write-Host "Smoke demo completed."
