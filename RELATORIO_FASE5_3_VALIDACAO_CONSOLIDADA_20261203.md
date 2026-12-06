# CONEXO OS — FASE 5.3 — VALIDAÇÃO CONSOLIDADA DE SEGURANÇA E PREPARAÇÃO DA HOMOLOGAÇÃO

**Data:** 03/12/2026
**Repositório:** `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS`
**Branch esperada / real:** `feat/editorial-quality-score-20261127`
**HEAD esperado / real:** `067968740f0c09c8fbabdfde4b73200f492adc88`
**Escopo:** auditoria e planejamento. **Sem alteração de código de produção, sem acesso remoto, sem segredos.**

---

## 1. Branch, HEAD e estado inicial/final

| Item | Inicial | Final |
|------|---------|-------|
| Diretório | `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS` | igual |
| Branch | `feat/editorial-quality-score-20261127` | igual |
| HEAD | `067968740f0c09c8fbabdfde4b73200f492adc88` | igual |
| Arquivos tracked modificados | 15 | 15 |
| Staged | 0 | 0 |
| Untracked | 75 | 76 (+`probe_identity_bypass.py`, artefato de diagnóstico desta fase) |
| `git stash/reset/checkout/clean/restore` | nenhum | nenhum |
| `git add .` / `git add -A` | nenhum | nenhum |

**Preservação:** working tree preexistente integralmente preservado. Nenhum commit, push, merge, deploy, exclusão de arquivo, leitura/alteração de `.env`, segredos ou configuração remota. Nenhuma conexão com WordPress ou Turso.

**Relatório `RELATORIO_RECUPERACAO_PERSISTENCIA_TURSO_LOCAL_20261203.md`:** existe, 10.201 bytes, timestamp 03/12/2026 12:39. Não foi alterado.

**Artefato acrescentado nesta fase:** `probe_identity_bypass.py` — sonda local com transporte simulado em memória; não faz escrita remota; contém apenas uma chave **sintética** de teste (`synthetic-test-key-never-use-in-production-123`), que não é segredo real. A sonda nãoisolou a guarda de identidade (parou em guardas posteriores) e **não é usada como evidência**; a conclusão abaixo vem de auditoria estática do código e dos testes.

---

## 2. Matriz de identidade e bypass

### 2.1 Pontos de entrada e funções responsáveis

| Ponto de entrada | Arquivo:linha | Delega / responsabilidade |
|------------------|---------------|---------------------------|
| `publish_package()` | `mkt_flow_p0/editorial_transport.py:98` | Transporte canônico; valida identidade em `:187–194` |
| `stage_rss_draft()` | `mkt_flow_p0/wp_draft_staging.py:89` | Delega a `publish_package(intent="stage")` em `:213` |
| `publicar_pagina()` | `mkt_flow_p0/wp_publisher.py:113` | Delega a `publish_package(intent="stage")` em `:198` (e `:104`) |
| `processar_pacote_editorial()` | `pipeline_rss.py:124` | Chama `publish_package` em `:135` **sem `db_path` e sem `operator_identity`** |
| `publish_via_broker()` | `mkt_flow_p0/editorial_broker_transport.py:44` | Caminho alternativo para `publish`/`schedule`; **não recebe `operator_identity`** |
| `release()` | `tools/publish_owner_approved.py:103` | Chama `publish_via_broker` diretamente em `:117` |
| Agendamento owner | `tools/schedule_owner_approved_wordpress.py:112` | Injeta `publish_via_broker` como escritor |
| `check_identity()` | `tools/wp_identity_preflight.py:23` | Autentica a **conta de serviço** WP (`/users/me`, editor ID 4, sem `administrator`/`manage_options`); **não é identidade do operador humano** |

### 2.2 Achados

