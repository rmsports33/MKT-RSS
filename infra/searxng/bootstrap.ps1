# Sobe o SearXNG local (loopback) gerando o segredo apenas se faltar.
$ErrorActionPreference = "Stop"
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$settings = Join-Path $dir "settings.yml"
if (-not (Test-Path $settings)) {
    Copy-Item (Join-Path $dir "settings.example.yml") $settings
    Write-Host "settings.yml criado a partir do exemplo"
}
$texto = Get-Content $settings -Raw
if ($texto -match "TROQUE_POR_SEGREDO" -or $texto -notmatch "secret_key:") {
    $bytes = New-Object byte[] 32
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $segredo = ($bytes | ForEach-Object { $_.ToString("x2") }) -join ""
    if ($texto -match "secret_key:") {
        $texto = $texto -replace 'secret_key:\s*"TROQUE[^"]*"', "secret_key: `"$segredo`""
    } else {
        $texto = $texto -replace "server:\r?\n", "server:`n  secret_key: `"$segredo`"`n"
    }
    Set-Content -Path $settings -Value $texto -NoNewline
    Write-Host "secret_key local gerada (fora do Git)"
}
docker compose -f (Join-Path $dir "docker-compose.yml") up -d
for ($i = 1; $i -le 30; $i++) {
    try {
        $r = Invoke-WebRequest -Uri "http://127.0.0.1:8888/search?q=test&format=json" -UseBasicParsing -TimeoutSec 10
        if ($r.StatusCode -eq 200) { Write-Host "SearXNG saudavel: http://127.0.0.1:8888"; exit 0 }
    } catch { Start-Sleep -Seconds 5 }
}
Write-Error "SearXNG nao respondeu a tempo; veja: docker compose -f infra/searxng/docker-compose.yml logs -f"
exit 1
