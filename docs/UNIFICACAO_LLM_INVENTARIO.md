# Inventário das chamadas de LLM (etapa 1)

Data: 23/12/2026
Base: `origin/master` @ `9b8685c` (worktree `feat/unificacao-llm`).
Somente leitura: nenhum chamador foi alterado nesta etapa.

Três mecanismos se sobrepõem hoje:

| Mecanismo | Arquivo | Papel atual |
|---|---|---|
| Adaptador novo | `mkt_flow_p0/llm_client.py` | transporte HTTP urllib, validação de chave/modelo, fallback entre provedores, sem orçamento/retentativa própria |
| Orçamento/resiliência | `mkt_flow_p0/provider_budget.py` | janela TPM, backoff, 429 por escopo, fallback local, telemetria Langfuse |
| Fallback local | `mkt_flow_p0/opencode_fallback.py` | cascata de modelos no servidor OpenCode local + descoberta |

## Chamadores por mecanismo

### A. `llm_client.LLMClient` (adaptador novo)

| Chamador | Linha | Uso |
|---|---|---|
| `mkt_flow_p0/intake_generation.py` | 25 | import `LLMClient, ProviderUnavailable` |
| `mkt_flow_p0/intake_generation.py` | 278 | `client.chat(provider, messages, ...)` |
| `mkt_flow_p0/intake_generation.py` | 359 | `LLMClient()` no `main` |
| `mkt_flow_p0/intake_auditor.py` | 20 | import |
| `mkt_flow_p0/intake_auditor.py` | 130 | `client.chat(...)` (auditoria de texto) |
| `mkt_flow_p0/intake_auditor.py` | 162 | `client.chat(...)` (auditoria de visão) |
| `mkt_flow_p0/intake_auditor.py` | 238 | `LLMClient()` no `main` |
| `mkt_flow_p0/intake_pipeline.py` | 19 | import |
| `mkt_flow_p0/intake_pipeline.py` | 53 | `LLMClient()` |
| `mkt_flow_p0/intake_corrector.py` | 52 | `client.chat(...)` (cliente vem do pipeline) |
| `tests/test_intake_generation.py` | 15 | import de `LLMResult, ProviderUnavailable` |
| `tests/test_llm_client.py` | 3 | import e exercício do adaptador |

### B. `provider_budget.chamar_json` + `modelo_disponivel` + `BUDGET`

| Chamador | Linhas | Uso |
|---|---|---|
| `mkt_flow_p0/rewriter.py` | 248, 249, 260, 280, 426 | import, descoberta de modelo, chamada principal, reparo JSON, status do orçamento |
| `mkt_flow_p0/affiliate_block.py` | 141-143, 153, 156, 165, 190, 233 | cliente Groq, descoberta, chamada e reparo, status |
| `mkt_flow_p0/editorial_development.py` | 25-31, 117-126 | cliente, descoberta, chamadas de revisão/desenvolvimento |
| `mkt_flow_p0/editorial_secondary_analysis.py` | 347-355 | cliente, descoberta, chamada |
| `mkt_flow_p0/editorial_import.py` | 15, 221 | `BUDGET.status()` no diagnóstico |
| `pipeline_rss.py` | 202 | indireto: importa `reescrever_materia` do rewriter |
| `tests/test_provider_budget.py` | 11-13, 33-135 | orçamento, escopo, retry, descoberta |
| `tests/test_opencode_fallback.py` | 14-15, 100-206 | fallback local e 429 |
| `tests/test_affiliate_block.py` | 139-190 | monkeypatch de `chamar_json`/`modelo_disponivel` |
| `tests/test_editorial_review_sentence_id.py` | 60-77 | patch de `chamar_json`/`modelo_disponivel` |
| `tests/test_editorial_substance.py` | 387 | patch de `provider_budget.time.sleep` |
| `tests/test_langfuse_tracing.py` | 2, 29-40 | telemetria |
| `tests/conftest.py` | 34-43 | reset do singleton `BUDGET` |

### C. `opencode_fallback` (fallback local)

| Chamador | Linhas | Uso |
|---|---|---|
| `mkt_flow_p0/provider_budget.py` | 246-251 | fallback após 429 |
| `mkt_flow_p0/provider_budget.py` | 272-277 | fallback para outros erros |
| `tests/test_opencode_fallback.py` | 14-15, 18-248 | cascata, descoberta, prompt, falhas |

### D. Cliente SDK criado diretamente (fora do adaptador)

| Chamador | Linhas | Uso |
|---|---|---|
| `mkt_flow_p0/rewriter.py` | 67-82 | `Groq(api_key=...)` (fonte do cliente da pilha B) |
| `redator-artigo-blogs/src/evergreen.py` | 42-45 | `OpenAI(...)` do subprojeto (fora do núcleo `mkt_flow_p0`) |
| `scripts/run_mda_live_ab_once.py` | 199, 227 | `Groq(...)` em script operacional |

## Sobreposições observadas

1. Duas validações de chave/modelo: `llm_client.LLMClient.chat` e
   `rewriter._get_client` + `modelo_disponivel`.
2. Duas políticas de fallback: `LLMClient.chat_with_fallback` (entre provedores
   OpenAI-compatíveis) e `provider_budget._fallback_opencode` (fallback local).
3. Classificação de erro em dois vocabulários: `ProviderUnavailable.kind`
   (`config/invalid_request/rate_limited/transient/invalid_response`) e
   `provider_budget.codigo_do_erro` (`PROVIDER_AUTH/RATE_LIMIT/...`).
4. Orçamento só existe na pilha B; a pilha A não passa por `ProviderBudget`.
5. Descoberta de modelo em dois lugares: `modelo_disponivel` (catálogo Groq via
   SDK) e `opencode_fallback._descobrir_modelos_livres` (catálogo local).

## Alvo da unificação

Um único executor (orçamento → tentativa → classificação → retentativa/backoff
→ 429 por escopo → fallback local → resultado sanitizado) compartilhado pelas
duas entradas, com transporte HTTP único e o fallback local registrado como
provedor. As listas estáticas de modelos só permanecem como último recurso
quando a descoberta dinâmica não está disponível.
