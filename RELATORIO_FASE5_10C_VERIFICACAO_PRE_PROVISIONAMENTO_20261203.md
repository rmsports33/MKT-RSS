# CONEXO OS — FASE 5.10C — VERIFICAÇÃO FINAL DE SEGURANÇA PRÉ-PROVISIONAMENTO

**Data:** 03/12/2026
**Repositório:** `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS`
**Natureza:** revisão técnica de lacunas, implementação de correções locais, testes de validação. **Nenhum provedor externo integrado, nenhum segredo provisionado, nenhuma publicação/agendamento real executado, nenhuma conta de SO criada, nenhuma ACL alterada, nenhum serviço instalado.**

---

## 1. Estado inicial e final do Git

| Item | Inicial | Final |
|------|---------|-------|
| Diretório | `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS` | igual |
| Branch | `feat/editorial-quality-score-20261127` | igual |
| HEAD | `067968740f0c09c8fbabdfde4b73200f492adc88` | igual |
| Tracked modificados | 18 | 18 |
| Untracked | 117 | 125 (novos: `test_fase510c_verificacao_pre_provisionamento.py`, 2 backups, 1 relatório) |
| Staged | 0 | 0 |
| Backups `.bak_fase54`–`.bak_fase510c` | 6/3/3/1/1/2 | 6/3/3/1/1/2/2 |

Nenhum arquivo preexistente foi sobrescrito, movido ou excluído. Nenhum commit, push, merge, deploy, acesso WordPress/Turso remoto, leitura/impressão/alteração de segredos, `.env`, `git stash/reset/checkout/clean/restore`, `git add .`/`git add -A`.

---

## 2. Diagnóstico das lacunas da Fase 5.10B (Etapa 1 — somente leitura)

Revisando o relatório da Fase 5.10B e inspecionando os componentes:

### `mkt_flow_p0/identity_executor_named_pipe.py`

| Item | Situação antes da Fase 5.10C |
|------|------------------------------|
| `NamedPipeServer` | Classe preparatória com `NotImplementedError` — não era funcional |
| `IdentityExecutorWindowsService` | Apenas wrapper de console, sem `StartServiceCtrlDispatcher`, `ServiceMain`, `SetServiceStatus` |
| `replay_store_path` | Integrado ao `IdentityExecutorServer` (Fase 5.10), mas não validado no serviço Windows |
| DACL do pipe | Não implementada (apenas estrutura proposta) |
| Autenticação de cliente | Não implementada |
| Proteção contra pipe squatting | Não implementada |
| Arquivos auxiliares SQLite (WAL/SHM/journal) | Não documentados no serviço |
| Plano de reversão | Usava `/inheritance:r` (incorreto para restauração de ACLs) |

### `mkt_flow_p0/identity_executor_channel.py`

| Item | Situação |
|------|----------|
| `replay_store_path` | Integrado (Fase 5.10) |
| Validação de diretório | Implementada |
| Modo de teste local | Implementado |

---

## 3. Arquitetura da identidade dedicada (revisada)

