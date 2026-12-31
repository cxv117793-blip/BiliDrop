@echo off
cd /d "%~dp0"
where pythonw >nul 2>nul
if errorlevel 1 (
  start "" python "%~dp0bili_downloader.py"
) else (
  start "" pythonw "%~dp0bili_downloader.py"
)
