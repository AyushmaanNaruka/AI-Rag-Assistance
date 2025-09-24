param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Args
)

# Change to repo root (parent of scripts folder)
$repoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $repoRoot
try {
    $venvPy = Join-Path $repoRoot ".venv/Scripts/python.exe"
    if (Test-Path $venvPy) {
        & $venvPy -m pytest @Args
    }
    else {
        Write-Host "No .venv detected at $repoRoot\.venv. Using system Python."
        Write-Host "Tip: Activate venv first: .\\.venv\\Scripts\\Activate.ps1"
        python -m pytest @Args
    }
}
finally {
    Pop-Location
}
