<#
  Starts the Ash Sweeper server so that other devices on your Wi-Fi (the ESP32 board, your phone) can reach it, and serves the
  web app for monitoring.

  Run it from PowerShell, in this folder:   .\run-lan.ps1 -Token "choose-a-long-secret"

  What it does: puts the shared package on the Python path, makes the server listen on every network address (not only
  localhost), sets the API token, and starts `python -m ashserver`. The web app is served from ..\web\dist (build it once with
  `cd ..\web; npm run build`). Stop the server with Ctrl+C.
  The token protects the server's buttons from other devices on the Wi-Fi: the same token goes into the firmware's include/config.h
  (API_TOKEN) and into the first web address you open (?token=...).
#>
param(
    [string]$Token = ""
)

$web = Join-Path $PSScriptRoot "..\web\dist\index.html"
if (-not (Test-Path $web)) {
    Write-Warning "The web app is not built: run  cd ..\web; npm run build  once. The server still starts (API only)."
}
if (-not $Token) {
    Write-Warning "No token: anyone on your Wi-Fi can press the server's buttons. Use  .\run-lan.ps1 -Token 'a-long-secret'"
}

$env:PYTHONPATH = Join-Path $PSScriptRoot "..\shared"   # the ashvision package, so no pip install is needed
$env:ASH_HTTP_HOST = "0.0.0.0"                          # listen on the network, not only on localhost
if ($Token) { $env:ASH_API_TOKEN = $Token }

$ip = (Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway -ne $null -and $_.NetAdapter.Status -eq "Up" } |
       ForEach-Object { $_.IPv4Address.IPAddress } | Select-Object -First 1)
Write-Host ""
Write-Host "Web app on this PC:      http://localhost:8000/?token=$Token"
Write-Host "Address for the board:   MQTT_HOST = $ip   (include/config.h)"
Write-Host ""

Set-Location $PSScriptRoot
python -m ashserver
