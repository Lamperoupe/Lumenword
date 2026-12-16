@echo off
setlocal
cd /d "%~dp0\.."

taskkill /F /IM LumenWord.exe >nul 2>&1

echo [1/3] Generating Windows icon...
".venv\Scripts\python.exe" packaging\generate_icons.py
if errorlevel 1 exit /b 1

echo [2/3] Building LumenWord for Windows (PyInstaller)...
".venv\Scripts\pyinstaller.exe" --noconfirm --clean packaging\LumenWord.spec
if errorlevel 1 exit /b 1

echo [3/3] Creating portable ZIP release...
powershell -NoProfile -Command "Compress-Archive -Path 'dist\LumenWord\*' -DestinationPath 'dist\LumenWord-Windows-x64.zip' -Force"

echo.
echo [DONE] Windows package ready:
echo   Folder: dist\LumenWord\LumenWord.exe
echo   ZIP:    dist\LumenWord-Windows-x64.zip
endlocal
