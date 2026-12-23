# MCP local do intake

Porta de entrada única para ferramentas de IA (OpenCode, ChatGPT, Muse ou um
bot) acionarem o motor de conteúdos sem receber credenciais.

## O que ele expõe

| Ferramenta | Faz | Não faz |
|---|---|---|
| `submit_package` | valida um pacote `conexo-intake/1` e cria/reaproveita um job | não gera nem escreve |
| `job_status` | lê o estado do job | não altera |
| `generate_article` | gera o rascunho local (reaproveita se já existe) | não publica |
| `lint_article` | roda o linter determinístico | não corrige |
| `audit_article` | roda o auditor de IA (outro provedor é recomendado) | não aprova |
| `style_check` | roda gramática/estilo (LanguageTool + Vale) | não corrige nem aprova |
| `release_status` | checklist dos 4 itens do Gate (leitura) | não assina, não publica |
| `grammar_fix` | propõe correções com LLM e aplica só as validadas (grava `.corrigido.md`) | não sobrescreve o rascunho, não aprova |
| `draft_plan` | mostra o plano de rascunho WordPress (dry-run) | **nunca escreve no WordPress** |

Não existe ferramenta de `publish`, `schedule`, `shell`, leitura livre de
arquivo ou acesso a segredo.

## Segurança

- Transporte **stdio**: o cliente inicia o processo; não há porta de rede.
- Credenciais ficam no processo do motor (`WP_*`, chaves de provedor). O cliente
  MCP recebe só `job_id` e relatórios.
- Caminhos aceitos apenas sob `CONEXO_MCP_ROOTS` (separadas por `;` no Windows
  ou `:` no Linux). Padrão: diretório atual.
- O banco guarda metadados e caminhos, nunca chaves.

## Instalação

```bash
pip install -r requirements/mcp.txt
```

`style_check` é opcional: usa LanguageTool local (`LANGUAGETOOL_URL`,
padrão `http://127.0.0.1:8010/v2/check`) e Vale (`VALE_BIN`). Ferramenta
ausente vira `unavailable`, nunca PASS.

## Execução

```bash
python -m mkt_flow_p0.intake_mcp
```

Variáveis úteis:

```
CONEXO_MCP_ROOTS=C:\Users\LIVE2PC\Desktop\MY PROJECTS FLOW
CONEXO_INTAKE_DB=intake-pipeline-out\intake_jobs.db
CONEXO_INTAKE_OUT=intake-pipeline-out
```

## Configuração no OpenCode

```jsonc
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "conexo-intake": {
      "type": "local",
      "command": ["python", "-m", "mkt_flow_p0.intake_mcp"],
      "enabled": true,
      "environment": {
        "CONEXO_MCP_ROOTS": "C:\\Users\\LIVE2PC\\Desktop\\MY PROJECTS FLOW"
      }
    }
  }
}
```

## Testes

```bash
python -m pytest tests/test_intake_jobs.py tests/test_intake_mcp.py -q
```
