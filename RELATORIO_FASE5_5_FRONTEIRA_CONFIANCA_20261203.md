# CONEXO OS — FASE 5.5 — INTEGRAÇÃO DE IDENTIDADE E FRONTEIRA DE CONFIANÇA

**Data:** 03/12/2026
**Repositório:** `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS`
**Natureza:** diagnóstico, desenho técnico e uma correção local mínima. **Nenhum serviço externo foi escolhido, contratado, conectado ou provisionado. Nenhuma integração real foi declarada concluída.**

---

## 1. Estado inicial e final do Git

| Item | Inicial | Final |
|------|---------|-------|
| Diretório | `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS` | igual |
| Branch | `feat/editorial-quality-score-20261127` | igual |
| HEAD | `067968740f0c09c8fbabdfde4b73200f492adc88` | igual |
| Tracked modificados | 18 | 18 |
| Untracked | 93 | 97 (novos: 3 `.bak_fase55`, 1 teste) |
| Staged | 0 | 0 |
| Relatórios 5.3 / 5.4 | presentes (23.066 / 14.636 bytes) | intactos |
| Backups `.bak_fase54` | 6 presentes | intactos |

Nenhum arquivo foi sobrescrito, movido ou excluído. Nenhum commit, push, merge, deploy, acesso WordPress/Turso, leitura/impressão/alteração de segredos, `.env`, `git stash/reset/checkout/clean/restore`, `git add .`/`git add -A` ou publicação/agendamento real.

---

## 2. Auditoria da implementação da Fase 5.4

| Pergunta | Achado |
|----------|--------|
| Onde o autenticador é instanciado? | `tests/conftest.py` (fixture autouse, **teste**) injeta `TestAuthenticator`; produção não instancia nenhum — `editorial_identity_provider._configured_authenticator` inicia `None` e `current_authenticator()` devolve `None`. |
| Quem pode fornecer/substituir? | Qualquer código Python no mesmo processo pode chamar `configure_authenticator()` ou passar `operator_authenticator=` a `publish_package`/`publish_via_broker`. |
| Chamador não confiável pode injetar autenticador permissivo? | **Sim.** Basta subclassificar `OperatorAuthenticator` com `authenticate()` retornando um operador e `authorize()` retornando `True`. `require_identity()` só verifica `isinstance` e o literal `True`. |
| `AuthenticatedOperator` pode ser forjado diretamente? | **Sim, antes da correção desta fase.** Era um `dataclass` público; `reject_declared_identity()` aceitava qualquer instância. **Corrigido:** emissão agora exige marcador privado via `issue_operator()`. |
| Dados autenticados vinculados à sessão/requisição? | **Não.** `auth_context` é um valor opaco fornecido pelo chamador; o contrato não define expiração, nonce, audiência, emissor nem `jti`. O autenticador de teste aceita um contexto estático indefinidamente. |
| Autorização vinculada à ação e ao recurso? | **Sim.** `require_identity()` recebe `action` (`publish`/`schedule`) e `resource` derivado de `article_id`/`version_id` ou da versão/post do broker; `allowed is not True` bloqueia. |
| Identidade preservada entre pipeline, transporte e broker? | Parcial. `publish_package` repassa `operator_authenticator`/`auth_context` ao broker, que **reautentica** — correto como defesa em profundidade, mas não há artefato assinado que atravesse as camadas. `pipeline_rss.py` e as ferramentas CLI não fornecem contexto algum, portanto ficam fail-closed em produção. |

**Conclusão:** `dataclass(frozen=True)` garante imutabilidade, **não autenticidade**. A Fase 5.4 resolveu o bypass por `db_path`/hashes e pelo broker sem identidade, mas a raiz de confiança (quem é autorizado a instalar o autenticador e a emitir o contexto) permanece fora do processo — é uma fronteira arquitetural, não um detalhe de implementação.

---

## 3. Mapa das fronteiras de confiança

