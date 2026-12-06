# Plano de migração OpenCode V1 → V2 — 04/12/2026

**Objetivo:** preservar integralmente o que funciona hoje e preparar a migração para a
versão mais recente do OpenCode, sem aplicar mudanças destrutivas antes da validação.

## 1. Estado descoberto (inventário auditado)

### 1.1 Duas versões coexistem na máquina

| Binário | Caminho | Versão | Papel |
|---------|---------|--------|-------|
| `opencode` no PATH (scoop) | `C:\Users\LIVE2PC\scoop\shims\opencode.exe` | **1.18.32** | CLI usado por scripts/shell. `scoop info` mostra atualização 2.4.1 disponível. |
| CLI embutido no Desktop | `C:\Users\LIVE2PC\AppData\Roaming\ai.opencode.desktop\cli\2.4.4-x64\opencode-cli.exe` | **2.4.4** | `serve --service` — é o backend da aplicação desktop (ambiente onde os agentes rodam). |

**Consequência:** `opencode --version` no PowerShell reporta 1.18.32, mas o Desktop já
executa a V2.4.4. Comandos `opencode mcp ...` via shell falam com a V1.

### 1.2 Configurações ativas (caminhos compartilhados V1/V2)

| Arquivo | Conteúdo relevante |
|---------|--------------------|
| `~/.config/opencode/opencode.jsonc` | `permission` (V1) com websearch/webfetch allow, `instructions` (`instructions/pesquisa-web.md`, `MEMORY.md`), `provider` com `opencode`/`opencode-go`/`nvidia` e `reasoningEffort: high`, MCP V2-style `mcp.servers` (notion, exa, jina) |
| `~/.config/opencode/opencode.json` | `mcp` V1-style: `ai-memory` (local), `hostinger`, `github` (remoto `api.githubcopilot.com/mcp/`, `oauth:false`, header PAT via `{env:GITHUB_PERSONAL_ACCESS_TOKEN}`) |
| `~/.config/opencode/opencode-mem.jsonc` | 374 linhas de config do ai-memory (embeddings Nomic locais, auto-capture, web UI 4747, perfil, retenção) |
| `~/.config/opencode/plugins/ai-memory-opencode2.ts` | Plugin V1 (1424 linhas): hooks `session.prompt/context`, `tool.execute.before/after`, captura para `http://127.0.0.1:49374` |
| `~/.config/opencode/package.json` | `@opencode-ai/plugin: 1.18.21` (API V1) |
| `~/.config/opencode/commands/pesquisar.md`, `instructions/pesquisa-web.md`, `MEMORY.md` | Comando e instruções globais em Markdown (compatíveis V2) |
| `~/.config/opencode/skills/` (13) e `skills-library/` (8) | Skills em markdown (compatíveis V2) |
| `MKT-RSS/.opencode/agent/` | `produtor-a.md`, `produtor-b.md`, `juiz-1.md` — frontmatter V1 (`mode`, `temperature`, `permission`) |

### 1.3 Estado operacional do ai-memory (verificado ao vivo)

- Portas **49374 (MCP)** e **4747 (web UI)**: **não escutando**.
- Nenhum processo `ai-memory.exe` ativo; os 6 processos `node` ativos são do `exa-mcp-server`.
- `mcp list`: `ai-memory ✗ failed — Connection closed`.
- Log `~/.opencode-mem/opencode-mem.log` (19/10/2026):
  - `Auto-capture disabled by configuration` — falta `opencodeProvider`/`opencodeModel`/`memoryModel`.
  - `Turso ready gate failed ... Locking error: File is locked by another process` — conflito de lock com múltiplas sessões OpenCode abertas.
- Dados persistidos em `~/.opencode-mem/data/`: modelo ONNX nomic-embed-text-v1 (547 MB), `user-prompts.db` (176 KB), `metadata.db`, `skills.db`.

