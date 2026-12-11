# SearXNG local (Fase 2)

Buscador interno para descoberta de fontes complementares oficiais.
Escuta **somente em loopback** (`127.0.0.1:8888`) e nunca é fonte aprovada:
resultados entram no motor como candidatos `PENDING_HUMAN_REVIEW`.

## Subir

```powershell
Copy-Item infra/searxng/settings.example.yml infra/searxng/settings.yml
# Edite settings.yml: troque secret_key por um segredo longo gerado localmente
#   python -c "import secrets; print(secrets.token_hex(32))"
docker compose -f infra/searxng/docker-compose.yml up -d
```

## Ligar no motor

No `.env` local (não versionado):

```
CONEXO_SEARXNG_URL=http://127.0.0.1:8888
```

Sem essa variável, `descobrir_fontes_candidatas` mantém o comportamento
anterior (somente feeds RSS). Com ela, até `limite` candidatos da web são
somados aos de RSS, com o mesmo filtro de sobreposição de título e resumo
pendente de apuração.

## Parar / remover

```powershell
docker compose -f infra/searxng/docker-compose.yml down
```
