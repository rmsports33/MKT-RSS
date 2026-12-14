# Backup dos volumes do Langfuse local (historico de chamadas).
# Uso: infra/langfuse/backup.ps1            (grava backup datado)
#      infra/langfuse/backup.ps1 -DryRun    (so mostra o que faria)
param([switch]$DryRun)
$ErrorActionPreference = "Stop"
$hoje = Get-Date -Format "yyyyMMdd"
$destino = Join-Path $env:USERPROFILE ".local\share\conexo\backups\langfuse-$hoje"
$volumes = docker volume ls --format "{{.Name}}" | Where-Object { $_ -like "langfuse_*" }
if (-not $volumes) { Write-Error "nenhum volume langfuse_* encontrado"; exit 1 }
if ($DryRun) {
    Write-Host "DRY-RUN: backup para $destino"
    $volumes | ForEach-Object { Write-Host " - $_" }
    exit 0
}
New-Item -ItemType Directory -Force -Path $destino | Out-Null
foreach ($v in $volumes) {
    $nome = $v.Trim()
    Write-Host "backup: $nome"
    docker run --rm -v "${nome}:/data" -v "${destino}:/backup" alpine tar czf "/backup/$nome.tgz" -C /data .
    if ($LASTEXITCODE -ne 0) { Write-Error "falhou: $nome"; exit 1 }
}
Get-ChildItem $destino | Select-Object Name, Length
Write-Host "Backup concluido em $destino"
