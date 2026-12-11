#!/usr/bin/env bash
# Sobe o Langfuse local (loopback), gera segredos se faltar e liga no .env do motor.
set -euo pipefail
dir="$(cd "$(dirname "$0")" && pwd)"
raiz="$(cd "$dir/../.." && pwd)"
env_path="$dir/.env"

uuid() { cat /proc/sys/kernel/random/uuid 2>/dev/null || uuidgen; }

if [ ! -f "$env_path" ]; then
  {
    echo "NEXTAUTH_URL=http://localhost:3100"
    echo "NEXTAUTH_SECRET=$(openssl rand -hex 32)"
    echo "SALT=$(openssl rand -hex 16)"
    echo "ENCRYPTION_KEY=$(openssl rand -hex 32)"
    echo "POSTGRES_PASSWORD=$(openssl rand -hex 16)"
    echo "CLICKHOUSE_PASSWORD=$(openssl rand -hex 16)"
    echo "REDIS_AUTH=$(openssl rand -hex 16)"
    echo "MINIO_ROOT_USER=minio"
    echo "MINIO_ROOT_PASSWORD=$(openssl rand -hex 16)"
    echo "LANGFUSE_INIT_PROJECT_PUBLIC_KEY=pk-lf-$(uuid)"
    echo "LANGFUSE_INIT_PROJECT_SECRET_KEY=sk-lf-$(uuid)-$(openssl rand -hex 8)"
    echo "LANGFUSE_INIT_USER_EMAIL=operador@conexotech.com.br"
    echo "LANGFUSE_INIT_USER_PASSWORD=$(openssl rand -hex 18)"
  } > "$env_path"
  echo "infra/langfuse/.env criado com segredos locais (fora do Git)"
else
  echo "infra/langfuse/.env ja existe; mantido"
fi

motor_env="$raiz/.env"
if [ -f "$motor_env" ]; then
  pub="$(grep '^LANGFUSE_INIT_PROJECT_PUBLIC_KEY=' "$env_path" | cut -d= -f2-)"
  sec="$(grep '^LANGFUSE_INIT_PROJECT_SECRET_KEY=' "$env_path" | cut -d= -f2-)"
  grep -q '^LANGFUSE_PUBLIC_KEY=' "$motor_env" || echo "LANGFUSE_PUBLIC_KEY=$pub" >> "$motor_env"
  grep -q '^LANGFUSE_SECRET_KEY=' "$motor_env" || echo "LANGFUSE_SECRET_KEY=$sec" >> "$motor_env"
  grep -q '^LANGFUSE_HOST=' "$motor_env" || echo "LANGFUSE_HOST=http://127.0.0.1:3100" >> "$motor_env"
fi

docker compose -f "$dir/docker-compose.yml" up -d
for i in $(seq 1 40); do
  if curl -fsS "http://127.0.0.1:3100/api/public/health" >/dev/null 2>&1; then
    echo "Langfuse saudavel: http://localhost:3100"
    exit 0
  fi
  sleep 10
done
echo "Langfuse nao respondeu a tempo; veja os logs do langfuse-web" >&2
exit 1
