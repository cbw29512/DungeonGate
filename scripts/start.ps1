$ErrorActionPreference = 'Stop'

function New-RandomHex([int]$bytes = 32) {
  $rng = New-Object System.Security.Cryptography.RNGCryptoServiceProvider
  $data = New-Object byte[]($bytes)
  $rng.GetBytes($data)
  -join ($data | ForEach-Object { $_.ToString("x2") })
}

function Set-Or-AddEnvLine([string]$envText, [string]$key, [string]$value) {
  $pattern = "(?m)^\s*{0}\s*=\s*.*$" -f [regex]::Escape($key)
  $line = "{0}={1}" -f $key, $value
  if ($envText -match $pattern) {
    return [regex]::Replace($envText, $pattern, $line)
  } else {
    if (-not $envText.EndsWith("
")) { $envText += "
" }
    return $envText + $line + "
"
  }
}

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "== DungeonGate start ==" -ForegroundColor Cyan
Write-Host "Root: $Root" -ForegroundColor Cyan

# Require Docker
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
  throw "Docker not found. Install Docker Desktop, then re-run scripts\start.ps1"
}

$EnvPath = Join-Path $Root "config\app.env"
if (-not (Test-Path $EnvPath)) {
  throw "Missing config\app.env. (Should have been copied from app.env.example)"
}

$envText = Get-Content -Raw -Encoding UTF8 $EnvPath

# Generate secrets/keys if missing or still CHANGE_ME
if ($envText -notmatch "(?m)^\s*DG_JWT_SECRET=") {
  $envText = Set-Or-AddEnvLine $envText "DG_JWT_SECRET" (New-RandomHex 32)
}

# LiveKit keys
$lkKey = $null
$lkSecret = $null

if ($envText -match "(?m)^\s*LIVEKIT_API_KEY\s*=\s*(.+)\s*$") { $lkKey = $Matches[1].Trim() }
if ($envText -match "(?m)^\s*LIVEKIT_API_SECRET\s*=\s*(.+)\s*$") { $lkSecret = $Matches[1].Trim() }

if (-not $lkKey -or $lkKey -eq "CHANGE_ME") {
  $lkKey = "dg_" + (New-RandomHex 8)
  $envText = Set-Or-AddEnvLine $envText "LIVEKIT_API_KEY" $lkKey
}
if (-not $lkSecret -or $lkSecret -eq "CHANGE_ME") {
  $lkSecret = New-RandomHex 24
  $envText = Set-Or-AddEnvLine $envText "LIVEKIT_API_SECRET" $lkSecret
}

# Ensure DB path and CORS are set
$envText = Set-Or-AddEnvLine $envText "DG_DB_PATH" "/dg/data/db/dungeongate.sqlite"
$envText = Set-Or-AddEnvLine $envText "DG_CORS_ORIGINS" "http://localhost:3000"
$envText = Set-Or-AddEnvLine $envText "LIVEKIT_HOST" "http://livekit:7880"
# Client URL
if ($envText -notmatch "(?m)^\s*LIVEKIT_WS_URL=") {
  $envText = Set-Or-AddEnvLine $envText "LIVEKIT_WS_URL" "ws://localhost:7880"
}

Set-Content -Encoding UTF8 -NoNewline -Path $EnvPath -Value $envText

# Patch config\livekit.yaml placeholders
$lkYamlPath = Join-Path $Root "config\livekit.yaml"
$lkYaml = Get-Content -Raw -Encoding UTF8 $lkYamlPath
$lkYaml = $lkYaml.Replace("__LIVEKIT_API_KEY__", $lkKey).Replace("__LIVEKIT_API_SECRET__", $lkSecret)
Set-Content -Encoding UTF8 -NoNewline -Path $lkYamlPath -Value $lkYaml

Write-Host "LiveKit key set to: $lkKey" -ForegroundColor Green
Write-Host "Bringing up containers..." -ForegroundColor Cyan

docker compose up -d --build

Write-Host ""
Write-Host "✅ Web UI:  http://localhost:3000" -ForegroundColor Green
Write-Host "✅ API:     http://localhost:8000/health" -ForegroundColor Green
Write-Host "✅ LiveKit: ws://localhost:7880" -ForegroundColor Green