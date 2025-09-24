echo "Smoke demo completed."
#!/usr/bin/env bash
set -euo pipefail

# Bash demo runner (use on WSL/macOS/Linux). On Windows, prefer PowerShell: ./run_demo.ps1

python -m scripts.run_demo
echo "Smoke demo completed."
