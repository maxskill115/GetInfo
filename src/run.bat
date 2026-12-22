@echo off
setlocal
cd /d "%~dp0"
title GetInfo launcher

rem --- Find a Python interpreter: prefer "python" on PATH, fall back to the "py" launcher ---
set "PY_CMD="
set "PYW_CMD="
where python >nul 2>nul && set "PY_CMD=python"
where pythonw >nul 2>nul && set "PYW_CMD=pythonw"
if not defined PY_CMD (
    where py >nul 2>nul && (set "PY_CMD=py -3" & set "PYW_CMD=pyw -3")
)
if not defined PY_CMD (
    echo [GetInfo] Python was not found.
    echo Install Python 3.10 or newer from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH" during setup.
    pause
    exit /b 1
)

rem --- Install dependencies on first run ---
%PY_CMD% -c "import PySide6, psutil, reportlab, PIL" >nul 2>nul
if errorlevel 1 (
    echo [GetInfo] Installing required packages ^(PySide6, psutil, reportlab, pillow^)...
    %PY_CMD% -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [GetInfo] Dependency installation failed.
        echo Run manually: python -m pip install -r requirements.txt
        pause
        exit /b 1
    )
)

rem --- Launch without a console window when possible ---
if defined PYW_CMD (
    start "" %PYW_CMD% "%~dp0main.py"
) else (
    %PY_CMD% "%~dp0main.py"
)
exit /b 0
