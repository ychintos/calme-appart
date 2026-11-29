@echo off
powershell -NoProfile -Command "Enable-ScheduledTask -TaskName 'CalmeAppart_RedditAuto' | Out-Null; Write-Host '[OK] Automatisation Reddit reactivee.' -ForegroundColor Green"
pause