**Conclusão:** o ai-memory está **preservado em disco mas inoperante desde 19/10/2026**.
Nada depende dele hoje; a memória efetiva em uso é o `MEMORY.md` estático (carregado via `instructions`).

### 1.4 O que estqa funcionando e deve ser preservado

1. Coleta RSS: `rss_queue_collect.py`, `fila_pautas.py`, `content_filter.py`, `product_catalog.py`, `research_candidates.py`, `rss_editorial_triage.py`, `pipeline_rss.py --queue-only`.
2. 6 feeds ativos (OlharDigital removido em 04/12/2026).
3. Workflow `.github/workflows/daily.yml` (coleta diária 12:00 UTC, sem IA/WP).
4. Banco Turso `mkt-rss-homolog` (secrets restaurados pelo proprietário no Environment `rss-homolog`).
5. Config global de modelos com `reasoningEffort: high`.
6. `MEMORY.md` + `instructions/pesquisa-web.md` + skill `pesquisa-conexotech`.
7. Skills instaladas, comando `/pesquisar`, MCP `exa` e `jina` conectados.
8. Agents do teste cego A/B (`produtor-a`, `produtor-b`, `juiz-1`).
9. GitHub MCP recentemente adicionado (requer PAT do proprietário em `GITHUB_PERSONAL_ACCESS_TOKEN`).

## 2. Riscos da migração (por que não aplicar direto)

| Risco | Arquivo afetado | Mitigação |
|-------|-----------------|-----------|
| Plugin ai-memory V1 não roda no V2 | `plugins/ai-memory-opencode2.ts` | Regenerar com `ai-memory install-hooks --agent opencode2 --apply` **após** migração; ou manter desativado (já está inoperante) |
| `temperature` dos agents é ignorado no V2 | `.opencode/agent/*.md` | Converter para `#variant` de modelo (`groq/...#temp03`, `#temp00`) |
| `permission` → `permissions` com actions novos (`bash`→`shell`) | agents + `opencode.jsonc` | Converter no staging |
| `external_directory` passa a `allow` por padrão no V2 | comportamento global | Adicionar regra explícita `ask` se desejar manter V1 |
| `plugin` → `plugins`, `package` node | config + `package.json` | Atualizar dependência para API V2 |
| Binário substituído (`scoop update`) | PATH | Manter backup; validar antes de desinstalar V1 |

## 3. Backup realizado

```
C:\Users\LIVE2PC\opencode-v1-backup_20261204_150117\
├── config-opencode\      (8.727 arquivos; copia integral de ~/.config/opencode)
└── opencode-mem-data\    (15 arquivos; copia integral de ~/.opencode-mem)
```

## 4. Arquivos de preparação (staging — NÃO aplicados)

| Arquivo | Finalidade |
|---------|-----------|
| `tools/opencode_v2_audit.py` | Auditoria somente leitura do estado atual (inventário + health check) |
| `tools/opencode_v2_validate.py` | Validação pós-migração (compara estado contra o baseline) |
| `tools/opencode-v2-staging/opencode.jsonc.v2` | Config global convertida para formato V2 nativo |
| `tools/opencode-v2-staging/agents/*.md` | 3 agents convertidos (permissions + variants) |
| `tools/opencode-v2-staging/APLICAR.md` | Passo a passo manual para aplicar após validação |

**Regra de ouro:** V1 e V2 leem os **mesmos** caminhos de config. Portanto os arquivos de
staging ficam em `tools/` e **não** devem ser copiados para `~/.config/opencode/` até que
a decisão de migração seja tomada e o backup validado.

## 5. Procedimento de migração (quando o proprietário autorizar)

1. Fechar todas as sessões OpenCode (evita lock do Turso).
2. Confirmar backup (`opencode_v2_audit.py` com `--baseline`).
3. Atualizar via scoop: `scoop update opencode` (1.18.32 → 2.4.x).
   - Alternativa: usar diretamente o CLI 2.4.4 já embutido no Desktop.