1. **A exigência de identidade em `publish_package` é condicional.** O bloco `:187–194` está dentro de `if db_path:` (`:147`) e, além disso, dentro de `if article_id and version_id and version_sha256 and content_sha256:` (`:161`). Sem `db_path` — ou sem os quatro campos de hash no pacote — **a validação de identidade é completamente ignorada**, inclusive para `intent="publish"` e `"schedule"`.
2. **`operator_id` e `operator_name` fornecidos pelo chamador NÃO são tratados como dados não autenticados.** O código apenas verifica que não são vazios (`:191–194`). Não há verificação criptográfica, emissor confiável, nonce ou assinatura vinculando esses valores a uma pessoa autenticada. Eles são reaproveitados no readback em `:410–411`.
3. **`actor_id` é apenas um inteiro positivo declarado pelo chamador** (`:111`); não constitui autenticação. A presença do campo não prova identidade.
4. **Modo broker não usa `operator_identity`.** `publish_package` delega a `publish_via_broker` em `:125–134` sem repassar identidade. O broker aplica modelo próprio: destino WP resolvido e autenticado no servidor (`:56–84`), `publication_reference` humana obrigatória (`:94–96`), e aprovação owner vinculada à versão/data obtida do Gate WP (`:138–154`) ou validador canônico (`:156–160`).
5. **Caminhos alternativos existem e são intencionais**, mas dependem do modelo do broker: chamadas diretas a `publish_via_broker` em `tools/publish_owner_approved.py:117` e `tools/schedule_owner_approved_wordpress.py:112`, e a chamada de `pipeline_rss.py:135` sem `db_path`/`operator_identity`. No modo assinado padrão, `publish_package` ainda exige gate canônico, trace confiável (`editorial_trace_gate.py:20`), chave HMAC (`:235–237`) e, em modo estrito, SEO assinado (`:217–234`, `:242–266`) — mas **nenhuma dessas verificações autentica o operador humano**.
6. **`stage`/`draft` com `db_path` exigem identidade** (mesmo bloco `:187–194`); sem `db_path`, seguem compatibilidade legada. Isso corresponde à matriz documentada em `RELATORIO_FASE5_PREPARACAO_HOMOLOGACAO_SEGURA_20261203.md:109–119`, mas a política documentada não é suficiente para produção: o modo legado permite `publish` sem identidade.

### 2.3 Evidências de teste

| Comportamento | Teste | Cobertura real |
|---------------|-------|----------------|
| `publish` sem `operator_identity` bloqueia | `tests/test_4d5_integracao_completa.py::test_identidade_operador_ausente_bloqueia` (`:222`) | **Somente com `db_path`** (`:267`) |
| Identidade incompleta bloqueia | `...::test_identidade_operador_incompleta_bloqueia` (`:276`) | **Somente com `db_path`** (`:320`) |
| `stage_rss_draft` delega ao transporte | `...::test_delegacao_stage_rss_draft_para_publish_package` (`:510`) | Delegação |
| `publicar_pagina` delega ao transporte | `...::test_delegacao_publicar_pagina_para_publish_package` (`:556`) | Delegação |
| Escrita direta / bypass | `tests/test_fase4_bypass_parte1..4.py`, `tests/test_wp_publish_no_bypass.py` | Bloqueio de escrita REST direta |
| Broker / ordem das guardas | `tests/test_broker_ordem_seguranca.py`, `tests/test_editorial_broker_transport.py`, `tests/test_publish_owner_approved.py`, `tests/test_schedule_owner_approved_wordpress.py` | Guardas do broker |

**Lacuna de cobertura:** não existe teste que execute `publish`/`schedule` **sem `db_path`** e afirme bloqueio por identidade. Os testes aprovados cobrem apenas o caminho com `db_path`.

### 2.4 Defeito que exige mudança de código (não implementado nesta fase)

- **Evidência:** `mkt_flow_p0/editorial_transport.py:147`, `:161`, `:187–194`.
- **Risco:** em configuração válida sem `db_path` (ex.: `pipeline_rss.py:135`), `publish`/`schedule` podem prosseguir sem qualquer identidade de operador autenticada; campos fornecidos pelo chamador bastam como "identidade" quando `db_path` existe.
- **Correção mínima recomendada:** (a) mover a validação de identidade para fora de `if db_path:` e torná-la obrigatória para `publish`/`schedule` e explicitamente opcional para `stage`/`draft` conforme decisão do proprietário; (b) exigir um objeto de identidade produzido por provedor confiável (não um `dict` montado pelo chamador), rejeitando `operator_id`/`operator_name` informados diretamente; (c) adicionar testes de `publish`/`schedule` sem `db_path` com `operator_identity=None`, incompleta e forjada. **Não executado nesta fase.**

