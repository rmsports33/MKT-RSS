#!/usr/bin/env bash
# Sobe o SearXNG local (loopback) gerando o segredo apenas se faltar.
set -euo pipefail
dir="$(cd "$(dirname "$0")" && pwd)"
settings="$dir/settings.yml"
if [ ! -f "$settings" ]; then
  cp "$dir/settings.example.yml" "$settings"
  echo "settings.yml criado a partir do exemplo"
fi
if grep -q "TROQUE_POR_SEGREDO" "$settings" || ! grep -q "secret_key:" "$settings"; then
  segredo="$(openssl rand -hex 32)"
  if grep -q "secret_key:" "$settings"; then
    sed -i "s|secret_key: \"TROQUE[^\"]*\"|secret_key: \"$segredo\"|" "$settings"
  else
    sed -i "s|^server:|server:\n  secret_key: \"$segredo\"|" "$settings"
  fi
  echo "secret_key local gerada (fora do Git)"
fi
docker compose -f "$dir/docker-compose.yml" up -d
for i in $(seq 1 30); do
  if curl -fsS "http://127.0.0.1:8888/search?q=test&format=json" >/dev/null 2>&1; then
    echo "SearXNG saudavel: http://127.0.0.1:8888"
    exit 0
  fi
  sleep 5
done
echo "SearXNG nao respondeu a tempo; veja os logs do container" >&2
exit 1
