@echo off
cd /d "%~dp0"
if exist "dist\Book Podcasts 0.1.1\Book Podcasts 0.1.1.exe" (
    start "" "dist\Book Podcasts 0.1.1\Book Podcasts 0.1.1.exe"
) else (
    start "" ".venv\Scripts\pythonw.exe" "app.py"
)
