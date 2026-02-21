$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
Write-Host "== DungeonGate stop ==" -ForegroundColor Cyan
docker compose down