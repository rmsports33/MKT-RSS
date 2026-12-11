# Langfuse local (Fase 3)

Observabilidade das chamadas de IA do motor (custo, tokens, latência, erros),
somente em loopback: painel em `http://localhost:3100`.

## Subir

```powershell
# 1) crie infra/langfuse/.env a partir do .env.example com segredos locais
# 2) gere chaves do projeto e coloque no .env do motor (raiz, nao versionado):
#    LANGFUSE_PUBLIC_KEY=pk-lf-...
#    LANGFUSE_SECRET_KEY=sk-lf-...
#    LANGFUSE_HOST=http://127.0.0.1:3100
docker compose -f infra/langfuse/docker-compose.yml up -d
```

Sem as variáveis `LANGFUSE_*` no `.env` do motor, nenhuma telemetria é
enviada e o comportamento de geração não muda. Com as chaves, cada chamada
de `provider_budget.chamar_json` registra uma geração (modelo, tokens,
latência, provedor/erro) — **sem conteúdo bruto** de prompts/respostas.

## Parar

```powershell
docker compose -f infra/langfuse/docker-compose.yml down
```