---

## 3. Matriz de política por intent

| `intent` | `db_path` presente | Campos de hash no pacote | Identidade exigida no código | Política documentada | Convergência |
|----------|--------------------|--------------------------|------------------------------|----------------------|--------------|
| `stage` | Sim | Sim | Sim (`:187–194`) | Sim (matriz Fase 5) | ✅ |
| `stage` | Não | Qualquer | Não | Não (modo legado) | ⚠️ declarado, mas sem autenticação |
| `draft` | Sim | Sim | Sim | Sim | ✅ |
| `draft` | Não | Qualquer | Não | Não | ⚠️ |
| `publish` | Sim | Sim | Sim, mas **não autenticada** | Sim | ⚠️ falha de autenticidade |
| `publish` | Sim | **Ausente um dos 4 hashes** | **Não** | Deveria exigir | ❌ bypass |
| `publish` | **Não** | Qualquer | **Não** | Deveria exigir | ❌ bypass |
| `schedule` | Sim | Sim | Sim, mas **não autenticada** | Sim | ⚠️ |
| `schedule` | Sim | **Ausente um dos 4 hashes** | **Não** | Deveria exigir | ❌ bypass |
| `schedule` | **Não** | Qualquer | **Não** | Deveria exigir | ❌ bypass |
| `publish`/`schedule` (modo broker) | Irrelevante | Irrelevante | Não usa `operator_identity`; usa conta WP + referência humana + aprovação owner | Modelo separado | ⚠️ needs explicit policy decision |

Nota: em todos os intents, `CONEXO_EDITORIAL_GATE_KEY` com ≥32 bytes é exigido em `:235–237` — inclusive para `stage`. Não há fallback inseguro.

---

## 4. Situação da interface do provedor de identidade

**Interface conceitual documentada** (`RELATORIO_FASE5_PREPARACAO_HOMOLOGACAO_SEGURA_20261203.md:134–145`):

```python
OperatorAuthenticator.authenticate(auth_context) -> AuthenticatedOperator
authorize(operator, action, resource) -> bool
```

| Requisito | Situação | Evidência / observação |
|-----------|----------|------------------------|
| Identificação do operador | ✅ Definida conceitualmente | `AuthenticatedOperator` com `operator_id`/`operator_name` |
| Validação de autenticidade | ⚠️ Definida, não implementada | `authenticate(auth_context)` existe apenas como contrato; código atual aceita `dict` do chamador (`editorial_transport.py:191–194`) |
| Origem confiável da identidade | ⚠️ Definida, não aplicada | O contrato prevê `auth_context` de fonte confiável; a implementação usa campos fornecidos por quem chama |
| Tratamento de falhas de autenticação | ⚠️ Parcial | Documentado "ausência de autenticador deve bloquear operações protegidas"; hoje só há erro para valor vazio, não para autenticação falha |
| Substituir provedor sem alterar lógica editorial | ✅ Viável | Pontos de injeção mapeados: `wp_draft_staging.py:93`, `wp_publisher.py:117`, `editorial_transport.py:101` |

** Não foi escolhido nem integrado serviço de identidade nesta fase.** O único mecanismo de autenticação existente é `tools/wp_identity_preflight.py::check_identity`, que autentica a **conta de serviço MKT-RSS** perante o WordPress (ID 4, papel editor, sem privilégios de administrador) — não o operador humano. Não deve ser confundido com provedor de identidade editorial.

**Classificação:** interface definida e injetável; implementação **PENDENTE**.

---

## 5. Auditoria arquitetural HMAC (sem exposição de segredos)

Nenhum valor de segredo foi lido, impresso, copiado, testado, gerado, substituído ou alterado. `.env` e configurações remotas não foram acessados. A auditoria abaixo é de código e documentação.

