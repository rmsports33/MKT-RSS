#!/usr/bin/env bash
# Backup dos volumes do Langfuse local (historico de chamadas).
# Uso: infra/langfuse/backup.sh [--dry-run]
set -euo pipefail
hoje="$(date +%Y%m%d)"
destino="$HOME/.local/share/conexo/backups/langfuse-$hoje"
volumes="$(docker volume ls --format '{{.Name}}' | grep '^langfuse_' || true)"
if [ -z "$volumes" ]; then
  echo "nenhum volume langfuse_* encontrado" >&2
  exit 1
fi
if [ "${1:-}" = "--dry-run" ]; then
  echo "DRY-RUN: backup para $destino"
  echo "$volumes" | sed 's/^/ - /'
  exit 0
fi
mkdir -p "$destino"
for v in $volumes; do
  echo "backup: $v"
  docker run --rm -v "$v:/data" -v "$destino:/backup" alpine tar czf "/backup/$v.tgz" -C /data .
done
ls -lh "$destino"
echo "Backup concluido em $destino"
