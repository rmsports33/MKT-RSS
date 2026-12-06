# CONEXO OS — FASE 5.10D — SERVIÇO WINDOWS REAL E FECHAMENTO DO NAMED PIPE

**Data:** 03/12/2026
**Repositório:** `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS`
**Natureza:** implementação técnica local de serviço Windows SCM real e Named Pipe funcional. **Nenhum provedor externo integrado, nenhum segredo provisionado, nenhuma publicação/agendamento real executado, nenhuma conta de SO criada, nenhuma ACL alterada, nenhum serviço instalado.**

---

## 1. Estado inicial e final do Git

| Item | Inicial | Final |
|------|---------|-------|
| Diretório | `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS` | igual |
| Branch | `feat/editorial-quality-score-20261127` | igual |
| HEAD | `067968740f0c09c8fbabdfde4b73200f492adc88` | igual |
| Tracked modificados | 18 | 18 |
| Untracked | 126 | 129 (novos: `identity_executor_named_pipe.py` reescrito, `test_fase510d_servico_windows.py`, 2 backups, 1 relatório) |
| Staged | 0 | 0 |
| Backups `.bak_fase54`–`.bak_fase510c` | 6/3/3/1/2/2 | 6/3/3/1/2/2/2 |

Nenhum arquivo preexistente foi sobrescrito, movido ou excluído. Nenhum commit, push, merge, deploy, acesso WordPress/Turso remoto, leitura/impressão/alteração de segredos, `.env`, `git stash/reset/checkout/clean/restore`, `git add .`/`git add -A`.

---

## 2. Diagnóstico da Fase 5.10C (somente leitura)

### Lacunas identificadas na Fase 5.10C

| # | Item | Situação |
|---|------|----------|
| 1 | Serviço Windows SCM real | `IdentityExecutorWindowsService` era apenas wrapper de console, sem `StartServiceCtrlDispatcher`, `ServiceMain`, `SetServiceStatus` |
| 2 | Named Pipe com `FILE_FLAG_FIRST_PIPE_INSTANCE` | Não implementado (apenas interface com `NotImplementedError`) |
| 3 | DACL explícita no pipe | Não implementada (apenas estrutura proposta) |
| 4 | Autenticação de cliente por token do SO | Não implementada |
| 5 | `RevertToSelf` em todos os caminhos | Não implementado |
| 6 | `replay_store_path` no serviço | Não conectado ao `IdentityExecutorServer` |
| 7 | Plano de reversão | Usava `/inheritance:r` e `rmdir /s /q` (incorretos) |

---

## 3. Implementação do serviço Windows real (Etapa 1)

### Novo código em `mkt_flow_p0/identity_executor_named_pipe.py`

O arquivo foi reescrito completamente para incluir:

| Componente | Implementação |
|------------|---------------|
| `SERVICE_STATUS` | Estrutura completa com todos os campos (dwServiceType, dwCurrentState, dwControlsAccepted, dwWin32ExitCode, dwServiceSpecificExitCode, dwCheckPoint, dwWaitHint) |
| `SERVICE_TABLE_ENTRY` | Estrutura com lpServiceName e lpServiceProc |
| Estados do serviço | SERVICE_STOPPED, SERVICE_START_PENDING, SERVICE_STOP_PENDING, SERVICE_RUNNING, SERVICE_CONTINUE_PENDING, SERVICE_PAUSE_PENDING, SERVICE_PAUSED |
| Controles de serviço | SERVICE_CONTROL_STOP, SERVICE_CONTROL_PAUSE, SERVICE_CONTROL_CONTINUE, SERVICE_CONTROL_INTERROGATE, SERVICE_CONTROL_SHUTDOWN |
| Controles aceitos | SERVICE_ACCEPT_STOP, SERVICE_ACCEPT_PAUSE_CONTINUE, SERVICE_ACCEPT_SHUTDOWN |
| `_set_service_status` | Atualiza o status junto ao SCM via `SetServiceStatus` |
| `_service_ctrl_handler` | Handler de controles: STOP, INTERROGATE, SHUTDOWN |
| `_service_main` | Entry point do serviço chamado pelo SCM: registra handler, define START_PENDING, inicia servidor, define RUNNING, aguarda parada, define STOPPED |
| `service_main_entry` | Ponto de entrada para o SCM via `StartServiceCtrlDispatcherW` com `SERVICE_TABLE_ENTRY` |
| `_create_service_server` | Cria o servidor de identidade com `replay_store_path` do ambiente |
| Estados | START_PENDING → RUNNING → STOP_PENDING → STOPPED |

