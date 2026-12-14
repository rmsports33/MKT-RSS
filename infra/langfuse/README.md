# Langfuse local (Fase 3)

Observabilidade das chamadas de IA do motor (custo, tokens, latência, erros),
somente em loopback: painel em `http://localhost:3100`.

## Subir (recomendado: bootstrap)

```powershell
# Windows: gera segredos se faltar, liga no .env do motor, sobe e aguarda saude
infra/langfuse/bootstrap.ps1
```
```bash
# Linux/macOS:
infra/langfuse/bootstrap.sh
```

Manual, se preferir: crie `infra/langfuse/.env` a partir do `.env.example`
com segredos locais, coloque `LANGFUSE_PUBLIC_KEY`/`LANGFUSE_SECRET_KEY`/
`LANGFUSE_HOST` no `.env` do motor (raiz, não versionado) e rode
`docker compose -f infra/langfuse/docker-compose.yml up -d`.

Sem as variáveis `LANGFUSE_*` no `.env` do motor, nenhuma telemetria é
enviada e o comportamento de geração não muda. Com as chaves, cada chamada
de `provider_budget.chamar_json` registra uma geração (modelo, tokens,
latência, provedor/erro) — **sem conteúdo bruto** de prompts/respostas.

## Parar

```powershell
docker compose -f infra/langfuse/docker-compose.yml down
```

## Backup e restauração (histórico)

Os dados vivem em volumes Docker (`langfuse_langfuse_postgres_data`,
`langfuse_langfuse_clickhouse_data`, `langfuse_langfuse_minio_data`,
`langfuse_langfuse_redis_data`). Para levar o histórico para outra máquina:

```powershell
# Backup (com o stack parado ou em uso leve):
docker run --rm -v langfuse_langfuse_postgres_data:/data -v ${PWD}:/backup alpine tar czf /backup/langfuse-postgres.tgz -C /data .
# Restaurar numa máquina nova, ANTES do primeiro up:
#   docker volume create langfuse_langfuse_postgres_data
#   docker run --rm -v langfuse_langfuse_postgres_data:/data -v ${PWD}:/backup alpine tar xzf /backup/langfuse-postgres.tgz -C /data
# Depois suba com o mesmo .env (segredos iguais) via bootstrap.ps1.
```

Sem backup, o histórico de chamadas se perde na troca de máquina — o motor
continua funcionando normalmente.
