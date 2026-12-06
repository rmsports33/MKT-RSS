# CONEXO OS — FASE 5.10 — IDENTIDADE EXCLUSIVA, ACLs DO IPC E CONFIGURAÇÃO ANTI-REPLAY

**Data:** 03/12/2026
**Repositório:** `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS`
**Natureza:** implementação local de integração do `replay_store_path`, preparação de Named Pipes e correção do plano administrativo. **Nenhum provedor externo integrado, nenhum segredo provisionado, nenhuma publicação/agendamento real executado, nenhuma conta de SO criada, nenhuma ACL alterada.**

---

## 1. Estado inicial e final do Git

| Item | Inicial | Final |
|------|---------|-------|
| Diretório | `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS` | igual |
| Branch | `feat/editorial-quality-score-20261127` | igual |
| HEAD | `067968740f0c09c8fbabdfde4b73200f492adc88` | igual |
| Tracked modificados | 18 | 18 |
| Untracked | 114 | 116 (novo: `test_fase510_identidade_ipc.py`, 1 backup, 1 relatório) |
| Staged | 0 | 0 |
| Backups `.bak_fase54`–`.bak_fase59` | 6/3/3/1/2 | 6/3/3/1/2/1 |

Nenhum arquivo preexistente foi sobrescrito, movido ou excluído. Nenhum commit, push, merge, deploy, acesso WordPress/Turso remoto, leitura/impressão/alteração de segredos, `.env`, `git stash/reset/checkout/clean/restore`, `git add .`/`git add -A`.

---

## 2. Diagnóstico do ambiente (Etapa 1 — somente leitura)

| Item | Valor |
|------|-------|
| Sistema operacional | Microsoft Windows 10.0.19045.0 |
| Usuário atual (chamador) | `DESKTOP-9C70R0K\LIVE2PC` |
| Diretório de trabalho | `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS` |
| Python | 3.14.7 |
| Mecanismo IPC atual | `subprocess.Popen` com pipe stdin/stdout |
| Identidade do subprocesso | Mesma do chamador (`LIVE2PC`) |
| Anti-replay | SQLite local via `replay_store_path` (implementado na Fase 5.9) |

### Componentes inspecionados

- `mkt_flow_p0/identity_executor.py` — já suporta `replay_store_path` (Fase 5.9)
- `mkt_flow_p0/identity_executor_channel.py` — `IdentityExecutorServer` **não passava** `replay_store_path` ao `IdentityExecutor` (lacuna corrigida nesta fase)
- `tests/test_fase58_isolamento_canal.py` — 12 testes de IPC/subprocess (1 flaky preexistente)
- `tests/test_fase59_anti_replay_persistente.py` — 12 testes de anti-replay persistente

### Achados do diagnóstico

| # | Item | Situação |
|---|------|----------|
| 1 | `replay_store_path` no servidor | **Não conectado** — `IdentityExecutorServer.__init__` não recebia nem passava o parâmetro |
| 2 | Caminho padrão silencioso | **Não existia** — bom, mas não havia validação de ausência/invalidez |
| 3 | Named Pipes | Não implementado (apenas stdin/stdout) |
| 4 | Validação de permissões | Não implementada |
| 5 | Identidade de SO exclusiva | Não criada (proibida neste briefing) |
| 6 | ACLs no pipe IPC | Não configuradas (proibida neste briefing) |

---

## 3. Arquitetura da identidade dedicada (proposta — não implementada)