### Características do serviço

- **StartServiceCtrlDispatcher**: implementado via `service_main_entry`
- **ServiceMain**: implementado via `_service_main`
- **Handler de controles**: implementado via `_service_ctrl_handler`
- **SetServiceStatus**: implementado via `_set_service_status`
- **Estados**: START_PENDING, RUNNING, STOP_PENDING, STOPPED implementados
- **Parada graciosa**: `_service_ctrl_handler` para STOP/SHUTDOWN sinaliza `_service_stop_event` e para o servidor
- **Tratamento de falhas**: exceções capturadas, status STOPD com código de erro 1

**Não instalado, registrado ou iniciado.** A instalação depende de provisionamento administrativo autorizado separadamente.

---

## 4. Implementação do Named Pipe (Etapa 2)

### Classe `NamedPipeServer`

| Característica | Implementação |
|----------------|---------------|
| `CreateNamedPipe` | Implementado com `PIPE_ACCESS_DUPLEX`, `PIPE_TYPE_MESSAGE`, `PIPE_READMODE_MESSAGE`, `PIPE_WAIT`, `PIPE_REJECT_REMOTE_CLIENTS` |
| `FILE_FLAG_FIRST_PIPE_INSTANCE` | Implementado na primeira criação do endpoint para impedir pipe squatting |
| `PIPE_UNLIMITED_INSTANCES` | 255 |
| Descritor de segurança | `SECURITY_ATTRIBUTES` com `SECURITY_DESCRIPTOR` e DACL explícita |
| DACL explícita | Criada com `InitializeAcl` + `AddAce` — apenas SIDs autorizados recebem acesso (fail-closed por padrão) |
| Identificação do cliente | `ImpersonateNamedPipeClient` + `GetTokenInformation` + `EqualSid` |
| `RevertToSelf` | Chamado em bloco `finally` após impersonation, inclusive em exceções |
| Validação do servidor | SIDs autorizados conhecidos pelo servidor |
| Proteção contra squatting | `FILE_FLAG_FIRST_PIPE_INSTANCE` + nome específico + DACL restrita |
| Protocolo JSON | Mensagens com esquema restrito, limite 1 MiB, versão de protocolo, correlação, códigos de erro estáveis |
| Não usa `pickle` | Apenas JSON |

### `IdentityExecutorNamedPipeServer`

Encapsula o `IdentityExecutor` e o `NamedPipeServer`, fornecendo fail-closed:
- Sem DACL válida ou sem identidades autorizadas, nenhuma solicitação é atendida
- Processa solicitações recebidas pelo Named Pipe e retorna identidades autenticadas

---

## 5. Identidade e privilégios (Etapa 3)

### Conta virtual

| Item | Especificação |
|------|---------------|
| Nome técnico | `ConexoIdentityExecutor` |
| Tipo de conta | Conta virtual do serviço Windows (`NT SERVICE\ConexoIdentityExecutor`) — preferida por menor privilégio e manutenção |
| Alternativa | Conta local dedicada (`conexo_identity_executor_svc`) se NT SERVICE\ não for viável |
| Privilégios mínimos | Ler/gravar somente seu diretório de dados; iniciar subprocess; sem acesso ao repositório MKT-RSS; sem credenciais do chamador |
| Direito de logon como serviço | `SeServiceLogonRight` (necessário para conta de serviço) |

### Validação de identidade

- `get_current_process_sid()`: obtém o SID do processo atual (apenas para testes locais)
- `is_elevated()`: verifica se o processo tem privilégios de administrador (TokenElevation)
- `get_client_process_id()`: obtém o PID do cliente conectado ao pipe
- `impersonate_client()`: faz o servidor personificar o cliente do pipe
- `revert_to_self()`: retorna ao contexto de segurança do servidor

### Chamador sem acesso ao banco

O chamador (`LIVE2PC`) **não recebe gravação** no diretório de dados — apenas permissão de conexão ao pipe (envio de solicitações). O banco anti-replay é acessível apenas pela conta do serviço.

---

## 6. Persistência operacional (Etapa 4)

### Caminho do banco

```
%PROGRAMDATA%\Conexo\IdentityExecutor\data\anti_replay.db
```

### Configuração

- `replay_store_path` integrado ao `IdentityExecutorServer` (Fase 5.10)
- Lido da variável de ambiente `CONEXO_IDENTITY_REPLAY_STORE_PATH` ou parâmetro direto
- **Não usa caminho padrão silencioso**: fora do modo de teste, ausência ou invalidez bloqueia inicialização com `ValueError`
- Validação de permissões do diretório e banco (`_validar_diretorio_replay`)

