@echo off
setlocal
set "PYTHONUTF8=1"
where gh >nul 2>nul
if errorlevel 1 (
    echo Install GitHub CLI first: https://cli.github.com/
    goto failed
)
where py >nul 2>nul
if not errorlevel 1 (
    py -3 -c "import sys; raise SystemExit(sys.version_info < (3, 10))"
    if errorlevel 1 goto python_missing
    py -3 "%~dp0hub.py" setup %*
) else (
    where python >nul 2>nul
    if errorlevel 1 goto python_missing
    python -c "import sys; raise SystemExit(sys.version_info < (3, 10))"
    if errorlevel 1 goto python_missing
    python "%~dp0hub.py" setup %*
)
if errorlevel 1 goto failed
if not defined AI_MEMORY_HUB_NONINTERACTIVE pause
exit /b 0
:python_missing
echo Install Python 3.10+ first: https://www.python.org/downloads/
:failed
if not defined AI_MEMORY_HUB_NONINTERACTIVE pause
exit /b 1
