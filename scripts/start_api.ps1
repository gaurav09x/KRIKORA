param(
    [string]$HostAddress = "127.0.0.1",
    [int]$Port = 8000
)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
$env:PYTHONPATH = "backend;data-engine"
Write-Host "Starting KRIKORA API on http://${HostAddress}:${Port} (docs: /docs)" -ForegroundColor Cyan
python -m uvicorn app.main:app --host $HostAddress --port $Port
