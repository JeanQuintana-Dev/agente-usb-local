$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    throw "Ejecute primero scripts\build_windows.ps1 o cree el entorno .venv."
}

$env:AGENT_USB_HOME = $ProjectRoot
& $Python -m agent_usb
