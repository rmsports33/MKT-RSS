# Sobe o Langfuse local (loopback), gera segredos se faltar e liga no .env do motor.
$ErrorActionPreference = "Stop"
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$envPath = Join-Path $dir ".env"
$raiz = Resolve-Path (Join-Path $dir "..\..")

function New-Hex([int]$n) {
    $bytes = New-Object byte[] $n
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    return ($bytes | ForEach-Object { $_.ToString("x2") }) -join ""
}

if (-not (Test-Path $envPath)) {
    $valores = [ordered]@{
        NEXTAUTH_URL = "http://localhost:3100"
        NEXTAUTH_SECRET = New-Hex 32
        SALT = New-Hex 16
        ENCRYPTION_KEY = New-Hex 32
        POSTGRES_PASSWORD = New-Hex 16
        CLICKHOUSE_PASSWORD = New-Hex 16
        REDIS_AUTH = New-Hex 16
        MINIO_ROOT_USER = "minio"
        MINIO_ROOT_PASSWORD = New-Hex 16
        LANGFUSE_INIT_PROJECT_PUBLIC_KEY = "pk-lf-" + [guid]::NewGuid().ToString()
        LANGFUSE_INIT_PROJECT_SECRET_KEY = "sk-lf-" + [guid]::NewGuid().ToString() + "-" + (New-Hex 8)
        LANGFUSE_INIT_USER_EMAIL = "operador@conexotech.com.br"
        LANGFUSE_INIT_USER_PASSWORD = New-Hex 18
    }
    ($valores.GetEnumerator() | ForEach-Object { "$($_.Key)=$($_.Value)" }) -join "`n" |
        Set-Content -Path $envPath -NoNewline
    Write-Host "infra/langfuse/.env criado com segredos locais (fora do Git)"
} else {
    Write-Host "infra/langfuse/.env ja existe; mantido"
}

# Liga as chaves no .env do motor (raiz), apenas se ausentes
$motorEnv = Join-Path $raiz ".env"
if (Test-Path $motorEnv) {
    $infra = @{}
    Get-Content $envPath | ForEach-Object {
        if ($_ -match "^([^=]+)=(.*)$") { $infra[$matches[1].Trim()] = $matches[2].Trim() }
    }
    $texto = Get-Content $motorEnv -Raw
    $adicoes = @{
        LANGFUSE_PUBLIC_KEY = $infra["LANGFUSE_INIT_PROJECT_PUBLIC_KEY"]
        LANGFUSE_SECRET_KEY = $infra["LANGFUSE_INIT_PROJECT_SECRET_KEY"]
        LANGFUSE_HOST = "http://127.0.0.1:3100"
    }
    foreach ($k in $adicoes.Keys) {
        if ($texto -notmatch "^$k=", [System.Text.RegularExpressions.RegexOptions]::Multiline) {
            Add-Content -Path $motorEnv -Value "$k=$($adicoes[$k])"
            Write-Host "adicionada $k ao .env do motor"
        }
    }
}

docker compose -f (Join-Path $dir "docker-compose.yml") up -d
for ($i = 1; $i -le 40; $i++) {
    try {
        $r = Invoke-WebRequest -Uri "http://127.0.0.1:3100/api/public/health" -UseBasicParsing -TimeoutSec 10
        if ($r.StatusCode -eq 200) { Write-Host "Langfuse saudavel: http://localhost:3100"; exit 0 }
    } catch { Start-Sleep -Seconds 10 }
}
Write-Error "Langfuse nao respondeu a tempo; veja: docker compose -f infra/langfuse/docker-compose.yml logs -f langfuse-web"
exit 1
