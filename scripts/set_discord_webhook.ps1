$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$ConfigPath = Join-Path $ProjectRoot "config.json"

if (-not (Test-Path $ConfigPath)) {
    Copy-Item (Join-Path $ProjectRoot "config.example.json") $ConfigPath
}

$Webhook = Read-Host "Paste Discord webhook URL, or leave empty to disable Discord notifications"

$Config = Get-Content -LiteralPath $ConfigPath -Raw | ConvertFrom-Json
$Config.discord_webhook_url = $Webhook.Trim()
if (-not ($Config.PSObject.Properties.Name -contains "discord_mention")) {
    $Config | Add-Member -NotePropertyName "discord_mention" -NotePropertyValue ""
}
$Config | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $ConfigPath -Encoding UTF8

if ($Webhook.Trim()) {
    Write-Host "Discord webhook saved to config.json."
} else {
    Write-Host "Discord webhook cleared. The bot will use local logs / Windows notification fallback."
}
