$ErrorActionPreference = 'Stop'

# scripts\backup.ps1 -> project root (one level up from scripts)
$Root = Split-Path -Parent $PSScriptRoot
$Stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$OutDir = Join-Path $Root 'data\backups'
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$Zip = Join-Path $OutDir "dungeongate_backup_$Stamp.zip"

Add-Type -AssemblyName System.IO.Compression.FileSystem
if (Test-Path $Zip) { Remove-Item $Zip -Force }

$temp = Join-Path $env:TEMP "dungeongate_backup_$Stamp"
New-Item -ItemType Directory -Force -Path $temp | Out-Null

Copy-Item -Recurse -Force (Join-Path $Root 'config') (Join-Path $temp 'config')
Copy-Item -Recurse -Force (Join-Path $Root 'data')   (Join-Path $temp 'data')

[System.IO.Compression.ZipFile]::CreateFromDirectory($temp, $Zip)
Remove-Item -Recurse -Force $temp

Write-Host "Backup written: $Zip" -ForegroundColor Green