| # | Fronteira | Entrada recebida | Validação executada | Identidade confiável disponível | Risco de falsificação | Falha |
|---|-----------|------------------|---------------------|---------------------------------|-----------------------|-------|
| 1 | Operador humano | Credencial/interação no IdP | Autenticação do IdP (ainda inexistente) | `sub` do IdP | Impersonação se IdP fraco | Negar acesso |
| 2 | Mecanismo de autenticação | Token/assertiva | Assinatura, `iss`, `aud`, `exp`, `jti` (a implementar) | Token verificado | Token forjado/replay se sem assinatura | `IDENTITY_NOT_AUTHENTICATED` |
| 3 | Executor confiável | Contexto autenticado | Instala provedor e emite operador | `issue_operator()` + política | Injeção de provedor permissivo por código no processo | Fail-closed ao configurar `None` |
| 4 | Pipeline MKT-RSS | Pacote editorial + pauta | Origem da pauta, fontes, gate | Nenhuma própria | Chamador pode omitir contexto | Bloqueio por ausência de autenticador |
| 5 | `publish_package` | Pacote, `intent`, `auth_context`, autenticador | `reject_declared_identity`, `require_identity` no topo | `AuthenticatedOperator` | Parâmetro público de autenticador | `erro` + código `IDENTITY_*` |
| 6 | Broker | Pacote, versão, `publication_reference` | Guarda própria antes de Revisor/E1/E2/POST | Reautenticação no broker | Chamada direta com autenticador forjado | `BrokerBlocked(IDENTITY_*)` |
| 7 | Conta de serviço WordPress | `WP_USER`/`WP_APP_PASSWORD` | Basic auth + `check_identity` (ID 4, editor) | Identidade da **conta**, não do humano | Uso indevido da conta | `MKT_SERVICE_IDENTITY_NOT_VERIFIED` / WP 401 |
| 8 | Aprovação owner | `owner-release/{post_id}` do Gate WP | Versão/data/receita assinadas pelo Gate | Aprovação vinculada à versão | Reuso de aprovação de outra versão | `OWNER_VERSION_NOT_AUTHENTICATED` |
| 9 | Destino de publicação | Endpoint canônico assinado | HMAC, readback, nonce, SEO | Recibo assinado | Escrita direta REST contornada | Bloqueio antes do POST |

**Ferramentas CLI, chamadas Python diretas, pipeline automatizado e broker podem contornar o executor confiável?** Sim, no sentido de que todos aceitam parâmetros de autenticador/contexto ou não os fornecem. Hoje isso produz fail-closed (seguro), mas qualquer código com acesso ao processo pode instalar um provedor permissivo. A contenção real exige que a emissão do contexto ocorra **fora do alcance do chamador** (executor com permissão separada, variável de ambiente protegida ou serviço de identidade), não apenas convenções de código.

---

## 4. Vulnerabilidades encontradas

| ID | Vulnerabilidade | Evidência | Status |
|----|-----------------|-----------|--------|
| V1 | `AuthenticatedOperator` fabricável diretamente; `reject_declared_identity` aceitava qualquer instância | `editorial_identity_provider.py:60–79`, `:120–126` (antes) | **Corrigida nesta fase** com marcador privado e `issue_operator()` |
| V2 | Injeção de autenticador permissivo por parâmetro público | `editorial_transport.py:102`, `editorial_broker_transport.py:50`; `require_identity` aceita qualquer subclasse com `authorize() -> True` | **Não corrigível localmente** — depende de fronteira de executor/provedor real |
| V3 | `configure_authenticator()` público permite substituir o provedor global | `editorial_identity_provider.py:107–113` | Mesma raiz de V2; documentada |
| V4 | `auth_context` sem expiração, nonce, emissor, audiência ou `jti` no contrato | `require_identity()` não examina o contexto | Responsabilidade do provedor real; documentada |
| V5 | Pipeline e ferramentas CLI não fornecem identidade | `pipeline_rss.py:135`, `tools/publish_owner_approved.py:117`, `tools/schedule_owner_approved_wordpress.py:112` | Fail-closed correto; publicação real permanece bloqueada até provedor |
| V6 | Identidade não propagada como artefato verificável entre camadas | Transporte repassa provedor/contexto; broker reautentica | Arquitetura a definir com o provedor |

---

## 5. Comparação das opções de provedores

