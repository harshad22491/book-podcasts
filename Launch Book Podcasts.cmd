@echo off
cd /d "%~dp0"
if exist "dist\Book Podcasts 0.2.0\Book Podcasts 0.2.0.exe" (
    start "" "dist\Book Podcasts 0.2.0\Book Podcasts 0.2.0.exe"
) else (
    start "" ".venv\Scripts\pythonw.exe" "app.py"
)
