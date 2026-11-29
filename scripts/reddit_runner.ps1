$ErrorActionPreference = "Continue"
$ProjectDir = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $ProjectDir ".venv\Scripts\python.exe"
$PosterPy   = Join-Path $ProjectDir "scripts\reddit_poster.py"
$LogFile    = Join-Path $ProjectDir "logs\reddit_auto.log"
$TaskName   = "CalmeAppart_RedditAuto"

# Decallage aleatoire supplementaire (30s a 15 min)
Start-Sleep -Seconds (Get-Random -Minimum 30 -Maximum 900)

& $VenvPython $PosterPy

# Replanifier entre 20h00 (1200 min) et 24h00 (1440 min)
$delayMin = Get-Random -Minimum 1200 -Maximum 1441
$nextRun  = (Get-Date).AddMinutes($delayMin)

try {
    $newTrigger = New-ScheduledTaskTrigger -Once -At $nextRun
    Set-ScheduledTask -TaskName $TaskName -Trigger $newTrigger | Out-Null
    $stamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $hours = [math]::Round($delayMin / 60.0, 2)
    Add-Content -Path $LogFile -Value "[$stamp] [SCHEDULE] Prochaine execution dans ${hours}h (le $($nextRun.ToString('dd/MM/yyyy HH:mm')))" -Encoding UTF8
} catch {
    $stamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    Add-Content -Path $LogFile -Value "[$stamp] [WARN] Replanification echouee : $_" -Encoding UTF8
}