| Opção | Tipo | Adequação humana | Adequação automação | Plano gratuito | Local/cloud | Rotação/revogação | Portabilidade |
|-------|------|------------------|---------------------|----------------|-------------|-------------------|---------------|
| OIDC/OAuth 2.0 (Entra ID, Google Workspace, GitHub) | Humanos + serviço | Alta (SSO, MFA) | Via client credentials | Sim, em geral | Ambos | Alta (tokens curtos, JWKS) | Alta — padrão aberto |
| Autenticação corporativa/equipe | Humanos | Alta | Limitada | Sim, atrelada ao IdP | Ambos | Alta | Média — depende do diretório |
| Identidade de serviço (Application Password WP, token de banco, GitHub OIDC) | Serviço | Não é humano | Alta | Já existente | Ambos | Média | Alta |
| mTLS / certificado cliente | Humanos e serviço | Alta | Alta | Depende de PKI | Ambos | Média (CRL/renovação) | Alta, porém operacionalmente pesada |
| WebAuthn / chave de hardware | Humanos | Muito alta | Não aplicável | N/A | Local | Alta (registro de credencial) | Média |
| JWT HS256 com chave em cofre interno | Serviço/ponte | Não autentica humano sozinho | Alta | Sim | Ambos | Boa se houver cofre | Alta, mas exige gestão de chave |

**Não escolher por popularidade.** O critério decisivo é separar quatro papéis: autenticação humana (IdP), identidade de serviço (automação), autorização para publicar (política por ação/recurso) e autenticação da conta WordPress (credencial de transporte).

---

## 6. Arquitetura recomendada (independente de fornecedor)

1. **IdP externo** autentica o operador humano e emite token assinado com `iss`, `aud`, `sub`, `exp`, `iat`, `jti`.
2. **Executor confiável** (processo com permissão própria) valida assinatura/JWKS ou introspecção e monta um `AuthContext` imutável de curta duração — **único local autorizado a chamar `issue_operator()`**.
3. **Adaptador substituível** implementa `OperatorAuthenticator`; trocar de IdP não altera `publish_package`, o broker nem a política editorial.
4. **Autorização declarativa** `authorize(operator, action, resource)` com RBAC/ABAC vinculado a `article_id`, `version_id` e `post_id` — nunca a campos livres do pacote.
5. **Anti-replay:** `jti` + nonce por operação, com consumo único registrado em tabela de auditoria; falha em duplicata.
6. **Expiração/revogação:** `exp` curto, relogin obrigatório; lista de revogação consultada antes de `authorize`.
7. **Auditoria:** eventos `identity.authenticated`, `authorization.granted`, `authorization.denied` com hash do pacote e resource, sem segredos.
8. **Fail-closed:** ausência de token, provedor, assinatura ou autorização bloqueia antes de qualquer escrita.
9. **Separação de papéis:** conta de serviço WordPress e aprovação owner permanecem como controles **adicionais**, não substitutos da autenticação humana.

Justificativa: o contrato da Fase 5.4 já é o adaptador; a mudança necessária é mover a emissão de contexto para fora do alcance do chamador e acrescentar verificações criptográficas no provedor — sem acoplar o MKT-RSS a um fornecedor específico.

---

## 7. Testes existentes e lacunas

| Cenário da Seção 6 | Cobertura atual | Providência |
|--------------------|-----------------|-------------|
| Token ausente / inválido | Parcial — ausência de identidade e objeto inválido em `test_fase54_identidade_bypass.py` | Testar no adaptador real com tokens assinados |
| Token expirado / emissor / audiência / assinatura | **Lacuna** — não há validação criptográfica na fase atual | Testes de integração do adaptador com JWKS/introspecção; **não** mocks que só retornam sucesso |
| Identidade revogada / operador sem permissão | Parcial — autorização negada por ação/recurso | Lista de revogação e RBAC no provedor real |
| Ação diferente / recurso diferente | ✅ `test_autorizacao_para_acao_diferente_bloqueado`, `test_autorizacao_para_recurso_diferente_bloqueado` | Manter |
| Autenticador indisponível | ✅ `test_publish_autenticador_indisponivel_bloqueado` | Manter |
| Injeção de autenticador permissivo | **Lacuna conhecida (V2)** — hoje é aceita | Teste de segurança só após fronteira de executor separada |
| Fabricação direta de `AuthenticatedOperator` | ✅ `test_fabricacao_direta_de_operador_autenticado_bloqueada` (novo) | Manter |
| Chamada direta ao broker / transporte | ✅ broker direto e `publish` sem `db_path`/hashes | Manter |
| Repetição de requisição | **Lacuna** — nonce de publicação existe, mas não `jti`/anti-replay de identidade | Teste com nonce de autenticação de uso único no provedor real |

