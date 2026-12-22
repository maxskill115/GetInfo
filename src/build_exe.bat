@echo off
setlocal
cd /d "%~dp0"
title GetInfo builder

rem Build tu thu muc src\ va xuat ban build sang ..\release\GetInfo\
set "PY_CMD="
where python >nul 2>nul && set "PY_CMD=python"
if not defined PY_CMD (
    where py >nul 2>nul && set "PY_CMD=py -3"
)
if not defined PY_CMD (
    echo [GetInfo] Python was not found. Install Python 3.10+ first.
    pause
    exit /b 1
)

echo [GetInfo] Installing build dependencies...
%PY_CMD% -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto :fail

if exist "build" rmdir /s /q "build"
mkdir "build"

rem Luu y: khi dung --specpath, duong dan -icon/-add-data phai la duong dan tuyet doi.
echo [GetInfo] Building GetInfo.exe with PyInstaller...
%PY_CMD% -m PyInstaller --noconfirm --clean --windowed --name GetInfo ^
    --distpath "..\release" ^
    --workpath "build" ^
    --specpath "build" ^
    --icon "%CD%\assets\getinfo.ico" ^
    --add-data "%CD%\getinfo\collector.ps1;getinfo" ^
    --collect-all reportlab ^
    --hidden-import PIL._tkinter_finder ^
    main.py
if errorlevel 1 goto :fail

rmdir /s /q "build"

echo.
echo [GetInfo] Build finished: ..\release\GetInfo\GetInfo.exe
pause
exit /b 0

:fail
echo.
echo [GetInfo] Build failed. See the messages above.
pause
exit /b 1
