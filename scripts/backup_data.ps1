[CmdletBinding()]
param(
    [string]$AgentRoot = (Split-Path -Parent $PSScriptRoot)
)

$ErrorActionPreference = "Stop"
$DataPath = Join-Path $AgentRoot "data"
$BackupPath = Join-Path $AgentRoot "backups"

if (-not (Test-Path $DataPath)) {
    throw "No se encontró la carpeta de datos."
}

New-Item -ItemType Directory -Force -Path $BackupPath | Out-Null
$Timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$Destination = Join-Path $BackupPath "datos-$Timestamp.zip"
Compress-Archive -Path (Join-Path $DataPath "*") -DestinationPath $Destination -CompressionLevel Optimal
Write-Host "Copia creada: $Destination" -ForegroundColor Green
