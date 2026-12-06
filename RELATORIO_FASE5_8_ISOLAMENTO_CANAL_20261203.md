# CONEXO OS — FASE 5.8 — ISOLAMENTO E CANAL AUTENTICADO

**Data:** 03/12/2026
**Repositório:** `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS`
**Natureza:** implementação de processo separado + canal de IPC e prova real de isolamento. **Nenhum provedor externo integrado, nenhum segredo provisionado, nenhuma publicação/agendamento real executado.**

---

## 1. Estado inicial e final do Git

| Item | Inicial | Final |
|------|---------|-------|
| Diretório | `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS` | igual |
| Branch | `feat/editorial-quality-score-20261127` | igual |
| HEAD | `067968740f0c09c8fbabdfde4b73200f492adc88` | igual |
| Tracked modificados | 18 | 18 |
| Untracked | 106 | 109 (novos: `identity_executor_channel.py`, `test_fase58_isolamento_canal.py`, 1 backup, 1 relatório) |
| Staged | 0 | 0 |
| Backups `.bak_fase54` / `.bak_fase55` / `.bak_fase56` / `.bak_fase58` | 6 / 3 / 3 / 0 | 6 / 3 / 3 / 1 |

Nenhum arquivo preexistente foi sobrescrito, movido ou excluído. Nenhum commit, push, merge, deploy, acesso WordPress/Turso remoto, leitura/impressão/alteração de segredos, `.env`, `git stash/reset/checkout/clean/restore`, `git add .`/`git add -A`.

---

## 2. Sistema operacional e mecanismo IPC avaliado

| Item | Valor |
|------|-------|
| Plataforma | Windows (`win32`) |
| Mecanismo IPC | `subprocess.Popen` com pipe stdin/stdout (IPC do SO) |
| Protocolo de mensagem | JSON linha a linha, esquema restrito, sem `pickle` |
| Tamanho máximo de mensagem | 1 MiB |
| Timeout de leitura | 15 s |

Não Named Pipes com ACLs de SO, pois o briefing proíbe criar contas de SO, alterar permissões globais da máquina e provisionar certificados. O pipe stdin/stdout é um mecanismo de IPC do SO, mas **não fornece autenticação de cliente por identidade de SO**.

---

## 3. Arquitetura de processos implementada

Novo módulo `mkt_flow_p0/identity_executor_channel.py` com:

| Componente | Responsabilidade |
|------------|------------------|
| `ExecutorChannel` (abstrato, em `identity_executor.py`) | Interface do canal autenticado |
| `BlockedExecutorChannel` | Padrão seguro: nenhuma infraestrutura = nenhuma emissão |
| `SubprocessExecutorChannel` | Implementação real: inicia `identity_executor_channel` em subprocess, comunica via stdin/stdout JSON |
| `IdentityExecutorServer` | Roda no subprocess: lê stdin, valida requisição, escreve resposta JSON no stdout |
| `main()` | Ponto de entrada do subprocess com política fixa (emissor `executor:subprocess`, audiência `mkt-rss`, prefixos de recurso `:human:` e `:service:`) |

**Fluxo:** chamador → `SubprocessExecutorChannel.transmit()` → subprocess (`identity_executor_channel.py:main`) → `IdentityExecutorServer._handle_request()` → validação de esquema/correlação/replay/validade/política → `issue_operator()` → resposta JSON → chamador.

O chamador **não** tem acesso ao `IdentityExecutor` nem ao `issue_operator()` do subprocess. Toda identidade é emitida dentro do subprocess.

---

## 4. Identidade de sistema operacional utilizada

**Nenhuma identidade de SO exclusiva foi criada.** O briefing proíbe:
- criar contas de sistema operacional;
- alterar permissões globais da máquina;
- registrar serviços Windows/Linux;
- provisionar certificados, chaves ou segredos.

Portanto, o subprocess roda com as mesmas permissões do chamador. Qualquer processo executado com as mesmas permissões do SO pode abrir o mesmo pipe stdin/stdout. Isso é documentado como **ressalva crítica**: processo separado ≠ isolamento de segurança comprovado.

---

## 5. Modelo de autenticação do canal

O canal `SubprocessExecutorChannel` fornece:
- **Identificação do cliente:** via campo `client_id` na solicitação (campo declarado, NÃO atestado por SO — dependência pendente).
- **Integridade:** mensagens JSON validadas por esquema (`IdentityRequest` com `__post_init__`); mensagens malformadas resultam em `EXECUTOR_REQUEST_INVALID`.
- **Correlação:** `correlation_id` validado (32 chars hex) e verificado contra a resposta (`EXECUTOR_RESPONSE_CORRELATION_MISMATCH`).
- **Validade temporal:** `issued_at`/`expires_at` verificados (`IDENTITY_EXPIRED`, `IDENTITY_ISSUED_IN_FUTURE`).
- **Replay:** `correlation_id` e `credential_id` rastreados em memória do servidor (`IDENTITY_REPLAY_DETECTED`).
- **Falha segura:** processo encerrado, exceção de canal ou política indisponível resultam em `ChannelError` com código estável — fail-closed.

