# Backup dos volumes do Langfuse local (historico de chamadas).
# Para o stack antes de copiar (arquivos de banco mudando = tar inconsistente).
# Uso: infra/langfuse/backup.ps1            (para, copia, religa)
#      infra/langfuse/backup.ps1 -DryRun    (so mostra o que faria)
param([switch]$DryRun)
$ErrorActionPreference = "Stop"
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$compose = Join-Path $dir "docker-compose.yml"
$hoje = Get-Date -Format "yyyyMMdd"
$destino = Join-Path $env:USERPROFILE ".local\share\conexo\backups\langfuse-$hoje"
$volumes = docker volume ls --format "{{.Name}}" | Where-Object { $_ -like "langfuse_*" }
if (-not $volumes) { Write-Error "nenhum volume langfuse_* encontrado"; exit 1 }
if ($DryRun) {
    Write-Host "DRY-RUN: para o stack, copia volumes para $destino e religa"
    $volumes | ForEach-Object { Write-Host " - $_" }
    exit 0
}
New-Item -ItemType Directory -Force -Path $destino | Out-Null
$fails = 0
docker compose -f $compose stop | Out-Null
try {
    foreach ($v in $volumes) {
        $nome = $v.Trim()
        Write-Host "backup: $nome"
        docker run --rm -v "${nome}:/data" -v "${destino}:/backup" alpine tar czf "/backup/$nome.tgz" -C /data .
        if ($LASTEXITCODE -ne 0) { $fails++ }
    }
} finally {
    docker compose -f $compose up -d | Out-Null
}
Get-ChildItem $destino | Select-Object Name, Length
if ($fails -gt 0) { Write-Error "backup com $fails falha(s); ver tar acima"; exit 1 }
Write-Host "Backup concluido em $destino (stack religado)"
