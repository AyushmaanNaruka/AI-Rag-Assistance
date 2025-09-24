<#
Guide to install optional native build tools (Windows) for heavy packages.

Original error context:
- ERROR: Could not build wheels for llama-cpp-python, chroma-hnswlib
- CMake Error ... 'nmake' ... Microsoft Visual C++ 14.0 or greater is required.

Why this exists:
- By default, we avoid native builds. If you choose to enable them, follow these steps.

Steps:
1) Install Microsoft Visual C++ Build Tools (choose "Desktop development with C++"):
   - https://visualstudio.microsoft.com/visual-cpp-build-tools/
   - Ensure components: MSVC, Windows SDK, CMake, and MSBuild Tools.
2) Install CMake if not included: https://cmake.org/download/
3) Re-open a new Developer PowerShell so tools are on PATH.
4) In your venv, run: pip install -r optional-requirements.txt

Verification commands:
- cmake --version
- cl
- nmake -?

Note: Some wheels may exist prebuilt on certain Python/OS versions; if so, no compilation occurs.
#>

Write-Host "This script is documentation only. Open it and follow the steps above." -ForegroundColor Yellow
