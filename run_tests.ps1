# Runs the suite on Maya 2016 and 2022 with isolated preferences.
$ErrorActionPreference = 'Continue'
Set-Location $PSScriptRoot
$root = 'C:\Program Files\Autodesk'
$targets = [ordered]@{
    '2016' = "$root\Maya2016\bin\mayapy.exe"
    '2022' = "$root\Maya2022\bin\mayapy2.exe"   # Python 2.7 mode, see README
}
$env:PYTHONPATH = $PSScriptRoot
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:MAYA_DISABLE_CIP = '1'
$failed = $false
foreach ($v in $targets.Keys) {
    $env:MAYA_APP_DIR = Join-Path $env:TEMP "rigqa_prefs_$v"
    New-Item -ItemType Directory -Force $env:MAYA_APP_DIR | Out-Null
    Write-Host "=== Maya $v"
    & $targets[$v] tests\test_rigqa.py "reports\results_$v.json"
    if ($LASTEXITCODE -ne 0) { $failed = $true }
}
& $targets['2016'] tests\compare.py reports\results_2016.json reports\results_2022.json
if ($LASTEXITCODE -ne 0) { $failed = $true }
if ($failed) { Write-Host 'FAILED'; exit 1 }
Write-Host 'ALL PASSED'
