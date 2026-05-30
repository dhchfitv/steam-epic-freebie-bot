$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$ShortcutPath = Join-Path ([Environment]::GetFolderPath("Desktop")) "Steam Epic Freebie Bot.lnk"
$TargetPath = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
$RunScript = Join-Path $ProjectRoot "scripts\run_once.ps1"

if (-not (Test-Path $RunScript)) {
    throw "Run script not found at $RunScript"
}

$Shell = New-Object -ComObject WScript.Shell
$Shortcut = $Shell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = $TargetPath
$Shortcut.Arguments = "-ExecutionPolicy Bypass -NoProfile -File `"$RunScript`""
$Shortcut.WorkingDirectory = $ProjectRoot
$Shortcut.Description = "Run Steam/Epic freebie bot now"
$Shortcut.IconLocation = "$env:SystemRoot\System32\shell32.dll,44"
$Shortcut.Save()

Write-Host "Created desktop shortcut: $ShortcutPath"
