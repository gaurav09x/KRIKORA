param(
    [switch]$Remove
)
# Registers (or removes) Windows Task Scheduler jobs for the KRIKORA data engine.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = (Get-Command python).Source
$jobs = @(
    @{ Name = "KRIKORA Daily Incremental";  Command = "python -m engine.cli job --name daily_incremental";        Schedule = "Daily";   At = "06:00" },
    @{ Name = "KRIKORA Weekly Gap Audit";   Command = "python -m engine.cli job --name weekly_gap_audit";         Schedule = "Weekly";  At = "07:00" },
    @{ Name = "KRIKORA Monthly Integrity";  Command = "python -m engine.cli job --name monthly_integrity_audit";  Schedule = "Monthly"; At = "08:00" }
)
$wrapper = Join-Path $root "scripts\run_job.cmd"
@"
@echo off
cd /d "$root"
set PYTHONPATH=backend;data-engine
%*
"@ | Set-Content -Path $wrapper -Encoding ASCII

foreach ($j in $jobs) {
    if ($Remove) {
        schtasks /Delete /TN "$($j.Name)" /F | Out-Null
        Write-Host "Removed $($j.Name)"
        continue
    }
    $action = "`"$wrapper`" $python $($j.Command)"
    $args = @("/Create", "/SC", $j.Schedule, "/ST", $j.At, "/TN", $j.Name, "/TR", $action, "/F")
    if ($j.Name -like "*Weekly*") { $args += @("/D", "SUN") }
    if ($j.Name -like "*Monthly*") { $args += @("/D", "1") }
    & schtasks.exe @args | Out-Null
    Write-Host "Registered $($j.Name) ($($j.Schedule) $($j.At))"
}