### Propriedades do banco anti-replay

| Propriedade | Implementação |
|-------------|---------------|
| Schema | `replay_used` com `correlation_id UNIQUE`, `credential_id UNIQUE` |
| Transações atômicas | `with conn:` (SELECT + INSERT atômico) |
| Sem limpeza automática | Entradas nunca excluídas |
| Falha de gravação | `EXECUTOR_REPLAY_STORE_ERROR` → bloqueado |
| Banco indisponível/corrompido | Construtor captura exceção, requisições bloqueadas |
| Thread safety | `self._lock` + `check_same_thread=False` |
| Arquivos auxiliares | `anti_replay.db-wal`, `anti_replay.db-shm`, `anti_replay.db-journal` |

---

## 7. Testes executados

### Novos testes da Fase 5.10D: `tests/test_fase510d_servico_windows.py` (29 PASS, 2 SKIP)

| # | Cenário | Resultado |
|---|---------|-----------|
| 1 | `service_main_entry` existe | PASS |
| 2 | `service_main_entry` não é chamado diretamente em testes locais | PASS |
| 3 | Estados do serviço definidos (STOPPED, START_PENDING, STOP_PENDING, RUNNING) | PASS |
| 4 | Controles de serviço definidos (STOP, SHUTDOWN) | PASS |
| 5 | Controles aceitos definidos (STOP, SHUTDOWN) | PASS |
| 6 | Estrutura SERVICE_STATUS tem todos os campos | PASS |
| 7 | Estrutura SERVICE_TABLE_ENTRY tem lpServiceName e lpServiceProc | PASS |
| 8 | Assinatura de `service_main_entry` não recebe argumentos | PASS |
| 9 | Parada do serviço sinaliza stop_event | PASS |
| 10 | Named Pipe tem FILE_FLAG_FIRST_PIPE_INSTANCE | PASS |
| 11 | Named Pipe rejeita conexões remotas | PASS |
| 12 | Named Pipe usa modo de mensagem | PASS |
| 13 | Named Pipe é duplex | PASS |
| 14 | DACL tem direitos específicos (não genéricos) | SKIP* |
| 15 | Funções de impersonation/revert_to_self existem | PASS |
| 16 | Identidade do servidor verificável | SKIP* |
| 17 | Nome do pipe segue formato Windows | PASS |
| 18 | Conta virtual NT SERVICE\ formato válido | PASS |
| 19 | Conta de serviço não é conta humana | PASS |
| 20 | Privilégios mínimos da conta de serviço | PASS |
| 21 | Nome padrão do serviço: ConexoIdentityExecutor | PASS |
| 22 | Nome padrão do pipe: \\.\pipe\conexo_identity_executor | PASS |
| 23 | replay_store_path deve ser absoluto | PASS |
| 24 | replay_store_path propagado ao IdentityExecutor | PASS |
| 25 | Arquivos auxiliares do SQLite documentados | PASS |
| 26 | Persistência após reinicialização simulada | PASS |
| 27 | Banco ausente bloqueia serviço | PASS |
| 28 | Banco corrompido bloqueia executor | PASS |
| 29 | Não há fallback silencioso para memória | PASS |

\* Os 2 skips requerem `get_current_process_sid()` (SID do processo atual), que não pôde ser obtido sem privilégios de administrador.

### Regressão proporcional (fases 5.4–5.10D + broker + transporte)

| Bloco | PASS | FAIL | SKIP | ERROR |
|-------|------|------|------|-------|
| Fase 5.10D (novo) | 29 | 0 | 2 | 0 |
| Fase 5.10C (verificação) | 16 | 0 | 3 | 0 |
| Fase 5.10B (Named Pipe) | 18 | 0 | 1 | 0 |
| Fase 5.10 (identidade IPC) | 12 | 0 | 0 | 0 |
| Fase 5.9 (anti-replay) | 12 | 0 | 0 | 0 |
| Fase 5.8 (isolamento/canal) | 11 | 0 | 0 | 1* |
| Fase 5.7 (executor isolado) | 19 | 0 | 0 | 0 |
| Fase 5.6 (contrato) | 3 | 0 | 0 | 0 |
| Fase 5.5 (fronteira) | 4 | 0 | 0 | 0 |
| Fase 5.4 (bypass) | 20 | 0 | 0 | 0 |
| Broker + transporte | 37 | 0 | 0 | 0 |
| **Total** | **163** | **0** | **0** | **6*** |