| Aspecto | `CONEXO_EDITORIAL_GATE_KEY` | `CONEXO_REVIEW_REGISTRY_KEY` |
|---------|-----------------------------|------------------------------|
| Finalidade | Assinar certificado factual (`review_keys.py:26–31`); chave do executor na escrita assinada (`editorial_transport.py:235–237`); derivação opcional da chave SEO (`:30–41`) | Verificar envelope do registro do Revisor Único (`review_keys.py:34–39`) |
| Separação de finalidades | ✅ | ✅ `ensure_distinct_keys()` (`:42–53`) rejeita chaves iguais via `hmac.compare_digest`; aplicado no broker (`editorial_broker_transport.py:126`) |
| Configuração ausente | `ReviewKeyProvisioningBlocked("CERTIFICATE_KEY_MISSING")`; transporte falha com `chave do executor ausente` | `ReviewKeyProvisioningBlocked("REGISTRY_VERIFICATION_KEY_MISSING")` |
| Chave inválida / indisponível | Mínimo 32 bytes; curta ou vazia => bloqueio explícito | Mínimo 32 bytes; curta ou vazia => bloqueio explícito |
| Fallback inseguro | ❌ Nenhum: `_effective_seo_key()` retorna `b""` se master curta; SEO pendente, nunca publicado por inferência | ❌ Nenhum: broker bloqueia com `BrokerBlocked` |
| Health check | `keys_status()` (`:56–67`) devolve **somente booleanos**, nunca valores | idem |
| Rotação | `docs/CREDENTIAL_ROTATION_CHECKLIST_20261128.md:6`: revogar antigo antes de criar novo, atualizar consumidores, testar autenticação, registrar apenas serviço/data/estado/responsável; `:37`: chaves do Gate são provisionamento futuro, fila separada | idem |
| Provisionamento futuro | `docs/EDITORIAL_SIGNED_WRITE.md:16` (mesma chave no servidor, nunca no repo); ≥32 bytes via CSPRNG; Vault; nunca `.env`/repo; `keys_status()["safe_for_publication"] == true` | ≥32 bytes, **distinta** da chave do certificado; Vault |

**Classificação:** arquitetura e documentação **APROVADO COM RESSALVAS** — desenho fail-closed e separado; provisionamento real das duas chaves permanece pendente e não foi verificado nesta fase (por proibição de acesso a segredos).

---

## 6. Plano de homologação Turso isolada (sem execução nesta fase)

Base: `docs/RSS_TURSO_HOMOLOGATION.md` e `RELATORIO_FASE5_PREPARACAO_HOMOLOGACAO_SEGURA_20261203.md:173–209`.

### 6.1 Ambiente isolado e descartável
- Banco **`mkt-rss-homolog`** (host `mkt-rss-homolog-rmsports33.aws-ap-northeast-1.turso.io`), organização `rmsports33`. **Nunca** `mkt-rss` (produção).
- Executor de nuvem autorizado, sessão descartável, sem tráfego real, sem coleta RSS agendada, sem WordPress de produção.
- Código fixado na branch/HEAD deste relatório; congelar snapshot antes de iniciar.

### 6.2 Pré-condições e permissões
- Token **de banco individual** para `mkt-rss-homolog`, com permissão de escrita; nunca token de grupo/organização; plano Free, sem cartão.
- GitHub Environment dedicado `rss-homolog`, restrito à branch autorizada e com aprovação do mantenedor.
- Schema v1 aplicado no banco de homologação; FKs e triggers append-only ativos.
- Identidade do operador autenticada por provedor confiável (item pendente da Seção 4) antes de qualquer escrita de publicação.
- `keys_status()["safe_for_publication"] == true` (somente booleano; sem ler valores).
- Conciliação prévia: 25/25 persistência local e 230 + 2 subtests de regressão.

### 6.3 Configuração segura de credenciais
- `TURSO_DATABASE_URL` e `TURSO_AUTH_TOKEN` **somente** no Environment `rss-homolog`, injetados no processo de teste.
- Nunca registrar token em chat, issue, PR, artefato, log, captura ou repositório. O executor local desta fase não pode criar/consultar secrets e não o fez.
- Verificar hostname permitido antes de qualquer chamada (`CONEXO_TRACE_TURSO_ALLOWED_HOST`); qualquer outro host => abortar.

