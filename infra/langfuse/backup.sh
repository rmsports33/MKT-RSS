#!/usr/bin/env bash
# Backup dos volumes do Langfuse local (historico de chamadas).
# Para o stack antes de copiar (arquivos de banco mudando = tar inconsistente).
# Uso: infra/langfuse/backup.sh [--dry-run]
set -uo pipefail
dir="$(cd "$(dirname "$0")" && pwd)"
hoje="$(date +%Y%m%d)"
destino="$HOME/.local/share/conexo/backups/langfuse-$hoje"
volumes="$(docker volume ls --format '{{.Name}}' | grep '^langfuse_' || true)"
if [ -z "$volumes" ]; then
  echo "nenhum volume langfuse_* encontrado" >&2
  exit 1
fi
if [ "${1:-}" = "--dry-run" ]; then
  echo "DRY-RUN: para o stack, copia volumes para $destino e religa"
  echo "$volumes" | sed 's/^/ - /'
  exit 0
fi
mkdir -p "$destino"
fails=0
docker compose -f "$dir/docker-compose.yml" stop >/dev/null
for v in $volumes; do
  echo "backup: $v"
  docker run --rm -v "$v:/data" -v "$destino:/backup" alpine tar czf "/backup/$v.tgz" -C /data . || fails=$((fails+1))
done
docker compose -f "$dir/docker-compose.yml" up -d >/dev/null
ls -lh "$destino"
if [ "$fails" -gt 0 ]; then
  echo "backup com $fails falha(s)" >&2
  exit 1
fi
echo "Backup concluido em $destino (stack religado)"