4. Na TUI V2, pedir: *"Migrate my OpenCode configuration from V1 to native V2, preserving behavior and unrelated settings."*
5. Aplicar manualmente os agents convertidos do staging (ou pedir ao OpenCode para converter).
6. Regenerar o plugin ai-memory **somente se** desejar reativá-lo:
   `ai-memory install-hooks --agent opencode2 --apply` e configurar `opencodeProvider`/`opencodeModel`.
7. Rodar `tools/opencode_v2_validate.py` e comparar com o baseline.
8. Validar o fluxo real: coleta RSS, `/pesquisar`, teste cego A/B (comparar determinismo do juiz).
9. Somente após validação: remover V1 (`scoop uninstall opencode` se não usar mais).

## 6. Decisões que exigem o proprietário

- Ativar ou não o ai-memory (hoje inoperante; 547 MB de modelo em disco).
- Manter ou não a proteção `external_directory: ask` (V2 muda o padrão).
- Atualizar o CLI do PATH via scoop (substitui o binário V1).
- Aplicar os agents convertidos e aceitar o novo comportamento de `temperature` via variants.

## 7. Critério de sucesso

| Item | Antes | Depois (esperado) |
|------|-------|-------------------|
| Coleta RSS | 6 feeds, fila, 139 testes | Idêntico |
| Config modelos | `reasoningEffort: high` | Idêntico via `settings` |
| Skills / comandos / MEMORY.md | Ativos | Idênticos |
| MCP exa/jina/github | conectados (github depende de PAT) | Idênticos |
| Agents A/B | `temperature` no frontmatter | `temperature` via `#variant` |
| ai-memory | parado | parado (ou reativado explicitamente) |
| `external_directory` | ask (V1) | ask (se regra explícita aplicada) |

## 8. Execução realizada em 04/12/2026 (CONCLUÍDA)

| Ação | Resultado |
|------|-----------|
| Backup integral | ✅ `C:\Users\LIVE2PC\opencode-v1-backup_20261204_150117\` (8.727 + 15 arquivos) |
| `scoop update opencode` | ✅ 1.18.32 → **2.4.4** (`opencode --version` = `opencode v2.4.4`) |
| Config V2 aplicada | ✅ `~/.config/opencode/opencode.jsonc` (1.663 → 4.069 bytes) |
| `opencode.json` V1 | ✅ Renomeado para `opencode.json.v1-bak` (servidores consolidados no jsonc) |
| Agents convertidos | ✅ `produtor-a`, `produtor-b`, `juiz-1` com `#temp03`/`#temp00` em `.opencode/agent/` |
| `opencode mcp list` | ✅ 6 servidores visíveis: exa ✓, jina ✓, ai-memory ✗ (parado), github ✗ (sem PAT), hostinger ⚠, notion ⚠ |
| Validador pós-migração | ✅ **PASS 14/14** (`baseline_final.json`) |
| Testes de coleta RSS | ✅ 24/24 passaram |
| `external_directory: ask` | ✅ Presente na config V2 |

### Pendências após a migração (fora do escopo automático)

1. **GitHub MCP**: falha com `Authorization header is badly formatted` — o proprietário
   precisa definir `GITHUB_PERSONAL_ACCESS_TOKEN` no ambiente (não é possível criar token por aqui).
2. **ai-memory**: continua parado (`ConnectionRefused` em 127.0.0.1:49374) — decisão do
   proprietário entre manter parado ou reativar (configurar provider/modelo e re-gerar hook).
3. **2 testes preexistentes** em `test_pipeline_rss_gate_p0.py` continuam falhando
   (`acao='falha'` vs `'bloqueado'`) por mudanças de outra sessão em `wp_draft_staging.py`/
   `editorial_transport.py` — não relacionados à migração.

### Reversão (se necessária)

Restaurar `~/.config/opencode/` a partir do backup e reinstalar V1:
`scoop install versions/opencode1`. Os agents podem ser revertidos com
`git checkout -- .opencode/agent/`.
