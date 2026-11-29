@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" "scripts\reddit_poster.py" --dry-run
pause
