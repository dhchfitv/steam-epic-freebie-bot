$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $ProjectRoot

$PythonCommand = Get-Command py -ErrorAction SilentlyContinue
if ($PythonCommand) {
    py -m venv .venv
} else {
    $BundledPython = Join-Path $env:USERPROFILE ".cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
    if (-not (Test-Path $BundledPython)) {
        throw "Python not found. Install Python 3.11+ from https://www.python.org/downloads/windows/ and rerun this script."
    }
    & $BundledPython -m venv .venv
}

.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m playwright install chromium

if (-not (Test-Path ".\config.json")) {
    Copy-Item ".\config.example.json" ".\config.json"
}

Write-Host "Setup complete. Edit config.json, then run: .\.venv\Scripts\python.exe -m freebie_bot login"
