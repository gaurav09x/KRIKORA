param(
    [switch]$Train,
    [switch]$SkipDownload
)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
$env:PYTHONPATH = "backend;data-engine"

Write-Host "== KRIKORA setup ==" -ForegroundColor Cyan
python -m engine.cli init-db
python -m engine.cli seed-sources

if (-not $SkipDownload) {
    python -m engine.cli download --archives tests odis t20s ipl
}

$zips = @()
foreach ($n in @("tests_json.zip", "odis_json.zip", "t20s_json.zip", "ipl_json.zip")) {
    $p = Join-Path "data/raw/zips" $n
    if (Test-Path $p) { $zips += $p }
}
if ($zips.Count -gt 0) {
    Write-Host "Importing $($zips.Count) archives (resumable, idempotent)..." -ForegroundColor Cyan
    python -m engine.cli import --paths @zips
}

Write-Host "Running coverage audit..." -ForegroundColor Cyan
python -m engine.cli coverage

if ($Train) {
    Write-Host "Training T20 chase model..." -ForegroundColor Cyan
    python -m app.intelligence.predictor train
}
Write-Host "Setup finished. Start the API with .\scripts\start_api.ps1" -ForegroundColor Green
