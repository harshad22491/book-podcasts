@echo off
cd /d "%~dp0"
set /p VERSION=<version.txt
set "APP=dist\Book Podcasts %VERSION%\Book Podcasts %VERSION%.exe"
if exist "%APP%" (
    start "" "%APP%"
) else (
    start "" ".venv\Scripts\pythonw.exe" "app.py"
)
