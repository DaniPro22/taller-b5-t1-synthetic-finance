$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

Set-Location -LiteralPath $ProjectRoot

if (-not (Test-Path -LiteralPath $VenvPython)) {
    py -3.11 -m venv .venv
}

& $VenvPython -m pip install --upgrade pip
& $VenvPython -m pip install --requirement requirements-lock.txt
& $VenvPython -m pip install --no-deps --editable .
& $VenvPython -m synthfinance.cli validate-config
& $VenvPython -m synthfinance.cli doctor

Write-Host "Bootstrap complete: $VenvPython"