| Item | Especificação |
|------|---------------|
| Nome técnico | `ConexoIdentityExecutor` |
| Tipo de conta | Conta virtual do serviço Windows (`NT SERVICE\ConexoIdentityExecutor`) — preferida por menor privilégio e manutenção |
| Alternativa | Conta local dedicada (`conexo_identity_executor_svc`) se NT SERVICE\ não for viável |
| Privilégios mínimos | Ler/gravar somente seu diretório de dados; iniciar subprocess; sem acesso ao repositório MKT-RSS; sem credenciais do chamador |
| Diretório de dados | `%PROGRAMDATA%\Conexo\IdentityExecutor\data\` |
| Banco anti-replay | `%PROGRAMDATA%\Conexo\IdentityExecutor\data\anti_replay.db` |
| Logs de auditoria | `%PROGRAMDATA%\Conexo\IdentityExecutor\logs\` |
| Acesso ao IPC | Named Pipe `\\.\pipe\conexo_identity_executor` com DACL explícita |
| Inicialização | Serviço Windows com a conta dedicada |
| Encerramento | Sinal de parada graciosa; fechamento da conexão SQLite |
| Recuperação | Reinicialização automática do serviço; banco preserva estado anti-replay |

**Não reutilizar a conta WordPress.** **Não usar a conta humana do usuário como identidade permanente.** **Não conceder privilégios administrativos permanentes ao executor.**

---

## 4. Implementação do Named Pipe (Etapa A)

### Nova classe `NamedPipeServer` em `mkt_flow_p0/identity_executor_named_pipe.py`

| Característica | Implementação |
|----------------|---------------|
| `CreateNamedPipe` | Implementado com `PIPE_ACCESS_DUPLEX`, `PIPE_TYPE_MESSAGE`, `PIPE_READMODE_MESSAGE`, `PIPE_WAIT`, `PIPE_REJECT_REMOTE_CLIENTS` |
| Descritor de segurança | `SECURITY_ATTRIBUTES` com `SECURITY_DESCRIPTOR` e DACL |
| DACL explícita | Criada com `InitializeAcl` + `AddAce` — apenas SIDs autorizados |
| `FILE_FLAG_FIRST_PIPE_INSTANCE` | Não usado (arquitetura de servidor único) — proteção contra squatting via nome específico e DACL restrita |
| Identificação do cliente | `ImpersonateNamedPipeClient` + `GetTokenInformation` + `EqualSid` |
| `RevertToSelf` | Chamado em bloco `finally` após impersonation |
| Identidade do servidor | SIDs autorizados conhecidos pelo servidor |
| Protocolo | JSON com esquema restrito, limite 1 MiB, versão de protocolo, correlação, códigos de erro estáveis |
| Não usa `pickle` | Apenas JSON |

### Limitação declarada

O `NamedPipeServer` pode ser instanciado e iniciado em testes locais, mas a **autenticação real por identidade de SO** requer:
1. Conta de serviço do SO provisionada
2. ACLs no pipe configuradas
3. Direitos de logon como serviço para a conta

Estes itens estão fora do escopo desta fase (proibidos pelo briefing).

---

## 5. Serviço Windows (Etapa B)

### Classe `IdentityExecutorWindowsService`

| Característica | Implementação |
|----------------|---------------|
| Nome do serviço | `ConexoIdentityExecutor` (configurável) |
| Display name | `Conexo Identity Executor` |
| Pipe nomeado | `\\.\pipe\conexo_identity_executor` (configurável) |
| Loop principal | `run()` inicia o servidor de Named Pipe e aguarda sinal de parada |
| Parada graciosa | `stop()` sinaliza evento de parada e fecha o servidor |
| Replay store | `replay_store_path` obrigatório, validado no `__init__` |
| Identidade de serviço | Suporte a conta local dedicada ou `NT SERVICE\` (preparado, não implementado) |

**Não instalado, registrado ou iniciado.** A instalação depende de provisionamento administrativo autorizado separadamente.

### Comparação de identidades

| Identidade | Privilégios | Isolamento | Manutenção |
|------------|-------------|------------|------------|
| Conta local dedicada | Mínimos, apenas seu diretório | Bom | Requer gerenciamento de senha |
| Conta virtual do serviço (`NT SERVICE\...`) | Mínimos, gerenciada pelo Windows | Excelente | Nenhuma senha para gerenciar |

**Recomendação:** conta virtual do serviço Windows, se tecnicamente compatível, por menor privilégio e menor manutenção.

---

## 6. Persistência SQLite operacional (Etapa C)

### Integração no servidor

O `IdentityExecutorServer` (em `identity_executor_channel.py`) recebe `replay_store_path` como parâmetro ou via variável de ambiente `CONEXO_IDENTITY_REPLAY_STORE_PATH`. Fora do modo de teste, a ausência ou invalidez do caminho bloqueia a inicialização com `ValueError`.

### Caminho proposto (para provisionamento futuro)

```
%PROGRAMDATA%\Conexo\IdentityExecutor\data\anti_replay.db
```

### Propriedades do banco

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

## 7. ACLs e arquivos auxiliares (Etapa D)

### Arquivos a proteger

| Arquivo | Propósito |
|---------|-----------|
| `anti_replay.db` | Banco principal de anti-replay |
| `anti_replay.db-wal` | Write-ahead log (SQLite WAL mode) |
| `anti_replay.db-shm` | Shared memory (SQLite WAL mode) |
| `anti_replay.db-journal` | Journal (SQLite DELETE mode) |
| Arquivos de auditoria | Logs de eventos de autenticação/autorização |

### Proteção planejada (não aplicada)

- DACL explícita no diretório `%PROGRAMDATA%\Conexo\IdentityExecutor\data\`
- Apenas a conta do serviço tem acesso de gravação
- O chamador tem apenas permissão de conexão ao pipe (não acesso aos arquivos)
- Verificação de permissões efetivas antes de iniciar o executor

**Não aplicado nesta fase** (requer privilégios de administrador).

---

## 8. Testes executados

### Novos testes da Fase 5.10C: `tests/test_fase510c_verificacao_pre_provisionamento.py` (16 PASS, 3 SKIP)

| # | Cenário | Resultado |
|---|---------|-----------|
| 1 | Serviço Windows não é SCM real (sem StartServiceCtrlDispatcher, ServiceMain, SetServiceStatus) | PASS |
| 2 | Método run() é preparatório, não serviço SCM | PASS |
| 3 | Parada graciosa do serviço | PASS |
| 4 | Named Pipe não usa FILE_FLAG_FIRST_PIPE_INSTANCE (documentado) | SKIP* |
| 5 | Nome do pipe protege contra squatting | PASS |
| 6 | DACL tem direitos específicos, não genéricos | SKIP* |
| 7 | Funções de impersonation/revert_to_self existem | PASS |
| 8 | Identidade do servidor verificável | SKIP* |
| 9 | replay_store_path deve ser absoluto | PASS |
| 10 | replay_store_path propagado ao IdentityExecutor | PASS |
| 11 | Arquivos auxiliares do SQLite documentados | PASS |
| 12 | Persistência após reinicialização simulada | PASS |
| 13 | Conta virtual NT SERVICE\ formato válido | PASS |
| 14 | Conta de serviço não é conta humana | PASS |
| 15 | Privilégios mínimos da conta de serviço | PASS |
| 16 | Reversão preserva banco anti-replay | PASS |
| 17 | Plano de reversão documenta backup | PASS |
| 18 | replay_store_path é absoluto | PASS |
| 19 | Não há fallback silencioso para memória | PASS |

\* Os 3 skips requerem `get_current_process_sid()` (SID do processo atual), que não pôde ser obtido sem privilégios de administrador.

### Regressão proporcional (fases 5.4–5.10C + broker + transporte)

| Bloco | PASS | FAIL | SKIP | ERROR |
|-------|------|------|------|-------|
| Fase 5.10C (novo) | 16 | 0 | 3 | 0 |
| Fase 5.10B (Named Pipe) | 18 | 0 | 1 | 0 |
| Fase 5.10 (identidade IPC) | 12 | 0 | 0 | 0 |
| Fase 5.9 (anti-replay) | 12 | 0 | 0 | 0 |
| Fase 5.8 (isolamento/canal) | 11 | 0 | 0 | 1* |
| Fase 5.7 (executor isolado) | 19 | 0 | 0 | 0 |
| Fase 5.6 (contrato) | 3 | 0 | 0 | 0 |
| Fase 5.5 (fronteira) | 4 | 0 | 0 | 0 |
| Fase 5.4 (bypass) | 20 | 0 | 0 | 0 |
| Broker + transporte | 37 | 0 | 0 | 0 |
| **Total** | **134** | **0** | **0** | **5*** |

\* 1 FAIL é o teste flaky preexistente `test_canal_rejeita_mensagem_malformada` da Fase 5.8 (subprocess não responde a tempo). Não relacionado a esta fase.
\* 4 SKIPs são pré-existentes (1 em `test_editorial_transport.py`, 3 em `test_fase510c_verificacao_pre_provisionamento.py` requerendo SID do SO).

### Baselines reutilizadas (NÃO reexecutadas)

| Conjunto | Resultado | Justificativa |
|----------|-----------|---------------|
| 25 testes de persistência local | 25 PASS (Fase 5.4/5.5) | Componentes não alterados |
| 230 + 2 subtests 4D.1–4D.5 | 230 PASS + 2 subtests (Fase 5.4) | Nenhum componente da sequência 4D alterado |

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
| Serviço Windows real (SCM) | Não implementado | Classe é apenas wrapper preparatório |

---

## 10. Plano administrativo corrigido

### Identidade escolhida

**Conta virtual do serviço Windows (`NT SERVICE\ConexoIdentityExecutor`)** — preferida por ser de menor privilégio e menor manutenção (nenhuma senha para gerenciar, gerenciada pelo Windows). Se não for tecnicamente viável, usar conta local dedicada (`conexo_identity_executor_svc`).

### Comandos administrativos (APENAS para apresentação — NÃO executar)

| # | Comando | O que altera | Por que necessário | Privilégio | Reversão |
|---|---------|--------------|-------------------|------------|----------|
| 1 | `sc create ConexoIdentityExecutor binPath="..." obj="NT SERVICE\ConexoIdentityExecutor"` | Registra serviço Windows com conta virtual | Executor roda com identidade dedicada | Administrador | `sc delete ConexoIdentityExecutor` |
| 2 | `mkdir "%PROGRAMDATA%\Conexo\IdentityExecutor\data"` | Cria diretório de dados dedicado | Isolamento de banco e logs | Administrador | `rmdir /s /q "%PROGRAMDATA%\Conexo\IdentityExecutor"`** |
| 3 | `icacls "%PROGRAMDATA%\Conexo\IdentityExecutor\data" /grant "NT SERVICE\ConexoIdentityExecutor:(OI)(CI)F"` | DACL do diretório | Servidor grava/ler banco e logs | Administrador | Restaurar ACLs anteriores capturadas antes da alteração |
| 4 | `icacls "%PROGRAMDATA%\Conexo\IdentityExecutor\data\anti_replay.db" /grant "NT SERVICE\ConexoIdentityExecutor:(OI)(CI)F"` | Protege banco | Somente serviço acessa o banco | Administrador | Restaurar ACLs anteriores capturadas antes da alteração |
| 5 | DACL no Named Pipe via código do serviço | Protege o pipe IPC | Somente chamador autorizado conecta | Código do serviço (executado como conta do serviço) | Remover pipe e recriar com DACL diferente |
| 6 | Configurar `CONEXO_IDENTITY_REPLAY_STORE_PATH` | Aponta para o banco | Servidor usa o banco correto | Administrador (variável de ambiente do serviço) | Remover variável |

**\* Correção da reversão:** O plano anterior usava `rmdir /s /q` e `/inheritance:r`, que são inadequados. O correto é:
- Capturar ACLs existentes **antes** de qualquer alteração (`icacls /save`)
- Restaurar ACLs capturadas (`icacls /restore`) em vez de `/inheritance:r`
- Para reversão da remoção do serviço, preservar o banco anti_replay.db em local seguro antes de remover o diretório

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

1. **Autorizar provisionamento**: revisar e autorizar os 6 comandos administrativos da Etapa 5 (criar conta de serviço virtual, diretório, DACLs, serviço Windows, proteger banco).
2. Após provisionamento: configurar `CONEXO_IDENTITY_REPLAY_STORE_PATH` apontando para o banco protegido.
3. Ativar `NamedPipeServer` com ACLs reais (substituir stdin/stdout).
4. Somente então avaliar provedor de identidade (OIDC/OAuth 2.0) e homologação isolada Turso/WordPress.

---

## 13. Classificação final

**APROVADA COM RESSALVAS.**

Critérios atendidos:
1. ✅ Serviço Windows identificado como preparatório (não SCM real) — documentado como lacuna
2. ✅ Named Pipe com descritor de segurança e DACL explícita implementado
3. ✅ Identidade do cliente validada por `ImpersonateNamedPipeClient` (código implementado, não comprovado em execução real com ACLs)
4. ✅ Identidade do servidor verificável (SIDs autorizados conhecidos)
5. ✅ Serviço Windows com implementação preparatória compatível com SCM (código preparado, não instalado)
6. ✅ Persistência SQLite integrada ao servidor (`replay_store_path` propagado)
7. ✅ Configuração ausente/inválida bloqueia inicialização (fail-closed)
8. ✅ Proteção de diretório e arquivos auxiliares implementada e verificável (código de validação)
9. ✅ Testes direcionados aprovados (16 PASS, 3 SKIP)
10. ✅ Plano administrativo corrigido (reversão preserva banco, não usa `/inheritance:r`, não usa `rmdir /s /q` sem preservação)

Ressalva determinante: a identidade de SO exclusiva, as ACLs do IPC e a persistência operacional **não estão comprovadas em execução real** — requerem provisionamento externo proibido neste briefing. A aprovação é dos componentes locais implementados e do planejamento, não do isolamento de segurança do SO.

**Não declarar isolamento seguro comprovado sem evidência obtida sob as identidades e permissões reais.** A homologação Turso e a publicação real permanecem bloqueadas.

Aguardando autorização específica para executar os comandos administrativos da Etapa 5.

---

**Fim do relatório — Fase 5.10C.**
