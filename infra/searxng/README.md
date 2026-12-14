# SearXNG local (Fase 2)

Buscador interno para descoberta de fontes complementares oficiais.
Escuta **somente em loopback** (`127.0.0.1:8888`) e nunca é fonte aprovada:
resultados entram no motor como candidatos `PENDING_HUMAN_REVIEW`.

## Subir (recomendado: bootstrap)

```powershell
# Windows: gera o segredo local se faltar, sobe e aguarda saude
infra/searxng/bootstrap.ps1
```
```bash
# Linux/macOS:
infra/searxng/bootstrap.sh
```

Manual, se preferir: copie `settings.example.yml` para `settings.yml`,
troque `secret_key` por um segredo longo gerado localmente e rode
`docker compose -f infra/searxng/docker-compose.yml up -d`.
O SearXNG é sem estado (sem volume de dados): recriar numa máquina nova é só subir de novo.

## Ligar no motor

No `.env` local (não versionado):

```
CONEXO_SEARXNG_URL=http://127.0.0.1:8888
CONEXO_SEARXNG_AUTOSTART=1
```

Com o autostart ligado, o motor **sobe o container sob demanda** quando
precisa buscar e ele está parado (não precisa deixar sempre no ar). Sem a
variável, vale o comportamento anterior (só responde se já estiver no ar).

**Automação no OpenCode:** o plugin de projeto
`.opencode/plugins/searxng-autostart.js` acorda Docker + SearXNG antes de
comandos de pesquisa e **desliga após 15 min sem uso**
(`SEARXNG_IDLE_STOP_MINUTES` ajusta). Ele carrega na próxima sessão do
OpenCode neste repositório. Uso manual continua via bootstrap/compose.

Sem essa variável, `descobrir_fontes_candidatas` mantém o comportamento
anterior (somente feeds RSS). Com ela, até `limite` candidatos da web são
somados aos de RSS, com o mesmo filtro de sobreposição de título e resumo
pendente de apuração.

## Parar / remover

```powershell
docker compose -f infra/searxng/docker-compose.yml down
```