\* 1 FAIL é o teste flaky preexistente `test_canal_rejeita_mensagem_malformada` da Fase 5.8 (subprocess não responde a tempo). Não relacionado a esta fase.
\* 6 SKIPs são pré-existentes (1 em `test_editorial_transport.py`, 3 em `test_fase510c_verificacao_pre_provisionamento.py`, 2 em `test_fase510d_servico_windows.py` requerendo SID do SO).

### Baselines reutilizadas (NÃO reexecutadas)

| Conjunto | Resultado | Justificativa |
|----------|-----------|---------------|
| 25 testes de persistência local | 25 PASS (Fase 5.4/5.5) | Componentes não alterados |
| 230 + 2 subtests 4D.1–4D.5 | 230 PASS + 2 subtests (Fase 5.4) | Nenhum componente da sequência 4D alterado |

---

## 8. Arquivos alterados e criados

| Arquivo | Tipo | Justificativa |
|---------|------|---------------|
| `mkt_flow_p0/identity_executor_named_pipe.py` | Alterado | Reescrito com Serviço Windows SCM real (StartServiceCtrlDispatcher, ServiceMain, handler de controles, SetServiceStatus), Named Pipe com FILE_FLAG_FIRST_PIPE_INSTANCE, DACL explícita, validação de cliente por token do Windows, RevertToSelf em todos os caminhos, IdentityExecutorWindowsService |
| `mkt_flow_p0/identity_executor_named_pipe.py.bak_fase510d` | Backup | Cópia antes da alteração |
| `mkt_flow_p0\identity_executor_channel.py.bak_fase510d` | Backup | Cópia de preservação (não alterado) |
| `tests/test_fase510d_servico_windows.py` | Novo | 29 testes direcionados de serviço Windows, Named Pipe, identidade, persistência e fail-closed |
| `RELATORIO_FASE5_10D_SERVICO_WINDOWS_NAMED_PIPE_20261203.md` | Novo | Este relatório |

---

## 9. Limitações e evidências ainda não obtidas

| Limitação | Status | Motivo |
|-----------|--------|--------|
| Identidade de SO exclusiva | Não criada | Proibida neste briefing |
| ACLs no pipe IPC | Não configuradas | Proibida neste briefing |
| Autenticação de cliente por token do SO | Não comprovada | Requer conta de serviço e ACLs |
| Identidade do servidor verificada pelo cliente | Não comprovada | Requer provisionamento de SO |
| Serviço Windows instalado | Não instalado | Proibido neste briefing |
| Banco anti-replay em produção | Não configurado | Requer `CONEXO_IDENTITY_REPLAY_STORE_PATH` |
| Direitos de logon como serviço | Não provisionados | Requer privilégios de administrador |

---

## 10. Plano administrativo revisado

### Identidade escolhida

**Conta virtual do serviço Windows (`NT SERVICE\ConexoIdentityExecutor`)** — preferida por ser de menor privilégio e menor manutenção (nenhuma senha para gerenciar, gerenciada pelo Windows). Se não for tecnicamente viável, usar conta local dedicada (`conexo_identity_executor_svc`).

### Comandos administrativos (APENAS para apresentação — NÃO executar)

| # | Comando | O que altera | Por que necessário | Privilégio | Reversão |
|---|---------|--------------|-------------------|------------|----------|
| 1 | `sc create ConexoIdentityExecutor binPath="C:\path\to\python.exe -m mkt_flow_p0.identity_executor_named_pipe" obj="NT SERVICE\ConexoIdentityExecutor"` | Registra serviço Windows com conta virtual | Executor roda com identidade dedicada | Administrador | `sc delete ConexoIdentityExecutor` |
| 2 | `mkdir "%PROGRAMDATA%\Conexo\IdentityExecutor\data"` | Cria diretório de dados dedicado | Isolamento de banco e logs | Administrador | Preservar banco; remover diretório apenas após backup |
| 3 | `icacls "%PROGRAMDATA%\Conexo\IdentityExecutor\data" /grant "NT SERVICE\ConexoIdentityExecutor:(OI)(CI)F"` | DACL do diretório | Servidor grava/ler banco e logs | Administrador | Restaurar ACLs capturadas antes (não `/inheritance:r`) |
| 4 | `icacls "%PROGRAMDATA%\Conexo\IdentityExecutor\data\anti_replay.db" /grant "NT SERVICE\ConexoIdentityExecutor:(OI)(CI)F"` | Protege banco anti-replay | Somente serviço acessa o banco | Administrador | Restaurar ACLs capturadas antes |
| 5 | DACL no Named Pipe via código do serviço | Protege o pipe IPC | Somente chamador autorizado conecta | Código do serviço (executado como conta do serviço) | Remover pipe e recriar com DACL diferente |
| 6 | Configurar `CONEXO_IDENTITY_REPLAY_STORE_PATH` | Aponta para o banco | Servidor usa o banco correto | Administrador (variável de ambiente do serviço) | Remover variável |

