# CONEXO OS — FASE 5.4 — CORREÇÃO DA IDENTIDADE E PROTEÇÃO CONTRA BYPASS

**Data:** 03/12/2026
**Repositório:** `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS`
**Escopo:** correção do bloqueio crítico da Fase 5.4, contrato de identidade autenticada, proteção do broker e testes obrigatórios.
**Sem:** commits, pushes, merges, deploys, acesso WordPress/Turso remoto, provisionamento de chaves, leitura/impressão/alteração de segredos, `.env`, `git stash/reset/checkout/clean/restore`, exclusão de arquivos, `git add .`/`git add -A`, publicação ou agendamento real.

---

## 1. Estado inicial e final do Git

| Item | Inicial (confirmado antes de editar) | Final |
|------|--------------------------------------|-------|
| Diretório | `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS` | igual |
| Branch | `feat/editorial-quality-score-20261127` | igual |
| HEAD | `067968740f0c09c8fbabdfde4b73200f492adc88` | igual |
| Tracked modificados | 15 | 18 (+3 necessários ao escopo: `editorial_broker_transport.py`, `tests/conftest.py`, `tests/test_seo_transport_safety.py`) |
| Untracked | 77 | 92 (inclui novos módulos, suíte, scripts de validação e 6 cópias `.bak_fase54`) |
| Staged | 0 | 0 |

Os 15 arquivos tracked previamente modificados foram preservados; nenhum foi descartado. Antes de editar, foram criadas cópias `.bak_fase54` dos seis arquivos alterados. Relatórios anteriores (`Fase5_1`, `Fase5_2`, `Fase5_PREPARACAO`, `RECUPERACAO_PERSISTENCIA`, `Fase5_3`) permanecem intactos.

---

## 2. Mapa dos caminhos de publicação

| Caminho | Ponto de entrada | Autenticação | Autorização | Integridade |
|---------|------------------|--------------|-------------|-------------|
| `stage` | `publish_package(intent="stage")`; `stage_rss_draft` (`wp_draft_staging.py:89`); `publicar_pagina` (`wp_publisher.py:113`); `pipeline_rss.py:135` | Legada: `operator_identity` com `db_path` (política documentada); sem `db_path`, modo legado | Gate canônico `validator.evaluate` | Chave HMAC ≥32 bytes, nonce, readback |
| `draft` | `publish_package(intent="draft")` | Mesma política de `stage` | Gate canônico | Idem |
| `publish` (modo assinado) | `publish_package(intent="publish")` — `editorial_transport.py:98` | **Nova:** `OperatorAuthenticator.authenticate(auth_context)` no início da função, antes de qualquer ramo | **`authorize(operador, "publish", recurso)`** | Gate canônico, versão/hashes/cadeia/aprovação, trace confiável, HMAC, SEO estrito, readback |
| `schedule` (modo assinado) | `publish_package(intent="schedule")` | Mesma guarda, com `action="schedule"` | Vinculada à ação `schedule` e ao recurso | Idem + `post_date_gmt` |
| `publish`/`schedule` (broker) | `publish_package` delega em `:125–134`, ou chamada direta a `publish_via_broker` (`editorial_broker_transport.py:44`) por `tools/publish_owner_approved.py:117`, `tools/schedule_owner_approved_wordpress.py:112` | **Nova:** autenticador no broker, após destino/versão e antes da guarda do Revisor e de qualquer GET/POST | `authorize(operador, intent, recurso de versão/post)` | Destino WP autenticado, `publication_reference`, owner release vinculado à versão/data, certificado do Revisor, E1/E2, HMAC, readback |
| Alternativas | `tools/mkt_release_readiness.py`, `pipeline_rss.processar_pacote_editorial` | `wp_identity_preflight.check_identity` autentica a **conta de serviço** (ID 4), não o operador humano | Pelas guardas do transporte/broker | Sem escrita direta em `/wp/v2/posts` |

**Conclusão do mapa:** a autenticação da conta WordPress nunca foi tratada como identidade do operador humano; como resultado, `publish`/`schedule` passaram a exigir `AuthenticatedOperator` em todos os caminhos, inclusive chamada direta ao broker.

