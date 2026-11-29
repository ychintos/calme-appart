@echo off
powershell -NoProfile -Command "Disable-ScheduledTask -TaskName 'CalmeAppart_RedditAuto' | Out-Null; Write-Host '[OK] Automatisation Reddit en pause.' -ForegroundColor Yellow"
pause