### 6.4 Testes mínimos (leitura, escrita, atualização, integridade, rollback)
| # | Teste | Critério |
|---|-------|----------|
| 1 | Leitura de schema e metadados | Schema v1 presente; tabelas/índices/triggers confirmados |
| 2 | Escrita: criar versão + vínculo WP com `case` único | `version_id`/`post_id` retornados e confirmados por leitura |
| 3 | Leitura autenticada: buscar vínculo por `post_id` | Registro idêntico ao inserido |
| 4 | Atualização de baseline `wp_content_sha256` | 1ª atualização sucede; 2ª falha com `BASELINE_JA_ESTABELECIDA` |
| 5 | Integridade: vínculo duplicado e evento readback inválido | Rejeição por constraint real; nenhum registro órfão |
| 6 | Append-only: tentativa de `UPDATE`/`DELETE` em histórico | Trigger bloqueia |
| 7 | Rollback: induzir falha na 2ª operação do lote | Nenhum resíduo da 1ª operação |
| 8 | Isolamento: consultar banco de produção em modo somente-leitura | **Zero linhas de teste** em `mkt-rss`; nenhuma escrita |
| 9 | Persistência entre execuções independentes | `seed` em uma sessão, `verify` em outra: `duplicate=true`, `persisted=true`, mesmo ID |
| 10 | Concorrência (dois executores independentes) | Falha fechada sob disputa; nenhuma pauta/vínculo duplicado |

### 6.5 Verificação de isolamento dos dados
- Usar `case` aleatório único por rodada; prefixar todos os registros de teste.
- Confirmar que o host é exclusivamente o de homologação e que o banco de produção não contém os IDs de teste.
- Nenhuma coleta RSS real, IA, publicação WordPress ou agendamento durante o teste.

### 6.6 Critérios de aprovação
- 10/10 testes mínimos aprovados, com saídas registradas.
- Duas execuções independentes comprovando persistência real (não simulação local).
- `safe_for_publication == true` e identidade do operador autenticada.
- Nenhum dado de teste em produção; nenhum segredo exposto.
- Evidências arquivadas e revisão humana da versão específica antes de qualquer publicação real.

### 6.7 Critérios de interrupção (stop-ship)
- Qualquer teste mínimo falha → parar, investigar, reiniciar do zero.
- `safe_for_publication == false` → parar, provisionar chaves.
- Readback divergente em >0 caso → parar, auditar normalização.
- Latência >30s por operação → parar, investigar.
- Erro de autenticação do operador → parar, revisar provedor.
- Qualquer escrita em `mkt-rss` → parar imediatamente e acionar contenção.

### 6.8 Descarte do ambiente de teste
- Revogar token de homologação ao concluir (ou mantê-lo restrito conforme política).
- Remover **apenas** as linhas de teste identificadas pelo `case`/IDs (ex.: `DELETE ... WHERE article_id IN (...)`), nunca por truncamento.
- WordPress: remover somente posts de teste criados, se houver.
- Manter logs/evidências de homologação por 30 dias para auditoria; sem segredos.

### 6.9 Evidências a registrar
- Branch/HEAD, data/hora, ID do executor e do `case`.
- Host do banco (sem token), resultado de cada teste (PASS/FAIL), IDs de registros criados.
- Saídas textuais das duas execuções independentes e da prova de concorrência.
- Booleans de `keys_status()` e do health check de identidade (sem valores).
- Comprovante de que produção não foi tocada.
- **Esta fase não executou nenhuma conexão remota.**

---

## 7. Resultados de regressão local

### 7.1 Resultados anteriores (fase de recuperação, 03/12/2026)
- `tests/test_editorial_wp_link_turso_local.py`: coleta 25, individuais 25/25, lote ×3 25/25, ordem reversa 25/25.
- Regressão 4D.1–4D.5: **230 passed + 2 subtests**.
- Relatório: `RELATORIO_RECUPERACAO_PERSISTENCIA_TURSO_LOCAL_20261203.md`.

### 7.2 Resultados executados nesta Fase 5.3 (sem modificar a suíte)

| Comando | Resultado |
|---------|-----------|
| `python -m pytest tests/test_editorial_wp_link_turso_local.py -q --tb=short` | **25 passed in 0.53s** |
| Lote 4D.1–4D.5 + persistência local + 4D.5, `--import-mode=append -q` | **230 passed, 2 subtests passed in 44.17s** |

