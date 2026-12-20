# Jalankan seluruh pipeline ML berurutan (PowerShell 5.1).
# Contoh: .\ml\run_all.ps1
#         .\ml\run_all.ps1 -SkipPrepare -Filter '*sequential*'
param(
    [string]$Python = "ml\.venv\Scripts\python.exe",
    [string]$Data = "hasil_auth_per_ip_60_detik\Auth_Per_IP_60_Detik.csv",
    [string]$Outdir = "ml\output",
    [string[]]$Filter = @("*"),
    [switch]$SkipPrepare
)

# Tulis stderr dari python tidak boleh menghentikan skrip; kegagalan dideteksi lewat exit code.
$env:PYTHONWARNINGS = "ignore"

function Invoke-Step {
    param([string]$Script, [string[]]$ScriptArgs)
    Write-Host "### $Script $($ScriptArgs -join ' ')"
    & $Python $Script @ScriptArgs
    if ($LASTEXITCODE -ne 0) { throw "$Script gagal (exit $LASTEXITCODE)" }
}

if (-not $SkipPrepare) {
    Invoke-Step "ml\prepare_data.py" @("--input", $Data, "--outdir", $Outdir, "--splits", "sequential", "stratified", "time")
}

foreach ($f in Get-ChildItem "$Outdir\data\*.npz") {
    $match = $false
    foreach ($pattern in $Filter) { if ($f.Name -like $pattern) { $match = $true } }
    if (-not $match) { continue }

    Write-Host "=== $($f.Name) ==="
    Invoke-Step "ml\train_knn.py" @("--data", $f.FullName, "--outdir", $Outdir)
    Invoke-Step "ml\train_svm.py" @("--data", $f.FullName, "--outdir", $Outdir)
}

Invoke-Step "ml\evaluate.py" @("--outdir", $Outdir)
