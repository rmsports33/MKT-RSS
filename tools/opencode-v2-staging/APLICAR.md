# Como aplicar o staging (somente após validação)

Este diretório contém arquivos **preparados, mas NÃO aplicados**. V1 e V2 leem os mesmos
caminhos de configuração, então copiar antes da hora pode quebrar a V1 que ainda está em uso.

## Antes de começar

1. Confirme o backup integral:
   `C:\Users\LIVE2PC\opencode-v1-backup_20261204_150117\`
   (contém `config-opencode\` com 8.727 arquivos e `opencode-mem-data\` com 15 arquivos).
2. Feche **todas** as sessões OpenCode (evita o lock do Turso local do ai-memory).
3. Rode a auditoria final e guarde o baseline:
   ```powershell
   cd C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS
   python tools/opencode_v2_audit.py --out tools/opencode-v2-staging/baseline_final.json
   ```

## Passo 1 — Atualizar o binário do PATH

```powershell
scoop update opencode
opencode --version        # esperado: opencode v2.4.x
```

Alternativa sem mexer no scoop: usar diretamente o CLI já instalado no Desktop:
`C:\Users\LIVE2PC\AppData\Roaming\ai.opencode.desktop\cli\2.4.4-x64\opencode-cli.exe`

## Passo 2 — Aplicar a config global convertida

```powershell
# Mesclar (NAO sobrescrever cegamente): o arquivo abaixo ja contem
# TODOS os servidores e providers do estado atual, convertidos.
Copy-Item `
  tools\opencode-v2-staging\opencode.jsonc.v2 `
  "$env:USERPROFILE\.config\opencode\opencode.jsonc"
```

> O `opencode.json` antigo pode permanecer: a V2 mescla ambos. Se quiser evitar
> duplicidade de MCP, mova-o para o backup após confirmar que os 6 servidores
> aparecem em `opencode mcp list`.

## Passo 3 — Aplicar os agents do teste cego

```powershell
Copy-Item tools\opencode-v2-staging\agents\*.md `
  "$env:USERPROFILE\Documents\GitHub\MKT-RSS\.opencode\agents\" -Force
```
(criar a pasta `.opencode\agents` se não existir; a V2 ainda reconhece `.opencode\agent`)

**Por que isso é necessário:** o campo `temperature: 0.0` do juiz e `0.3` dos produtores
é ignorado no V2. Os arquivos convertidos usam `model: groq/...#temp00` / `#temp03`,
e os variants correspondentes já estão declarados no `opencode.jsonc.v2`.

## Passo 4 — Plugin ai-memory (decisão sua)

O plugin está **inoperante desde 19/10/2026** (log: auto-capture desligado por falta de
provider/modelo + lock do banco entre sessões). Duas opções:

- **Manter parado:** não fazer nada. Os dados (inclusive o modelo ONNX de 522 MB)
  permanecem em `~/.opencode-mem/` e o `MEMORY.md` estático continua funcionando.
- **Reativar:** configurar `opencodeProvider`/`opencodeModel` em `opencode-mem.jsonc`,
  reduzir sessões simultâneas e re-gerar o hook:
  ```powershell
  ai-memory install-hooks --agent opencode2 --apply
  ```
  O arquivo gerado usa a API V2 (`import { Plugin } from "@opencode/plugin"` /
  `Plugin.define`), então funciona na V2.

## Passo 5 — Validar

```powershell
cd C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS
python tools/opencode_v2_validate.py --baseline tools/opencode-v2-staging/baseline_final.json --pre-migration
```
(deve retornar `BASELINE_OK`; o único check pendente é `external_directory_explicito`,
que passa a valer após o Passo 2. Para validar **depois** de migrar, rode o mesmo comando
sem a flag — deve retornar `PASS`.)

Checar também na TUI:
- `/mcps` → exa e jina conectados; github aguardando PAT.
- `/agents` → produtor-a, produtor-b, juiz-1 visíveis como subagents.
- `/pesquisar` → comando disponível.
- Coleta RSS: `python rss_queue_collect.py --listar --limit 3`.

## Passo 6 — Só depois de tudo verde

Remover a V1 se não for mais necessária:
```powershell
scoop uninstall opencode
```

## Reversão

Restaurar de `C:\Users\LIVE2PC\opencode-v1-backup_20261204_150117\config-opencode\`
para `~/.config/opencode/` e reinstalar V1 via `scoop install versions/opencode1`.
