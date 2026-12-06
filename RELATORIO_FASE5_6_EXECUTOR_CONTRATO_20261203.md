# CONEXO OS — FASE 5.6 — EXECUTOR CONFIÁVEL E CONTRATO DE IDENTIDADE

**Data:** 03/12/2026
**Repositório:** `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS`
**Natureza:** diagnóstico, arquitetura e duas correções locais. **Nenhum provedor externo foi integrado, nenhuma chave provisionada, nenhuma publicação/agendamento real executado.**

---

## 1. Estado inicial e final do Git

| Item | Inicial | Final |
|------|---------|-------|
| Diretório | `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS` | igual |
| Branch | `feat/editorial-quality-score-20261127` | igual |
| HEAD | `067968740f0c09c8fbabdfde4b73200f492adc88` | igual |
| Tracked modificados | 18 | 18 |
| Untracked | 98 | 102 (novos: 3 `.bak_fase56`, 1 arquivo de teste, 1 relatório) |
| Staged | 0 | 0 |
| Backups `.bak_fase54` / `.bak_fase55` | 6 / 3 | intactos |

Nenhum arquivo preexistente foi sobrescrito, movido ou excluído. Nenhum commit, push, merge, deploy, acesso WordPress/Turso remoto, leitura/impressão/alteração de segredos, `.env`, `git stash/reset/checkout/clean/restore`, `git add .`/`git add -A`.

---

## 2. Diagnóstico da fronteira de confiança atual

Reutilizando a auditoria da Fase 5.5 (sem repeti-la):

- `issue_operator()` é a única via legítima de emissão e o marcador privado impede fabricação direta.
- **Porém** `reject_declared_identity()` aceitava um `AuthenticatedOperator` emitido quando o **chamador** o entregava como `operator_identity`. Um objeto legítimo emitido para outra ação/recurso era tratado como identidade declarada aceita em `publish`/`schedule` e no broker.
- `operator_authenticator=` é parâmetro público em `publish_package` e `publish_via_broker`; `configure_authenticator()` é público. Qualquer código no mesmo processo pode instalar um autenticador permissivo — **encapsulamento Python não é fronteira de segurança**.
- `auth_context` é opaco e não carrega expiração, emissor, audiência, `jti` nem vínculo criptográfico.
- `publish_package` repassa autenticador/contexto ao broker, que reautentica — correto como defesa em profundidade, mas sem artefato verificável propagado.
- Pipeline e CLIs não fornecem contexto: hoje ficam fail-closed, o que é seguro, mas bloqueia operação real até existir executor.

---

## 3. Arquitetura recomendada do executor confiável

**Componente:** `conexo_identity_executor` — processo/serviço interno separado, com credenciais próprias em cofre, **não importável nem configurável pelo código chamador**.

1. O chamador envia uma solicitação opaca: operação (`publish`/`schedule`), recurso (artigo/versão/post), ID de correlação e uma credencial de serviço do chamador.
2. O executor autentica a solicitação (mTLS ou token de serviço), autentica o humano/service no IdP e valida o token recebido.
3. O executor cria um `AuthContext` de curta duração, vinculado a ação, recurso, `iss`, `aud`, `exp`, `jti`, e chama internamente `issue_operator()`.
4. O executor devolve ao chamador apenas um **handle opaco/asserção assinada** — nunca um `AuthenticatedOperator` que o chamador possa construir ou alterar.
5. `publish_package` e o broker apresentam o handle ao executor (introspecção) ou verificam a asserção com chave pública; ambos revalidam ação/recurso antes de autorizar.
6. Sem executor, sem handle, handle expirado/revogado ou ação/recurso incompatível: **bloqueio antes de qualquer escrita**.

**Critério de fronteira:** a emissão só é confiável se o chamador não puder controlar o processo emissor. Esconder `configure_authenticator()` ou usar variáveis privadas de Python **não** satisfaz esse critério; a separação de processo/serviço é requisito, não detalhe de implementação.

### Categorias de identidade