---

## 3. Contrato de identidade implementado

Novo módulo `mkt_flow_p0/editorial_identity_provider.py`:

- `OperatorAuthenticator.authenticate(auth_context) -> AuthenticatedOperator` — origem confiável é o contexto entregue pelo executor confiável; `operator_id`/`operator_name`/`actor_id` enviados pelo chamador são **dados não autenticados**.
- `authorize(operator, action, resource) -> bool` — somente `True` literal autoriza; a ação é `publish` ou `schedule` e o recurso é derivado do próprio pacote (`article_id`/`version_id`) ou da versão/post do broker.
- `AuthenticatedOperator` é imutável e validado; um `dict` devolvido por um autenticador é rejeitado.
- `reject_declared_identity()` bloqueia explicitamente `operator_identity` bruto em operações protegidas, com código `IDENTITY_DECLARED_NOT_AUTHENTICATED`.
- `require_identity()` converte qualquer exceção do provedor em `IDENTITY_AUTHENTICATOR_UNAVAILABLE` — indisponibilidade nunca vira aprovação.
- `DenyAllAuthenticator` é o padrão: **sem provedor configurado, publish/schedule são bloqueados** (`IDENTITY_AUTHENTICATOR_MISSING`).
- Códigos estáveis: `IDENTITY_AUTHENTICATOR_MISSING`, `IDENTITY_AUTHENTICATOR_UNAVAILABLE`, `IDENTITY_NOT_AUTHENTICATED`, `IDENTITY_INVALID`, `IDENTITY_NOT_AUTHORIZED`, `IDENTITY_DECLARED_NOT_AUTHENTICATED`.

Autenticador de teste determinístico: `tests/_identity_test_support.py` (`TestAuthenticator`, `StrictTestAuthenticator`, `UnavailableAuthenticator`, `InvalidIdentityAuthenticator`, `DeclaredOnlyAuthenticator`), injetado por fixture **autouse exclusiva de teste** em `tests/conftest.py`. Não é provedor de produção e não lê segredos.

---

## 4. Arquivos alterados

| Arquivo | Alteração |
|---------|-----------|
| `mkt_flow_p0/editorial_identity_provider.py` | **Novo** — contrato, tipos, códigos e `require_identity` |
| `mkt_flow_p0/editorial_transport.py` | Parâmetros `operator_authenticator`/`auth_context`; guarda no topo de `publish_package`; repasse ao broker; readback usa operador autenticado; bloco legado limitado a `stage`/`draft` |
| `mkt_flow_p0/editorial_broker_transport.py` | Parâmetros de identidade; guarda após versão e antes do Revisor/GET/POST |
| `tests/conftest.py` | Fixture autouse de autenticador de teste |
| `tests/_identity_test_support.py` | **Novo** — dublês determinísticos |
| `tests/test_fase54_identidade_bypass.py` | **Novo** — 20 testes (15 cenários obrigatórios + 5 regressões) |
| `tests/test_4d2_integracao_operacional.py` | Removida identidade declarada de 9 chamadas `publish`; teste de ausência passou a usar `DenyAllAuthenticator` |
| `tests/test_4d5_integracao_completa.py` | Removidas 2 identidades declaradas; 2 testes de identidade atualizados ao novo contrato |
| `tests/test_seo_transport_safety.py` | Correção mínima pré-existente: `payload.version_sha256` ausente no gerador de pacote (2 testes já falhavam antes desta fase) |
| `validate_fase54.py`, `apply_fase54_test_edits.py`, `fix_fase54_existing_tests.py`, `debug_seo_resume.py`, `debug_compare_transport.py` | Scripts de validação/diagnóstico, preservados |
| 6 × `*.bak_fase54` | Cópias de preservação anteriores à edição |
| `RELATORIO_FASE5_4_CORRECAO_IDENTIDADE_20261203.md` | Este relatório |

Nenhum código de produção fora de `editorial_transport.py`, `editorial_broker_transport.py` e do módulo novo foi alterado.

---

## 5. Correção do bypass

