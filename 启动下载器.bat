@echo off
cd /d "%~dp0"
if exist "%~dp0BiliDrop.exe" (
  start "" "%~dp0BiliDrop.exe"
  exit /b 0
)
where pythonw >nul 2>nul
if errorlevel 1 (
  start "" python "%~dp0web_app.py"
) else (
  start "" pythonw "%~dp0web_app.py"
)
