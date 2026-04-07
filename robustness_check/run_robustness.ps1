# run_robustness.ps1
# Sequential execution with real-time output piped directly to console.
# Usage: .\run_robustness.ps1

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$OutDir    = "D:\CapstoneData\robustness_check"
$Python    = "D:\Develop\python\anaconda\python.exe"

$Scripts = @(
    @{ Num=1; Name="Standard tau by Field";    File="01_compute_tau_by_field.py" },
    @{ Num=2; Name="AI-Filtered tau by Field"; File="02_compute_tau_ai_filtered.py" },
    @{ Num=3; Name="Compare and Summarise";    File="03_compare_tau.py" }
)

function Ts { Get-Date -Format "HH:mm:ss" }

if (-not (Test-Path $OutDir)) {
    New-Item -ItemType Directory -Path $OutDir -Force | Out-Null
}

Write-Host ""
Write-Host ("=" * 60) -ForegroundColor Cyan
Write-Host "  Robustness Check Pipeline" -ForegroundColor Cyan
Write-Host ("=" * 60) -ForegroundColor Cyan
Write-Host "[$(Ts)] Python : $(& $Python --version 2>&1)" -ForegroundColor Yellow
Write-Host "[$(Ts)] OutDir : $OutDir" -ForegroundColor Yellow

$totalStart = Get-Date
$results    = @()

foreach ($s in $Scripts) {
    $scriptPath = Join-Path $ScriptDir $s.File
    $logPath    = Join-Path $OutDir ("0$($s.Num)_run.log")

    Write-Host ""
    Write-Host ("=" * 60) -ForegroundColor Cyan
    Write-Host "  Stage $($s.Num)/3 : $($s.Name)" -ForegroundColor Cyan
    Write-Host ("=" * 60) -ForegroundColor Cyan

    if (-not (Test-Path $scriptPath)) {
        Write-Host "[$(Ts)] SKIP: $scriptPath not found." -ForegroundColor Yellow
        $results += "Stage $($s.Num): SKIP"
        continue
    }

    if ($s.Num -eq 3) {
        $ok = (Test-Path "$OutDir\tau_by_field_standard.csv") -and
              (Test-Path "$OutDir\tau_by_field_ai_filtered.csv")
        if (-not $ok) {
            Write-Host "[$(Ts)] SKIP: Stage 3 prerequisites missing." -ForegroundColor Yellow
            $results += "Stage $($s.Num): SKIP"
            continue
        }
    }

    Write-Host "[$(Ts)] Starting $($s.File) ..." -ForegroundColor Yellow
    $start = Get-Date

    # Direct pipe: output appears in console in real time AND saves to log
    & $Python $scriptPath 2>&1 | ForEach-Object { "$_" } | Tee-Object -FilePath $logPath

    $elapsed = [math]::Round(((Get-Date) - $start).TotalSeconds)
    $code    = $LASTEXITCODE

    if ($code -eq 0) {
        Write-Host "[$(Ts)] OK   Stage $($s.Num) done in ${elapsed}s." -ForegroundColor Green
        $results += "Stage $($s.Num) [$($s.Name)]: PASS (${elapsed}s)"
    } else {
        Write-Host "[$(Ts)] FAIL Stage $($s.Num) exit $code (${elapsed}s)." -ForegroundColor Red
        $results += "Stage $($s.Num) [$($s.Name)]: FAIL exit $code"
        $ans = Read-Host "Continue to next stage? [y/N]"
        if ($ans -notmatch "^[Yy]") { Write-Host "Aborted."; break }
    }
}

$total = [math]::Round(((Get-Date) - $totalStart).TotalSeconds)
Write-Host ""
Write-Host ("=" * 60) -ForegroundColor Cyan
Write-Host "  Summary (total: ${total}s)" -ForegroundColor Cyan
Write-Host ("=" * 60) -ForegroundColor Cyan
foreach ($r in $results) {
    $color = if ($r -match "PASS") { "Green" } elseif ($r -match "FAIL") { "Red" } else { "Yellow" }
    Write-Host "  $r" -ForegroundColor $color
}
Write-Host ""
Write-Host "Outputs: $OutDir" -ForegroundColor Cyan