**Antes:** `editorial_transport.py:187–194` exigia identidade apenas dentro de `if db_path:` e do bloco dos quatro hashes. `publish`/`schedule` sem `db_path` — caminho real em `pipeline_rss.py:135` — seguiam sem identidade. `operator_id`/`operator_name` do chamador bastavam como "identidade". O broker não recebia identidade alguma.

**Depois:**
1. A guarda foi movida para o início de `publish_package`, antes do modo `wp_broker`, e não depende de `db_path`, hashes, readback ou persistência.
2. Identidade declarada é explicitamente rejeitada em `publish`/`schedule`.
3. O broker executa a mesma guarda antes de qualquer guarda remota e antes do único POST.
4. A autorização é sempre por ação e recurso concretos.
5. Falha/ausência do autenticador fecha a operação.
6. Os controles existentes — Gate canônico, cadeia SHA-256, aprovação vinculada à versão, baseline imutável, HMAC, trace, SEO e readback — permanecem intactos e foram reexecutados.

---

## 6. Política final por intent

| `intent` | Identidade | Autorização | Modo legado |
|----------|-----------|-------------|-------------|
| `stage` | Legada: exigida se `db_path` e versão completa; não exigida sem `db_path` | Gate canônico | Mantida explicitamente; **não autoriza publicação** |
| `draft` | Idem a `stage` | Gate canônico | Mantida explicitamente |
| `publish` | **Sempre** `AuthenticatedOperator` | Sempre `authorize(..., "publish", recurso)` | **Eliminado** |
| `schedule` | **Sempre** `AuthenticatedOperator` | Sempre `authorize(..., "schedule", recurso)` | **Eliminado** |
| `publish`/`schedule` via broker | **Sempre** `AuthenticatedOperator` | Vinculada à versão e ao post | **Eliminado** |

---

## 7. Tratamento do broker

- `publish_via_broker` aceita `operator_identity`, `operator_authenticator` e `auth_context`. `operator_identity` bruto é rejeitado; um autenticador ausente gera `BrokerBlocked(IDENTITY_AUTHENTICATOR_MISSING)`.
- A guarda roda depois da validação de destino/versão e antes da guarda do Revisor, de E1/E2 e de qualquer GET/POST — nenhum chamador não autorizado chega à escrita.
- `owner_release` e `publication_reference` continuam como **controles adicionais**, não substitutos da autenticação: um pacote owner válido sem autenticador é bloqueado.
- Chamar o broker diretamente sem identidade é bloqueado; com identidade válida mas sem autorização, bloqueado; com ambas válidas, prossegue e falha na próxima guarda real (`REVISOR_UNICO_CERTIFICATE_MISSING`), comprovando que não houve bypass.

---

## 8. Testes e resultados

| Bloco | PASS | FAIL | SKIP | ERROR | Subtests |
|-------|------|------|------|-------|----------|
| `tests/test_fase54_identidade_bypass.py` (20) | 20 | 0 | 0 | 0 | 0 |
| Broker (4 arquivos) | 37 | 0 | 0 | 0 | 0 |
| `editorial_transport` relacionados (4 arquivos) | 18 | 0 | 1 | 0 | 2 |
| Persistência local (25 testes) | 25 | 0 | 0 | 0 | 0 |
| Regressão 4D.1–4D.5 (19 arquivos) | 230 | 0 | 0 | 0 | 2 |
| Repetições do bloco crítico ×3 | 75 ×3 | 0 | 1 ×3 | 0 | 2 ×3 |

O skip é pré-existente em `test_editorial_transport.py` (requer `CONEXO_TEST_CORE_ROOT`/PHP configurados). Nenhuma falha ou erro.

### Cobertura dos 15 cenários obrigatórios

