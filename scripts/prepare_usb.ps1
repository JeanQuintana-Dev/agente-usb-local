[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$UsbDrive,

    [ValidateSet("light", "standard", "full", "all")]
    [string]$ModelTier = "all",

    [switch]$SkipDownloads
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$BuildOutput = Join-Path $ProjectRoot "dist\AgenteUSB"

if (-not (Test-Path $BuildOutput)) {
    throw "Primero ejecute scripts\build_windows.ps1."
}

$DriveRoot = [System.IO.Path]::GetPathRoot([System.IO.Path]::GetFullPath($UsbDrive))
if (-not $DriveRoot -or -not (Test-Path $DriveRoot)) {
    throw "No se encontró la unidad indicada: $UsbDrive"
}

$Target = Join-Path $DriveRoot "AGENTE_USB"
New-Item -ItemType Directory -Force -Path $Target | Out-Null
Copy-Item -Path (Join-Path $BuildOutput "*") -Destination $Target -Recurse -Force

New-Item -ItemType Directory -Force -Path (Join-Path $Target "config") | Out-Null
Copy-Item -Path (Join-Path $ProjectRoot "config\*") -Destination (Join-Path $Target "config") -Force

foreach ($Folder in @("data\documents", "models", "runtime\llama.cpp", "runtime\tesseract", "logs", "backups")) {
    New-Item -ItemType Directory -Force -Path (Join-Path $Target $Folder) | Out-Null
}

if (-not $SkipDownloads) {
    Write-Host "Descargando llama.cpp oficial..." -ForegroundColor Cyan
    $Release = Invoke-RestMethod -Uri "https://api.github.com/repos/ggml-org/llama.cpp/releases/latest"
    $Asset = $Release.assets | Where-Object { $_.name -match "bin-win-cpu-x64\.zip$" } | Select-Object -First 1
    if (-not $Asset) {
        throw "No se encontró el paquete Windows x64 CPU en la versión actual de llama.cpp."
    }

    $TempRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("agente-usb-" + [guid]::NewGuid())
    $TempZip = Join-Path $TempRoot "llama.zip"
    $TempExtract = Join-Path $TempRoot "llama"
    New-Item -ItemType Directory -Force -Path $TempExtract | Out-Null
    try {
        Invoke-WebRequest -Uri $Asset.browser_download_url -OutFile $TempZip
        Expand-Archive -Path $TempZip -DestinationPath $TempExtract -Force
        $Server = Get-ChildItem -Path $TempExtract -Filter "llama-server.exe" -Recurse | Select-Object -First 1
        if (-not $Server) {
            throw "El paquete descargado no contiene llama-server.exe."
        }
        Copy-Item -Path (Join-Path $Server.Directory.FullName "*") -Destination (Join-Path $Target "runtime\llama.cpp") -Recurse -Force
    }
    finally {
        if (Test-Path $TempRoot) {
            Remove-Item -Path $TempRoot -Recurse -Force
        }
    }

    $Models = @(
        @{
            Tier = "light"
            File = "Qwen3-1.7B-Q8_0.gguf"
            Url = "https://huggingface.co/Qwen/Qwen3-1.7B-GGUF/resolve/main/Qwen3-1.7B-Q8_0.gguf?download=true"
        },
        @{
            Tier = "standard"
            File = "Qwen3-4B-Q4_K_M.gguf"
            Url = "https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/main/Qwen3-4B-Q4_K_M.gguf?download=true"
        },
        @{
            Tier = "full"
            File = "Qwen3-8B-Q4_K_M.gguf"
            Url = "https://huggingface.co/Qwen/Qwen3-8B-GGUF/resolve/main/Qwen3-8B-Q4_K_M.gguf?download=true"
        }
    )

    $SelectedModels = if ($ModelTier -eq "all") {
        $Models
    }
    else {
        $Models | Where-Object { $_.Tier -eq $ModelTier }
    }

    foreach ($Model in $SelectedModels) {
        $Destination = Join-Path $Target ("models\" + $Model.File)
        if (Test-Path $Destination) {
            Write-Host "Modelo ya instalado: $($Model.File)"
            continue
        }
        $Partial = "$Destination.part"
        Write-Host "Descargando $($Model.File). Puede tardar varios minutos..." -ForegroundColor Cyan
        Invoke-WebRequest -Uri $Model.Url -OutFile $Partial
        if ((Get-Item $Partial).Length -lt 100MB) {
            throw "La descarga de $($Model.File) parece incompleta."
        }
        Move-Item -Path $Partial -Destination $Destination -Force
    }
}

$Instructions = @"
AGENTE USB LOCAL
================

1. Abra INICIAR AGENTE.exe.
2. Importe únicamente documentos autorizados.
3. Cierre la aplicación antes de retirar la memoria.
4. Expulse la unidad de forma segura.

Los datos se almacenan SIN CIFRADO en esta memoria.
"@
Set-Content -Path (Join-Path $Target "LEEME.txt") -Value $Instructions -Encoding UTF8

Write-Host "Memoria preparada en: $Target" -ForegroundColor Green
Write-Host "Para OCR, agregue Tesseract portátil en runtime\tesseract." -ForegroundColor Yellow