| Categoria | Responsabilidade | Não pode |
|-----------|------------------|----------|
| **A. Operador humano** | Autenticar-se no IdP (MFA), ter permissões próprias e ações vinculadas ao seu `sub` | Usar identidade de serviço ou herdar privilégios automáticos |
| **B. Identidade de serviço** | Automations com principal distinto e escopo mínimo (ex.: publicar versão já aprovada) | Herdar privilégios humanos ou autenticar-se como operador |
| **C. Conta de serviço WordPress** | Comunicação técnica (`WP_USER`/`WP_APP_PASSWORD`, `check_identity`, ID 4) | Representar o humano ou substituir autorização editorial |

Somente A e B, via executor, produzem identidade autenticada. C é transporte, nunca autoridade editorial.

---

## 4. Contrato de identidade definido

Campos mínimos da asserção (padrão JWT/OIDC, sem formato proprietário):

| Campo | Finalidade |
|-------|------------|
| `operator_id` / `sub` | Identificador do operador ou serviço |
| `identity_type` | `human` ou `service` |
| `iss` | Emissor confiável (allowlist) |
| `aud` | Audiência (MKT-RSS / executor / broker) |
| `iat` / `exp` | Instante de emissão e expiração curta |
| `jti` | Identificador único da credencial/requisição |
| `action` | `publish` ou `schedule` |
| `resource` | Artigo/versão/post autorizados |
| `revocation_status` | Estado ou ponteiro para consulta de revogação |

Validações: assinatura padrão (JWS/JWKS ou introspecção), janela temporal, `iss`/`aud`, unicidade de `jti` com consumo único (anti-replay), consulta de revogação, indisponibilidade → fail-closed e registro de auditoria (`identity.authenticated`, `authorization.granted/denied`) com ID de correlação e hash do pacote, sem segredos. Não implementar criptografia própria.

---

## 5. Fluxo de propagação até o broker

`Operador/serviço → IdP → executor confiável → pipeline → publish_package → broker → WordPress`

| Fronteira | Verificação | Falha |
|-----------|-------------|-------|
| Operador/serviço → IdP | Credencial do usuário/principal de serviço | Acesso negado |
| IdP → executor | Assinatura, `iss`, `aud`, `exp`, `jti` | `IDENTITY_NOT_AUTHENTICATED` |
| Executor → pipeline | Asserção assinada + correlação; `issue_operator()` interno | Sem asserção, sem emissão |
| Pipeline → `publish_package` | Handle opaco repassado; nenhum objeto fabricável pelo chamador | `IDENTITY_AUTHENTICATOR_MISSING` |
| `publish_package` → broker | Revalidação de `action`/`resource` e do handle antes do POST | `BrokerBlocked(IDENTITY_*)` |
| Broker → WordPress | Endpoint assinado, HMAC, readback, nonce | Bloqueio antes da escrita |

No broker, `publication_reference` e `owner_release` permanecem como controles **adicionais**; a identidade autenticada e a autorização não são substituídas por eles.

---

## 6. Vulnerabilidades corrigidas e pendentes

| Vulnerabilidade | Status |
|-----------------|--------|
| Fabricação direta de `AuthenticatedOperator` (5.5) | Corrigida — marcador de emissão |
| **Operador emitido entregue pelo chamador era aceito** | **Corrigida nesta fase** — `reject_declared_identity()` rejeita qualquer objeto fornecido pelo chamador |
| Broker lançava exceção crua para identidade declarada | Corrigida — passou a `BrokerBlocked` com código estável |
| Injeção de autenticador permissivo via parâ público | **Pendente** — exige executor isolado; não simulada |
| `configure_authenticator()` global substituível por código no processo | **Pendente** — mesma causa; documentada |
| Validação de assinatura/expiração/emissor/audiência/replay/revogação | **Pendente** — depende do provedor e do executor |
| Isolamento de credenciais e configuração do executor | **Pendente** — depende de serviço/cofre |

---

## 7. Arquivos alterados e justificativa