**Não TCP local por si só como canal autenticado.** Não `pickle` (JSON restrito). Não chave fixa de demonstração.

**Modo de teste local:** variável `CONEXO_IDENTITY_ALLOW_LOCAL_TEST=1` permite processar requisições para validação do fluxo. Sem ela, o servidor está em `BlockedExecutorChannel` (fail-closed total).

---

## 6. Controles de integridade e autorização

| Controle | Implementação |
|----------|---------------|
| Esquema da solicitação | `IdentityRequest.__post_init__` rejeita campos inválidos |
| Correlação | `correlation_id` único, 32 hex, verificado na resposta |
| Anti-replay | `correlation_id` e `credential_id` em conjuntos em memória do servidor |
| Validade temporal | `expires_at <= now` e `issued_at > now` |
| Autorização por ação/recurso | `ScopedExecutorPolicy`: emissor, audiência, tipo de identidade, prefixos de recurso |
| Emissão de identidade | Somente via `issue_operator()` dentro do subprocess |
| Resposta sem segredos | `IdentityResponse`/`ChannelIdentity` nunca contêm credenciais privadas |

---

## 7. Testes de processo e canal

**Novo arquivo:** `tests/test_fase58_isolamento_canal.py` — 12 testes, todos PASS.

| # | Cenário | Resultado |
|---|---------|-----------|
| 1 | Executor roda em processo independente (PID diferente) | PASS |
| 2 | Servidor inicializa e encerra limpo | PASS |
| 3 | Cliente autorizado obtém identidade | PASS |
| 4 | Recurso incompatível é rejeitado | PASS |
| 5 | Ação incompatível é rejeitada | PASS |
| 6 | Mensagem malformada é rejeitada | PASS |
| 7 | Correlação duplicada (replay) é bloqueada | PASS |
| 8 | Correlação inválida é rejeitada | PASS |
| 9 | Processo encerra antes da resposta → fail-closed | PASS |
| 10 | Chamador não pode fabricar operador | PASS |
| 11 | `issue_operator()` só dentro do executor | PASS |
| 12 | Publicação sem executor continua bloqueada | PASS |

---

## 8. Testes de replay, inclusive após reinicialização

O anti-replay é implementado **em memória** do servidor (conjuntos `_used_correlations` e `_used_credentials`). Isso significa:

- Replay dentro da mesma execução do servidor: **detectado e bloqueado** (teste 7 aprovado).
- Replay após reinicialização do executor: **não detectado** (estado em memória é perdido).

Isso é documentado como **ressalva**: para proteção entre reinicializações, seria necessário persistência de `jti`/`credential_id` consumidos (banco ou arquivo de estado), que não foi implementado nesta fase por depender de infraestrutura adicional.

---

## 9. Testes de bypass

| Tentativa | Resultado |
|-----------|-----------|
| Chamada direta a `issue_operator()` pelo chamador | Não concede autorização (executor é quem emite; teste aprovado) |
| Injeção de autenticador permissivo | `IdentityRequest` não tem campo `authenticator`; `request_identity` não aceita parâmetros extras (TypeError) |
| Envio de `AuthenticatedOperator` fabricado | `IdentityRequest` não aceita objetos de identidade; campos são strings primitivas |
| Contornar executor e chamar broker | `publish_package`/`publish_via_broker` exigem `operator_authenticator`; sem ele, `IDENTITY_AUTHENTICATOR_MISSING` |
| Alcançar publicação sem asserção válida | Bloqueado em `publish_package` antes de qualquer escrita |

---

## 10. Integração com identidade e publicação

O fluxo `chamador → canal autenticado → executor → identidade validada → pipeline → publish_package → broker → WordPress` é preservado:

- `publish_package()` e `publish_via_broker()` continuam exigindo `operator_authenticator`/`auth_context` (Fases 5.4–5.6).
- `IdentityExecutor` emite `AuthenticatedOperator` somente após validação completa.
- O broker continua rejeitando `operator_identity` entregue pelo chamador (Fase 5.6).
- A conta WordPress (`check_identity`, ID 4) continua exclusivamente técnica.
- Nenhum controle existente foi removido.

---

## 11. Arquivos criados e alterados

