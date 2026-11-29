@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" "scripts\maintenance.py"
notepad "rapport_sante.txt"