Separação recomendada: unitários (contrato e política — já presentes), integração do adaptador (token real, JWKS, revogação) e segurança (injeção/fabricação/replay). Nenhum mock de "sucesso" deve ser aceito como prova criptográfica.

---

## 8. Correções locais realizadas

- `mkt_flow_p0/editorial_identity_provider.py`: marcador privado `_ISSUANCE_MARKER`, campo `_issued` (não exibido, não comparado) em `AuthenticatedOperator`, validação `__post_init__` com `IDENTITY_OPERATOR_FORGED` e nova fábrica `issue_operator()`.
- `tests/_identity_test_support.py`: `TEST_OPERATOR` passou a ser criado por `issue_operator()`.
- `tests/test_fase55_trust_boundary.py`: **novo**, 4 testes unitários de emissão/fabricação.
- Cópias `.bak_fase55` dos três arquivos acima.
- **Não foi implementado:** provedor real, validação criptográfica, rotação/revogação, anti-replay de identidade ou restrição de injeção (V2/V3/V4/V6) — dependem de escolha/configuração externa.

---

## 9. Regressão e resultados

| Bloco | PASS | FAIL | SKIP | ERROR | Subtests |
|-------|------|------|------|-------|----------|
| Novo `test_fase55_trust_boundary.py` + Fase 5.4 (24) | 24 | 0 | 0 | 0 | 0 |
| Broker (4 arquivos) | 37 | 0 | 0 | 0 | 0 |
| `editorial_transport` relacionados | 18 | 0 | 1 | 0 | 2 |
| Persistência local | **25** | 0 | 0 | 0 | 0 |
| Regressão 4D.1–4D.5 | **230** | 0 | 0 | 0 | 2 |
| Bloco crítico ×3 | 75 ×3 | 0 | 1 ×3 | 0 | 2 ×3 |
| Combinado 5.5 + 5.4 + broker + SEO + persistência | 80 | 0 | 0 | 0 | 0 |

Resultados **anteriores** (Fase 5.4): 20/20 identidade, 37 broker, 25 persistência, 230 + 2 subtests. Resultados **desta fase**: idênticos, mais 4 novos testes — nenhuma regressão. Skip pré-existente em `test_editorial_transport.py` (requer `CONEXO_TEST_CORE_ROOT`/PHP).

---

## 10. Dependências para integração real

1. Decisão do proprietário sobre o provedor (OIDC corporativo, GitHub/Google/Entra ou serviço interno).
2. Executor confiável com permissão separada para validar tokens e chamar `issue_operator()`.
3. Configuração de `iss`, `aud`, JWKS/introspecção, `exp`, lista de revogação e `jti`.
4. Tabela de auditoria e de nonce consumido; chaves em cofre (sem `.env`, sem segredos no repo).
5. Definição da política RBAC/ABAC por ação e recurso.
6. Provedor de identidade de serviço para automações (distinto do operador humano).
7. Homologação isolada — Turso e WordPress remotos continuam pendentes.

---

## 11. Classificação final

**APROVADA COM RESSALVAS.**

O diagnóstico, o mapa de fronteiras, a comparação de opções e a arquitetura recomendada foram entregues; a vulnerabilidade local de fabricação de `AuthenticatedOperator` foi fechada e toda a regressão permanece verde. A ressalva é substancial: a injeção de autenticador permissivo (V2/V3), a ausência de validação criptográfica/expiração/revogação (V4) e o anti-replay de identidade dependem de executor e provedor reais. **Nenhuma integração real foi iniciada, nenhum serviço foi escolhido e a homologação Turso não foi declarada concluída.**

---

**Fim do relatório — Fase 5.5.**