| # | Cenário | Teste | Resultado |
|---|---------|-------|-----------|
| 1 | `publish` autenticado e autorizado | `test_publish_autenticado_autorizado_permitido` | PASS |
| 2 | `publish` sem identidade | `test_publish_sem_identidade_bloqueado` | PASS |
| 3 | Identidade declarada, não autenticada | `test_publish_identidade_declarada_nao_autenticada_bloqueado` | PASS |
| 4 | Autenticador ausente | `test_publish_autenticador_ausente_bloqueado` | PASS |
| 5 | Autenticador indisponível | `test_publish_autenticador_indisponivel_bloqueado` | PASS |
| 6 | `publish` sem `db_path` | `test_publish_sem_db_path_exige_identidade` | PASS |
| 7 | `publish` sem hashes | `test_publish_sem_hashes_exige_identidade` | PASS |
| 8 | `schedule` sem identidade | `test_schedule_sem_identidade_bloqueado` | PASS |
| 9 | `schedule` sem `db_path` | `test_schedule_sem_db_path_exige_identidade` | PASS |
| 10 | `schedule` sem hashes | `test_schedule_sem_hashes_exige_identidade` | PASS |
| 11 | Autorização para ação diferente | `test_autorizacao_para_acao_diferente_bloqueado` | PASS |
| 12 | Autorização para recurso diferente | `test_autorizacao_para_recurso_diferente_bloqueado` | PASS |
| 13 | Broker direto sem identidade | `test_broker_direto_sem_identidade_bloqueado` | PASS |
| 14 | Broker válido sem autorização | `test_broker_identidade_valida_sem_autorizacao_bloqueado` | PASS |
| 15 | Broker identidade + autorização válidas | `test_broker_identidade_e_autorizacao_validas_passam_para_demais_controles` | PASS |

Regressões adicionais: provedor devolve objeto inválido; `stage` com `db_path`; `stage` sem `db_path` (legado); `draft` com identidade declarada; modo legado não autoriza `publish`.

**Os 25 testes de persistência local permanecem aprovados** (25/25, 0,54 s).

---

## 9. Limitações e riscos remanescentes

1. **Nenhum provedor real foi implementado ou escolhido.** O padrão de produção é `DenyAllAuthenticator`: publicação/agendamento reais permanecem bloqueados até que o executor confiável configure um provedor autenticado. Isso é fail-closed e intencional.
2. **Ponto de injeção é confiança do executor.** `operator_authenticator` é parâmetro injetável; um código com controle do processo poderia injetar um autenticador permissivo. Não há solução sem uma raiz de confiança externa (a ser decidida em fase posterior).
3. **Autenticador de teste aceita contexto `None`** para preservar chamadores legados da suíte. Isso existe somente na fixture `tests/conftest.py`; nunca no código de produção.
4. **`wp_identity_preflight.check_identity` continua autenticando apenas a conta de serviço WordPress** (ID 4), não o operador humano — não foi promovido a provedor editorial.
5. **Dois testes SEO pré-existentes foram corrigidos** (`payload.version_sha256` ausente). Falhavam antes desta fase; a correção foi mínima e está documentada.
6. **Homologação Turso/WordPress remota e provisionamento de chaves HMAC permanecem pendentes** e fora de escopo.
7. Artefatos de diagnóstico e backups `.bak_fase54` foram preservados conforme a restrição de não exclusão.

---

## 10. Classificação final

**APROVADA COM RESSALVAS.**

Critérios de aprovação:
1. ✅ `publish` e `schedule` exigem autenticação e autorização em todos os caminhos — inclusive broker direto.
2. ✅ `db_path` e hashes não contornam a exigência.
3. ✅ O broker não pode ser chamado sem autenticação/autorização.
4. ✅ Identidade declarada pelo chamador não é confundida com autenticada.
5. ✅ Autorização vinculada à ação e ao recurso.
6. ✅ Todos os 15 testes obrigatórios passaram (20 no arquivo novo).
7. ✅ Os 25 testes de persistência local permanecem aprovados.
8. ✅ Working tree e artefatos preexistentes preservados; branch e HEAD inalterados.

Ressalva determinante: a aprovação é da **correção e da cobertura**, não da operação de publicação real — que continua dependente de um provedor de identidade confiável, do provisionamento das chaves HMAC e da homologação remota. Nenhuma homologação Turso foi declarada concluída.

---

**Fim do relatório — Fase 5.4.**
