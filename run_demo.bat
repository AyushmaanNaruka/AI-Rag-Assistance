@echo off
REM cmd.exe demo runner (Windows). Prefer PowerShell .\run_demo.ps1 for better UX.

python -m scripts.run_demo
if errorlevel 1 (
  echo Demo failed with exit code %errorlevel%
  exit /b %errorlevel%
)
echo Smoke demo completed.