| Arquivo | Justificativa |
|---------|---------------|
| `mkt_flow_p0/editorial_identity_provider.py` | `reject_declared_identity()` passou a rejeitar **qualquer** identidade entregue pelo chamador, inclusive `AuthenticatedOperator` emitido |
| `mkt_flow_p0/editorial_broker_transport.py` | Erro de identidade declarada agora é convertido em `BrokerBlocked` com o mesmo código estável |
| `tests/test_fase55_trust_boundary.py` | Teste ajustado ao contrato endurecido |
| `tests/test_fase56_executor_contract.py` | **Novo** — 3 testes direcionados: operador emitido rejeitado em `publish`, `schedule` e broker direto |
| 3 × `*.bak_fase56` | Preservação anterior à edição |
| `RELATORIO_FASE5_6_EXECUTOR_CONTRATO_20261203.md` | Este relatório |

Nenhum outro módulo de produção foi alterado. `DenyAllAuthenticator`, os controles da Fase 5.4 e `issue_operator()` permanecem intactos.

---

## 8. Testes executados nesta fase

**Executados agora (alterações diretas):**

| Comando / bloco | Resultado |
|-----------------|-----------|
| `test_fase56_executor_contract.py` + `test_fase55_trust_boundary.py` + `test_fase54_identidade_bypass.py` | 27 PASS, 0 FAIL, 0 ERROR |
| + broker (`test_broker_ordem_seguranca.py`, `test_editorial_broker_transport.py`) | 37 PASS |
| + `test_seo_transport_safety.py`, `test_editorial_transport.py` | 58 PASS, 1 SKIP (pré-existente), 0 FAIL, 0 ERROR |

Cobertura exigida pela política de testes: identidade ausente, forjada e entregue pelo chamador; autenticador indisponível; autorização por ação e recurso incompatíveis; chamada direta ao transporte e ao broker; nenhuma credencial reutilizada com sucesso.

**Baseline anterior — citado, NÃO executado nesta fase** (conforme Seção 9 do briefing): 25/25 persistência local; 230 + 2 subtests da sequência 4D.1–4D.5; 24 novos testes 5.5 + 5.4; 37 broker. Os componentes correspondentes não foram alterados nesta fase, não havia motivo para repeti-los.

---

## 9. Riscos e dependências externas

1. Executor isolado (processo/serviço) com credenciais próprias — não existe ainda.
2. Provedor de identidade compatível com OIDC/OAuth 2.0 e tokens assinados — não escolhido.
3. Cofre para chaves, lista de revogação e armazenamento de `jti` consumidos.
4. Política RBAC/ABAC formal por ação e recurso.
5. Canal autenticado entre pipeline/CLI e executor; remoção da capacidade de injetar autenticador pelo chamador.
6. Homologação Turso/WordPress e provisionamento HMAC continuam pendentes.

---

## 10. Próxima ação recomendada

1. Especificar e implementar o executor isolado como componente separado, com canal autenticado e permissões mínimas.
2. Definir o contrato de token (JWT: `iss`, `aud`, `exp`, `jti`, `action`, `resource`, revogação) e o ponto de verificação no executor.
3. Substituir `operator_authenticator=` por um handle opaco verificável junto ao executor, eliminando a injeção pelo chamador.
4. Somente então avaliar e escolher o provedor compatível; depois, homologação isolada.

---

## 11. Classificação final

**APROVADA COM RESSALVAS.**

Critérios atendidos: fronteira definida sem depender de encapsulamento privado (a separação de processo é declarada como requisito); arquitetura do executor documentada; identidade humana e de serviço separadas da conta WP; contrato preparado para padrões consolidados; propagação até o broker especificada; injeção/falsificação/replay tratados ou explicitamente bloqueados; testes direcionados aprovados; fail-closed preservado; working tree e arquivos preexistentes preservados.

Ressalva: a aprovação é do **desenho e das correções locais**. O executor isolado e o provedor real não existem; publicação e agendamento reais permanecem bloqueados, e a homologação Turso não foi declarada concluída.

---

**Fim do relatório — Fase 5.6.**
