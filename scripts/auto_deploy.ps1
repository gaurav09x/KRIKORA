# KRIKORA auto deploy (runs on the Windows development PC, every 2 minutes).
# If deploy-relevant files changed, it commits them and pushes main to GitHub.
# The old-laptop server pulls GitHub every minute and restarts the API safely.
$ErrorActionPreference = "Continue"
$repo = Split-Path -Parent $PSScriptRoot
$git = "C:\Program Files\Git\cmd\git.exe"
$logDir = Join-Path $repo "logs"
if (-not (Test-Path $logDir)) { New-Item -ItemType Directory -Path $logDir | Out-Null }
$log = Join-Path $logDir "auto_deploy.log"
function Write-Log($msg) {
    Add-Content -Path $log -Value ("[" + (Get-Date -Format "yyyy-MM-dd HH:mm:ss") + "] " + $msg)
}
try {
    Set-Location $repo
    $paths = @("backend/app", "requirements.txt", "data/manifests", "data/app_release.json")
    $st = & $git status --porcelain -- @paths 2>$null
    if (-not $st) { exit 0 }
    & $git add -A -- @paths 2>$null | Out-Null
    & $git diff --cached --quiet -- @paths 2>$null
    if ($LASTEXITCODE -eq 0) { exit 0 }
    $msg = "auto deploy: sync backend " + (Get-Date -Format "yyyy-MM-dd HH:mm")
    & $git commit -q -m $msg -- @paths 2>$null | Out-Null
    if ($LASTEXITCODE -ne 0) { Write-Log ("commit failed exit " + $LASTEXITCODE); exit 1 }
    $out = & $git push origin main 2>&1
    if ($LASTEXITCODE -ne 0) { Write-Log ("push failed exit " + $LASTEXITCODE + " | " + ($out -join " ")); exit 1 }
    Write-Log ("pushed: " + $msg)
    exit 0
} catch {
    Write-Log ("error: " + $_.Exception.Message)
    exit 1
}
