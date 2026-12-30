# Runs both suites on Maya 2016 and 2020 with isolated preferences.
$ErrorActionPreference = 'Continue'
Set-Location $PSScriptRoot
$env:PYTHONPATH = $PSScriptRoot
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:MAYA_DISABLE_CIP = '1'
$versions = '2016', '2020'
$suites = @(Get-ChildItem tests\test_*.py | ForEach-Object { $_.BaseName -replace '^test_', '' })
$failed = $false
foreach ($v in $versions) {
    $mayapy = "C:\Program Files\Autodesk\Maya$v\bin\mayapy.exe"
    $env:MAYA_APP_DIR = Join-Path $env:TEMP "rigqa_prefs_$v"
    New-Item -ItemType Directory -Force $env:MAYA_APP_DIR | Out-Null
    foreach ($suite in $suites) {
        Write-Host "=== Maya $v - $suite"
        & $mayapy "tests\test_$suite.py" "reports\${suite}_$v.json"
        if ($LASTEXITCODE -ne 0) { $failed = $true }
    }
}
foreach ($suite in $suites) {
    & $mayapy tests\compare.py "reports\${suite}_2016.json" "reports\${suite}_2020.json"
    if ($LASTEXITCODE -ne 0) { $failed = $true }
}
if ($failed) { Write-Host 'FAILED'; exit 1 }
Write-Host 'ALL PASSED'