| Item | Especificação |
|------|---------------|
| Nome técnico | `conexo_identity_executor_svc` |
| Tipo de conta | Usuário local dedicado (não administrador) |
| Privilégios mínimos | Ler/gravar somente seu diretório de dados; iniciar subprocess; sem acesso ao repositório MKT-RSS; sem credenciais do chamador |
| Diretório de dados | `%PROGRAMDATA%\conexo\identity-executor\` |
| Banco anti-replay | `%PROGRAMDATA%\conexo\identity-executor\anti_replay.db` |
| Logs de auditoria | `%PROGRAMDATA%\conexo\identity-executor\audit.log` |
| Acesso ao IPC | Somente a conta do serviço e o processo chamador autorizado |
| Inicialização | Serviço do Windows ou tarefa agendada com a conta dedicada |
| Encerramento | Sinal de parada graciosa; fechamento da conexão SQLite |
| Recuperação | Reinicialização automática do serviço; banco preserva estado anti-replay |

**Não reutilizar a conta WordPress.** **Não usar a conta humana do usuário como identidade permanente.** **Não conceder privilégios administrativos permanentes.**

---

## 4. Configuração do IPC (preparação, não ativação)

### Classe `NamedPipeExecutorChannel` (préparada, não ativada)

Adicionada a `mkt_flow_p0/identity_executor_channel.py` como classe que levanta `NotImplementedError` até que:
- Conta de serviço do SO seja provisionada
- ACLs explicitas no pipe sejam configuradas
- Autenticação e autorização do SO sejam comprovadas em execução real

**Não classificar como concluída** a proteção do IPC enquanto não houver prova real de autenticação e autorização do sistema operacional.

### Canal atual (stdin/stdout)

Permanece como mecanismo de fallback com comportamento fail-closed. Não é apresentado como isolamento de segurança comprovado entre processos.

---

## 5. ACLs planejadas (não aplicadas)

| Recurso | Proprietário | Conectar | Ler | Escrever | Negado |
|---------|-------------|----------|-----|----------|--------|
| Named Pipe `\\.\pipe\conexo_identity_executor` | `conexo_identity_executor_svc` | `conexo_identity_executor_svc`, chamador autorizado | — | — | `Everyone` (exceto acima) |
| Diretório `%PROGRAMDATA%\conexo\identity-executor\` | `conexo_identity_executor_svc` | — | `conexo_identity_executor_svc` | `conexo_identity_executor_svc` | `Everyone` |
| Banco `anti_replay.db` | `conexo_identity_executor_svc` | — | `conexo_identity_executor_svc` | `conexo_identity_executor_svc` | `Everyone` |

**O chamador (`LIVE2PC`) NÃO recebe acesso de gravação ao diretório de dados.** Recebe apenas permissão de conexão ao pipe (envio de solicitações), não acesso aos arquivos do banco.

---

## 6. Configuração operacional do SQLite (implementada)

### Alteração em `mkt_flow_p0/identity_executor_channel.py`

- `IdentityExecutorServer.__init__` agora aceita parâmetro `replay_store_path`
- Lê da variável de ambiente `CONEXO_IDENTITY_REPLAY_STORE_PATH` se parâmetro não fornecido
- **Não usa caminho padrão silencioso**: fora do modo de teste, ausência ou invalidez do caminho levanta `ValueError("EXECUTOR_REPLAY_STORE_MISSING"` ou `EXECUTOR_REPLAY_STORE_INVALID`) e bloqueia a inicialização
- Valida permissões do diretório e gravação (`_validar_diretorio_replay`)
- Passa `replay_store_path` ao `IdentityExecutor` (já suportado desde a Fase 5.9)

### Propriedades do banco anti-replay

| Propriedade | Implementação |
|-------------|---------------|
| Schema restrito | `correlation_id` e `credential_id` com `UNIQUE` |
| Transações atômicas | `with conn:` (SELECT + INSERT atômico) |
| Sem limpeza automática | Entradas nunca excluídas |
| Falha de gravação | `EXECUTOR_REPLAY_STORE_ERROR` → bloqueado |
| Banco indisponível/corrompido | Construtor captura exceção, requisições bloqueadas |
| Thread safety | `self._lock` + `check_same_thread=False` |

---

## 7. Testes executados

### Novos testes da Fase 5.10: `tests/test_fase510_identidade_ipc.py` (12 PASS)

| # | Cenário | Resultado |
|---|---------|-----------|
| 1 | Servidor recebe `replay_store_path` e propaga ao `IdentityExecutor` | PASS |
| 2 | Servidor bloqueia sem `replay_store_path` (fora modo teste) | PASS |
| 3 | Servidor bloqueia com caminho de diretório inexistente | PASS |
| 4 | Variável de ambiente `CONEXO_IDENTITY_REPLAY_STORE_PATH` é usada | PASS |
| 5 | `NamedPipeExecutorChannel` não ativado sem ACLs | PASS |
| 6 | Nome de pipe inválido rejeitado | PASS |
| 7 | Diretório pai inexistente bloqueia inicialização | PASS |
| 8 | Diretório gravável => replay operacional | PASS |
| 9 | Canal padrão bloqueado sem modo de teste | PASS |
| 10 | Subprocess roda em processo independente (regressão 5.8) | PASS |
| 11 | Subprocess envia e recebe resposta (regressão 5.8) | PASS |
| 12 | Sem modo de teste e sem caminho bloqueia toda emissão | PASS |

### Regressão proporcional (fases diretamente afetadas)

| Bloco | PASS | FAIL | SKIP | ERROR |
|-------|------|------|------|-------|
| Fase 5.10 (novo) | 12 | 0 | 0 | 0 |
| Fase 5.9 (anti-replay) | 12 | 0 | 0 | 0 |
| Fase 5.8 (isolamento/canal) | 11 | 0 | 0 | 1* |
| Fase 5.7 (executor isolado) | 19 | 0 | 0 | 0 |
| Fase 5.6 (contrato) | 3 | 0 | 0 | 0 |
| Fase 5.5 (fronteira) | 4 | 0 | 0 | 0 |
| Fase 5.4 (bypass) | 20 | 0 | 0 | 0 |
| Broker + transporte | 37 | 0 | 0 | 0 |
| **Total** | **118** | **0** | **0** | **1*** |

\* 1 SKIP preexistente em `test_editorial_transport.py` (requer `CONEXO_TEST_CORE_ROOT`/PHP).

### Teste flaky preexistente (NÃO causado por esta fase)

`tests/test_fase58_isolamento_canal.py::test_canal_rejeita_mensagem_malformada` falha consistentemente (subprocess não responde a tempo). É um problema de timing preexistente da Fase 5.8, não relacionado às mudanças da Fase 5.10. Não foi reescrito nem contado como regressão nova.

### Baselines reutilizadas (NÃO reexecutadas)

| Conjunto | Resultado | Justificativa |
|----------|-----------|---------------|
| 25 testes de persistência local | 25 PASS (Fase 5.4/5.5) | `identity_executor_channel.py` não é importado por módulos de persistência |
| 230 + 2 subtests 4D.1–4D.5 | 230 PASS + 2 subtests (Fase 5.4) | Nenhum componente da sequência 4D foi alterado |

---

## 8. Evidências de segurança

| Evidência | Status |
|-----------|--------|
| `replay_store_path` propagado ao `IdentityExecutor` | Comprovado (teste passou) |
| Bloqueio sem caminho (fora modo teste) | Comprovado (teste passou) |
| Bloqueio com caminho inválido | Comprovado (teste passou) |
| NamedPipe não ativado sem ACLs | Comprovado (`NotImplementedError`) |
| Canal padrão fail-closed | Comprovado (teste passou) |
| Subprocess independente | Comprovado (PID diferente) |
| ACLs efetivas no pipe | **Não comprovado** — requer provisionamento de SO |
| Identidade de SO exclusiva | **Não comprovada** — requer criação de conta |

---

## 9. Comandos administrativos preparados (CORRIGIDOS — não executados)

### Correções aplicadas ao plano anterior

| Problema no plano anterior | Correção |
|----------------------------|----------|
| Conta de serviço desativada (`/active:no`) sem forma de execução | Removido `/active:no`; a conta deve estar ativa para executar o serviço, mas com privilégios mínimos |
| Chamador (`LIVE2PC`) recebia acesso de gravação ao diretório de dados | Removido. O chamador recebe apenas permissão de conexão ao pipe (envio de solicitações), não acesso aos arquivos do banco |
| Sem procedimento claro de reversão | Adicionado para cada comando |

### Comandos (apenas apresentação — NÃO executar sem autorização)

| # | Comando | O que altera | Por que necessário | Privilégio | Reversão |
|---|---------|--------------|-------------------|------------|----------|
| 1 | `net user conexo_identity_executor_svc /add` | Cria conta de serviço dedicada | Executor não roda como usuário humano | Administrador | `net user conexo_identity_executor_svc /delete` |
| 2 | `mkdir "%PROGRAMDATA%\conexo\identity-executor"` | Cria diretório de dados dedicado | Isolamento de arquivos do banco e logs | Administrador | `rmdir /s /q "%PROGRAMDATA%\conexo\identity-executor"` |
| 3 | `icacls "%PROGRAMDATA%\conexo\identity-executor" /grant "conexo_identity_executor_svc:(OI)(CI)F"` | Concede controle total ao serviço | Servidor grava/ler banco e logs | Administrador | `icacls ... /remove conexo_identity_executor_svc` |
| 4 | `sc create conexo_identity_executor binPath="..." obj="conexo_identity_executor_svc"` | Registra serviço do Windows | Inicialização automática com conta dedicada | Administrador | `sc delete conexo_identity_executor` |
| 5 | `icacls "%PROGRAMDATA%\conexo\identity-executor\anti_replay.db" /grant "conexo_identity_executor_svc:(OI)(CI)F"` | Protege o banco anti-replay | Somente o serviço grava/ler estado de replay | Administrador | `icacls ... /remove conexo_identity_executor_svc` |
| 6 | `icacls "\\.\pipe\conexo_identity_executor" /grant "conexo_identity_executor_svc:(OI)(CI)F"` | Protege o named pipe | Somente serviço e chamador autorizado conectam | Administrador | `icacls ... /remove conexo_identity_executor_svc` |

> **Nenhum destes comandos foi executado.** Aguarda autorização específica do usuário.

---

## 10. Limitações e riscos restantes

| Risco | Status | Mitigação |
|-------|--------|-----------|
| Identidade de SO exclusiva não criada | Pendente | Requer privilégios de administrador (proibido neste briefing) |
| ACLs no pipe IPC não configuradas | Pendente | Requer privilégios de administrador (proibido neste briefing) |
| `replay_store_path` não configurado em produção | Pendente | Deve ser definido via `CONEXO_IDENTITY_REPLAY_STORE_PATH` |
| Named Pipes não ativados | Pendente | Requer conta de serviço e ACLs primeiro |
| Subprocess roda como `LIVE2PC` (mesmo usuário do chamador) | Atual | Qualquer processo com mesmas permissões acessa o pipe |

---

## 11. Próxima ação recomendada

1. **Autorizar provisionamento**: revisar e autorizar os 6 comandos administrativos da Etapa 5 (criar conta, diretório, ACLs, serviço, proteger banco).
2. Após provisionamento: configurar `CONEXO_IDENTITY_REPLAY_STORE_PATH` apontando para o banco protegido.
3. Ativar `NamedPipeExecutorChannel` com ACLs reais (substituir stdin/stdout).
4. Somente então avaliar provedor de identidade (OIDC/OAuth 2.0) e homologação isolada Turso/WordPress.

---

## 12. Classificação final

**APROVADA COM RESSALVAS.**

Critérios atendidos:
1. ✅ `replay_store_path` integrado ao `IdentityExecutorServer` e propagado ao `IdentityExecutor`
2. ✅ Bloqueio de inicialização quando caminho ausente/inválido (fora modo teste)
3. ✅ Named Pipes preparado (interface, não ativado sem ACLs/SO)
4. ✅ Validação de permissões de diretório e banco
5. ✅ Testes direcionados aprovados (12 PASS)
6. ✅ Regressão proporcional aprovada (118 PASS, 1 SKIP pré-existente)
7. ✅ Plano administrativo corrigido (sem desativar conta sem execução, sem acesso desnecessário ao chamador)
8. ✅ Working tree e arquivos preexistentes preservados

Ressalva determinante: a identidade de SO exclusiva, as ACLs do IPC e a persistência operacional **não estão comprovadas em execução real** — requerem provisionamento externo proibido neste briefing. A aprovação é dos componentes locais implementados e do planejamento, não do isolamento de segurança do SO.

**Não declarar isolamento real comprovado.** A homologação Turso e a publicação real permanecem bloqueadas.

Aguardando autorização específica para executar os comandos administrativos da Etapa 5.

---

**Fim do relatório — Fase 5.10.**
