# Unificação das pilhas de LLM — relatório (23/12/2026)

Base: `origin/master` @ `9b8685c` (worktree `feat/unificacao-llm`, local).
Sem publicação, sem WordPress, sem Gate assinado.

## O que mudou

| Arquivo | Mudança |
|---|---|
| `mkt_flow_p0/llm_contract.py` (novo) | contrato único: `LLMRequest`, `LLMResult`, `ProviderUnavailable`, `ERROR_KINDS`, `FALLBACK_KINDS` |
| `mkt_flow_p0/llm_client.py` | executor único `execute()`: orçamento TPM, tentativa → classificação → retentativa/backoff → 429 por escopo → fallback local → resultado sanitizado; transporte HTTP único (POST/GET); `ProviderBudget`/`BUDGET`; provedor local `opencode`; `CompatClient` (forma SDK) e `chamar_json` legado como adaptadores finos |
| `mkt_flow_p0/provider_budget.py` | deixou de ter laço próprio: reexporta a implementação única e mantém só telemetria Langfuse best-effort |
| `mkt_flow_p0/opencode_fallback.py` | `deadline` opcional para limitar o tempo TOTAL da cascata; cascata/descoberta preservadas |
| `mkt_flow_p0/rewriter.py` | `_get_client()` não importa mais `groq`; devolve `CompatClient` sobre o transporte único |
| `tests/test_llm_unificado.py` (novo) | 9 testes dos comportamentos obrigatórios |
| `docs/UNIFICACAO_LLM_INVENTARIO.md` | inventário `caminho:linha` de todos os chamadores |

## O que foi preservado

- Nomes públicos já importados por consumidores/testes: `LLMClient`, `LLMResult`,
  `ProviderUnavailable`, `ProviderBudget`, `BUDGET`, `chamar_json`,
  `modelo_disponivel`, `estimar_tokens`, `escopo_do_limite`,
  `retry_after_exportado`, `_registrar_langfuse`, `_http_transport`,
  `_NoRedirectHandler`.
- Contrato legado `{"response": ...}` / `{"erro", "error_code",
  "limit_scope", "retry_after_seconds"}` e o `LLMResult` (provedor, modelo,
  tokens, `prompt_sha256`, `attempts`).
- 429 por minuto espera e retenta; 429 diário vai ao fallback; 401/403 não
  retenta; 413 vira `invalid_request`; fallback local só com
  `CONEXO_OPENCODE_FALLBACK=1`; falha do fallback preserva o erro original.
- Reparo de JSON forçado (uma vez, sem `response_format`), janela de orçamento
  compartilhada com lock, telemetria sem conteúdo, descoberta de modelos
  (catálogo do provedor + descoberta OpenCode), nenhuma chave/corpo em log.

## O que divergiu (intencional e documentado)

1. Mensagem de 429 deixou de citar "Groq" (agora é genérica do provedor).
   Código, escopo e `retry_after` continuam iguais; 2 asserções de teste foram
   atualizadas.
2. `invalid_request` não tenta mais o fallback local: reenviar um pedido
   quebrado a outro provedor só gasta cota. O erro sanitizado é preservado.
3. O transporte HTTP não expõe o corpo do provedor (regra de segurança), então
   o reparo de JSON também é tentado em HTTP 400, não só quando o texto do erro
   menciona "json".
4. O orçamento continua opt-in no caminho do intake (`LLMClient.chat` sem
   `budget`): habilitá-lo por padrão faria o primeiro pedido grande dormir 60 s
   sem que nada tivesse sido consumido na janela. O executor suporta orçamento
   nos dois caminhos quando o chamador o passa.
5. `opencode_fallback.chamar_via_opencode` ganhou `deadline` opcional (tempo
   total); sem o argumento o comportamento antigo é idêntico.

Fora do núcleo `mkt_flow_p0` (registrado, não alterado): `scripts/run_mda_live_ab_once.py`
e `redator-artigo-blogs/src/evergreen.py` ainda criam clientes SDK próprios
(variaveis/parametros especificos do provedor).

## Suíte

`python -m pytest -q` no worktree: **2416 passed, 14 skipped, 72 subtests
passed, 0 failed** apos o merge com `origin/master` (`ad67697`).

As 7 falhas que existiam na base original `9b8685c` foram corrigidas no proprio
master depois dela; estao registradas aqui por transparencia historica:

1. `tests/test_imagem_fabricante.py::test_imagem_fabricante_valida`
2. `tests/test_intake_auditor.py::test_autoauditoria_pacote_completo_e_delimitador_com_nonce`
3. `tests/test_intake_auditor.py::test_auditor_max_tokens_repassado_quando_informado`
4. `tests/test_intake_linter.py::test_limiar_em_tabela_sem_citacao_avisa`
5. `tests/test_integrated_closure_20261128.py::test_cadeia_integrada_com_consumidor_gate_e_writer_sintetico`
6. `tests/test_pacote_canonico_rss.py::test_monta_pacote_com_registros_honestos`
7. `tests/test_pipeline_versioning_integration.py::test_pipeline_passa_db_path_para_atualizar_handoff_revisao`

Correção separada necessária para a coleta da suíte completa:
`docs/evidencias/ab-cego-20261129/private/wrapper_ab.py` fixava um caminho
absoluto de outro checkout; agora deriva a raiz do próprio arquivo. Sem isso, os
testes de `tests/` importavam outra cópia de `mkt_flow_p0` e falhavam na coleta.

## Teste real com provedor (23/12/2026)

Uma chamada supervisionada com credencial de ambiente (nunca exibida): PASS.
Provedor groq, modelo real `openai/gpt-oss-120b`, 77 tokens de prompt e 45 de
resposta; custo `null` (o adaptador não tem tabela de preço). Uma primeira
tentativa com teto de 20 tokens foi truncada (`finish_reason=length`) e
recusada corretamente pelo adaptador.

## Limite honesto

O único caminho de chamada do núcleo de produção passa pelo executor único;
os adaptadores legados (`chamar_json`, `CompatClient`) não têm transporte,
orçamento ou retentativa próprios. A verificação automatizada usa transportes
falsos; a única chamada real foi a registrada acima.
