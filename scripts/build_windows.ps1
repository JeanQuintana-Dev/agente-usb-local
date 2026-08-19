[CmdletBinding()]
param(
    [switch]$SkipTests
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

Set-Location $ProjectRoot

if (-not (Test-Path $VenvPython)) {
    python -m venv .venv
}

& $VenvPython -m pip install --upgrade pip
& $VenvPython -m pip install -e ".[dev,build]"

if (-not $SkipTests) {
    & $VenvPython -m ruff check .
    & $VenvPython -m pytest
}

& $VenvPython -m PyInstaller --noconfirm --clean packaging\AgenteUSB.spec

$Output = Join-Path $ProjectRoot "dist\AgenteUSB"
if (-not (Test-Path (Join-Path $Output "INICIAR AGENTE.exe"))) {
    throw "La compilación no generó INICIAR AGENTE.exe"
}

New-Item -ItemType Directory -Force -Path (Join-Path $Output "config") | Out-Null
Copy-Item -Path (Join-Path $ProjectRoot "config\*") -Destination (Join-Path $Output "config") -Force

Write-Host "Compilación finalizada: $Output" -ForegroundColor Green