- **PASS:** 25 (persistência local) · **PASS:** 230 + 2 subtests (regressão) · **FAIL:** 0 · **SKIP:** 0 · **ERROR:** 0.
- Nenhum teste foi reescrito, nenhum código de produção alterado.

---

## 8. Classificação final

| Dimensão | Classificação | Justificativa |
|----------|---------------|---------------|
| Identidade e bypass | **BLOQUEADO** | Bypass confirmado por código: validação dentro de `if db_path:` e do bloco de hashes; `operator_id`/`operator_name` do chamador não são autenticados; caminhos diretos ao broker não usam `operator_identity`. Exige mudança de código antes de homologação real — não implementada nesta fase. |
| Política por intent | **APROVADO COM RESSALVAS** | Matriz documentada e testada com `db_path`; divergência grave nos cenários sem `db_path` / sem hashes. |
| Interface do provedor | **APROVADO COM RESSALVAS** | Contrato conceitual definido e pontos de injeção mapeados; autenticidade, origem confiável e falha de autenticação ainda não implementadas. Nenhum provedor escolhido. |
| Proteção HMAC | **APROVADO COM RESSALVAS** | Arquitetura separada, fail-closed, health check sem valores, rotação documentada; provisionamento real das duas chaves pendente e não verificado. |
| Persistência local | **APROVADO** | 23 cenários (25 métodos), SQLite real isolado, 25/25 individual e em lote, estável e independente da ordem; 230 + 2 subtests na regressão. |
| Preparação da homologação remota | **APROVADO** | Plano executável completo (ambiente, credenciais, testes mínimos, isolamento, aprovação, interrupção, descarte, evidências). Nenhuma homologação executada. |

**Não há declaração de homologação Turso concluída.**

---

## 9. Pendências, riscos e bloqueios

| # | Item | Natureza | Impacto |
|---|------|----------|---------|
| 1 | Bypass de identidade por `db_path` ausente / hashes ausentes | Defeito de código | Publicação/agendamento sem operador autenticado |
| 2 | `operator_id`/`operator_name` fornecidos pelo chamador tratados como prova | Defeito de código | Falsa autenticação |
| 3 | Ausência de provedor de identidade real | Pendência | Impede homologação de publicação |
| 4 | Chaves HMAC não provisionadas/verificadas | Pendência | Bloqueia escrita assinada; `safe_for_publication` não confirmado |
| 5 | Homologação Turso/WordPress remota não executada | Pendência | Persistência real não comprovada |
| 6 | Lacuna de teste: `publish`/`schedule` sem `db_path` | Risco de cobertura | Defeito #1 não detectado pela suíte aprovada |
| 7 | Relatórios Fase 5 anteriores com contagens desatualizadas (205 testes / arquivo corrompido) | Documentação | Revisado e reconciliado neste relatório |
| 8 | `probe_identity_bypass.py` e scripts de diagnóstico untracked | Artefato | Preservados por restrição de não exclusão; não usados como evidência |

---

## 10. Próxima ação recomendada (ordem de prioridade)

1. **Corrigir `mkt_flow_p0/editorial_transport.py`**: mover a exigência de identidade para fora de `if db_path:` e do bloco de hashes; exigir provedor confiável para `publish`/`schedule`; rejeitar `operator_id`/`operator_name` informados pelo chamador como prova. Decidir explicitamente a política de `stage`/`draft`.
2. **Acrescentar testes de regressão** para `publish`/`schedule` sem `db_path` e com pacote sem hashes (`None`, incompleta, forjada), sem reescrever a suíte já aprovada.
3. **Implementar provedor de identidade** seguindo a interface conceitual da Seção 4, com autenticador de teste exclusivo em testes e falha fechada na ausência.
4. **Provisionar as duas chaves HMAC** em cofre, ≥32 bytes, distintas, com rotação documentada — por canal seguro, sem exposição.
5. **Executar a homologação Turso isolada** conforme o plano da Seção 6, em ambiente descartável, com duas execuções independentes e prova de concorrência.
6. **Revisão humana do artigo/versão e aceite explícito** antes de qualquer publicação real — separada do Gate e destes testes.

---

**Fim do relatório — Fase 5.3.**