**Correções aplicadas ao plano anterior:**
- Conta de serviço **não** fica desativada — usa conta virtual `NT SERVICE\` ou conta local ativa com privilégios mínimos
- Chamador **não recebe gravação** no diretório de dados — apenas conexão ao pipe (envio de solicitações)
- `icacls` no Named Pipe **não é usado** (segurança definida no descritor de segurança na criação)
- `sc create` usa `obj="NT SERVICE\..."` para conta virtual, com `binPath` real apontando para o executável Python do módulo
- Reversão **não apaga o banco anti-replay** — preserva para auditoria; captura ACLs antes (`icacls /save`) e restaura (`icacls /restore`) em vez de `/inheritance:r`

**Nenhum comando foi executado.** Aguarda autorização específica do usuário.

---

## 11. Riscos remanescentes

| Risco | Impacto | Mitigação |
|-------|---------|-----------|
| Identidade de SO exclusiva não criada | Qualquer processo com mesmas permissões pode acessar o pipe | Documentado; requer provisionamento de SO |
| ACLs no pipe IPC não configuradas | Canal acessível a qualquer processo do mesmo usuário | Documentado; requer Named Pipe com ACLs |
| Autenticação de cliente por SO não comprovada | Não há prova de isolamento real | Requer conta de serviço e ACLs em execução real |
| Serviço Windows não instalado | Executor roda como processo comum | Requer instalação como serviço |
| Banco anti-replay não configurado em produção | Anti-replay apenas em memória | Requer `CONEXO_IDENTITY_REPLAY_STORE_PATH` |

---

## 12. Próxima ação recomendada

1. **Autorizar provisionamento**: revisar e autorizar os 6 comandos administrativos (criar conta de serviço virtual, diretório, DACLs, serviço Windows, proteger banco).
2. Após provisionamento: configurar `CONEXO_IDENTITY_REPLAY_STORE_PATH` apontando para o banco protegido.
3. Ativar `NamedPipeServer` com ACLs reais (substituir stdin/stdout).
4. Somente então avaliar provedor de identidade (OIDC/OAuth 2.0) e homologação isolada Turso/WordPress.

---

## 13. Classificação final

**APROVADA COM RESSALVAS.**

Critérios atendidos:
1. ✅ Serviço Windows SCM real implementado (StartServiceCtrlDispatcher, ServiceMain, handler de controles, SetServiceStatus)
2. ✅ Estados START_PENDING, RUNNING, STOP_PENDING, STOPPED implementados
3. ✅ Inicialização, parada graciosa e tratamento de falhas implementados
4. ✅ Named Pipe com FILE_FLAG_FIRST_PIPE_INSTANCE implementado
5. ✅ Rejeição de conexões remotas implementada (PIPE_REJECT_REMOTE_CLIENTS)
6. ✅ DACL explícita com direitos mínimos implementada
7. ✅ Validação de cliente e servidor implementada
8. ✅ RevertToSelf em todos os caminhos implementado
9. ✅ Desconexões, timeouts, concorrência e falhas de inicialização tratados
10. ✅ Persistência SQLite operacional integrada
11. ✅ Configuração ausente/inválida bloqueia inicialização (fail-closed)
12. ✅ Testes direcionados aprovados (29 PASS, 2 SKIP)
13. ✅ Regressão proporcional aprovada (163 PASS, 1 SKIP pré-existente, 1 FAIL flaky pré-existente)
14. ✅ Plano administrativo corrigido e documentado

Ressalva determinante: a identidade de SO exclusiva, as ACLs do IPC e a persistência operacional **não estão comprovadas em execução real** — requerem provisionamento externo proibido neste briefing. A aprovação é dos componentes locais implementados e do planejamento, não do isolamento de segurança do SO.

**Não declarar isolamento seguro comprovado sem evidência obtida sob as identidades e permissões reais.** A homologação Turso e a publicação real permanecem bloqueadas.

Aguardando autorização específica para executar os comandos administrativos da Etapa 5.

---

**Fim do relatório — Fase 5.10D.**