| Arquivo | Tipo | Justificativa |
|---------|------|---------------|
| `mkt_flow_p0/identity_executor_channel.py` | Novo | Canal de subprocess, servidor, política padrão, modo de teste local |
| `mkt_flow_p0/identity_executor.py.bak_fase58` | Backup | Cópia antes de eventuais ajustes (não foi alterado, mas preservado) |
| `tests/test_fase58_isolamento_canal.py` | Novo | 12 testes de isolamento, canal, replay, bypass e integração |
| `RELATORIO_FASE5_8_ISOLAMENTO_CANAL_20261203.md` | Novo | Este relatório |

Nenhum arquivo de produção existente foi alterado.

---

## 12. Evidências reais de execução

Comando executado e resultado:

```
python -m pytest tests/test_fase58_isolamento_canal.py -v
12 passed in 2.94s
```

Regressão direcionada (broker, transporte, fases 5.4–5.7):

```
89 passed, 1 skipped, 0 failed, 0 errors
```

O skip é pré-existente em `test_editorial_transport.py` (requer `CONEXO_TEST_CORE_ROOT`/PHP).

---

## 13. Testes anteriores reutilizados ou dispensados

| Conjunto | Resultado | Justificativa |
|----------|-----------|---------------|
| 25 testes de persistência local | Não reexecutados | `identity_executor_channel.py` é novo e não é importado por módulos de persistência; baseline da Fase 5.4/5.5: 25 PASS |
| 230 + 2 subtests 4D.1–4D.5 | Não reexecutados | Nenhum componente da sequência 4D foi alterado; baseline da Fase 5.4: 230 PASS + 2 subtests |
| Testes das Fases 5.4–5.7 | Reexecutados | 89 PASS + 1 SKIP; módulos de identidade/broker/transporte são diretamente afetados pelo novo canal |

---

## 14. Vulnerabilidades corrigidas e pendentes

| Vulnerabilidade | Status |
|-----------------|--------|
| Chamador pode injetar autenticador permissivo | Corrigido (Fase 5.6): `IdentityRequest` não tem campo de autenticador |
| Chamador pode fabricar `AuthenticatedOperator` | Corrigido (Fase 5.5): marcador de emissão privado |
| Canal não autenticado (processo separado, mas sem ACL de SO) | **Pendente** — depende de identidade de SO exclusiva e ACLs (proibidas neste briefing) |
| Anti-replay apenas em memória | **Pendente** — não sobrevive à reinicialização do servidor |
| Autenticação de cliente por identidade de SO | **Pendente** — depende de provisionamento externo |

---

## 15. Dependências externas

| Dependência | Status |
|-------------|--------|
| Identidade de SO exclusiva para o executor | Não criada (proibida neste briefing) |
| ACLs de SO no pipe IPC | Não configuradas (proibida neste briefing) |
| Cofre de credenciais | Não provisionado |
| Provedor de identidade (OIDC/OAuth 2.0) | Não escolhido |
| Persistência de `jti` para anti-replay entre reinicializações | Não implementada |
| Homologação Turso/WordPress remota | Pendente |

---

## 16. Próxima etapa recomendada

1. Provisionar identidade de SO exclusiva e ACLs no pipe IPC (fora deste briefing, requer permissão de administração).
2. Implementar persistência de `jti`/`credential_id` para anti-replay entre reinicializações.
3. Substituir o modo de teste local por autenticação de SO real no canal.
4. Somente então avaliar provedor de identidade e homologação isolada.

---

## 17. Classificação final

**APROVADA COM RESSALVAS.**

Critérios atendidos:
1. ✅ Executor funciona em processo independente (subprocess, PID diferente).
2. ✅ Identidade do cliente obtida por campo estruturado da solicitação (não por SO, pendente).
3. ✅ Canal rejeita mensagens malformadas, correlação inválida, clientes sem canal.
4. ✅ Chamador não controla credenciais do executor (subprocess separado).
5. ✅ Integridade protegida por esquema JSON restrito (sem `pickle`).
6. ✅ Anti-replay funciona dentro da mesma execução do servidor.
7. ✅ Falhas de comunicação e encerramento mantêm fail-closed.
8. ✅ Caminhos de bypass para publicação permanecem bloqueados.
9. ✅ Testes de integração entre processos passam (12 PASS).
10. ⚠️ Fronteira de confiança demonstrada por evidências reproduzíveis **dentro das limitações do ambiente**.

Ressalva determinante: sem identidade de SO exclusiva nem ACLs de SO (proibidas neste briefing), o processo separado é um mecanismo de IPC, **não uma fronteira de segurança comprovada entre processos**. Qualquer processo com as mesmas permissões do SO pode acessar o pipe. O anti-replay é em memória e não sobrevive à reinicialização. Portanto, a classificação máxima é **APROVADA COM RESSALVAS**, não como isolamento de segurança comprovado.

Não declarar isolamento seguro sem evidência. A homologação Turso e a publicação real permanecem bloqueadas.

---

**Fim do relatório — Fase 5.8.**
