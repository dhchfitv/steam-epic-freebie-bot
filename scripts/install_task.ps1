$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    throw "Python venv not found at $Python. Run setup from README first."
}

$Action = New-ScheduledTaskAction -Execute $Python -Argument "-m freebie_bot run --claim" -WorkingDirectory $ProjectRoot
$Trigger = New-ScheduledTaskTrigger -Daily -At "12:00"
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -ExecutionTimeLimit (New-TimeSpan -Hours 2)

Register-ScheduledTask `
    -TaskName "SteamEpicFreebieBot" `
    -Action $Action `
    -Trigger $Trigger `
    -Settings $Settings `
    -Description "Checks and claims eligible Steam/Epic 0-price games and DLC in the browser." `
    -Force | Out-Null

Write-Host "Installed scheduled task: SteamEpicFreebieBot (daily 12:00)."

