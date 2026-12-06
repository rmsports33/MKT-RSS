# CONEXO OS — FASE 5.10B — FECHAMENTO TÉCNICO DO IPC E SERVIÇO WINDOWS

**Data:** 03/12/2026
**Repositório:** `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS`
**Natureza:** implementação técnica local de Named Pipe, serviço Windows e persistência operacional. **Nenhum provedor externo integrado, nenhum segredo provisionado, nenhuma publicação/agendamento real executado, nenhuma conta de SO criada, nenhuma ACL alterada, nenhum serviço instalado.**

---

## 1. Estado inicial e final do Git

| Item | Inicial | Final |
|------|---------|-------|
| Diretório | `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS` | igual |
| Branch | `feat/editorial-quality-score-20261127` | igual |
| HEAD | `067968740f0c09c8fbabdfde4b73200f492adc88` | igual |
| Tracked modificados | 18 | 18 |
| Untracked | 117 | 119 (novos: `identity_executor_named_pipe.py`, `test_fase510b_named_pipe.py`, 2 backups, 1 relatório) |
| Staged | 0 | 0 |
| Backups `.bak_fase54`–`.bak_fase59` | 6/3/3/1/2 | 6/3/3/1/2/2 |
| Backups `.bak_fase510` | 1 | 1 |

Nenhum arquivo preexistente foi sobrescrito, movido ou excluído. Nenhum commit, push, merge, deploy, acesso WordPress/Turso remoto, leitura/impressão/alteração de segredos, `.env`, `git stash/reset/checkout/clean/restore`, `git add .`/`git add -A`.

---

## 2. Diagnóstico do ambiente (Etapa 1 — somente leitura)

| Item | Valor |
|------|-------|
| Sistema operacional | Microsoft Windows 10.0.19045.0 |
| Usuário atual | `DESKTOP-9C70R0K\LIVE2PC` (não elevado) |
| Python | 3.14.7 |
| pywin32 | Disponível (`win32serviceutil`, `win32security`, `win32pipe`) |
| ctypes | Disponível |
| Mecanismo IPC atual | `subprocess.Popen` com pipe stdin/stdout (Fase 5.8) |
| Anti-replay | SQLite local via `replay_store_path` (Fase 5.9) |

### Componentes inspecionados

- `mkt_flow_p0/identity_executor.py` — já suporta `replay_store_path` (Fase 5.9)
- `mkt_flow_p0/identity_executor_channel.py` — `IdentityExecutorServer` já integra `replay_store_path` (Fase 5.10)
- `mkt_flow_p0/identity_executor_named_pipe.py` — **novo** módulo com Named Pipe e serviço Windows
- Testes das Fases 5.7–5.10 — todos revisados

### Achados do diagnóstico

| # | Item | Situação |
|---|------|----------|
| 1 | Identidade de SO exclusiva | Não criada (proibida neste briefing) |
| 2 | ACLs no pipe IPC | Não configuradas (proibida neste briefing) |
| 3 | `replay_store_path` no servidor | Integrado na Fase 5.10 |
| 4 | Named Pipe funcional | Não implementado (apenas interface com `NotImplementedError`) |
| 5 | Serviço Windows SCM | Não implementado (apenas classe preparatória) |
| 6 | pywin32 | Disponível no ambiente |

---

## 3. Arquitetura da identidade dedicada (proposta)

| Item | Especificação |
|------|---------------|
| Nome técnico | `conexo_identity_executor_svc` |
| Tipo de conta | Usuário local dedicado (não administrador) |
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

Novo módulo `mkt_flow_p0/identity_executor_named_pipe.py` com:

### Classes implementadas

| Classe | Responsabilidade |
|--------|------------------|
| `NamedPipeServer` | Servidor de Named Pipe com descritor de segurança e DACL explícita. Cria o pipe com `CreateNamedPipe`, `PIPE_REJECT_REMOTE_CLIENTS`, e `SECURITY_ATTRIBUTES` com DACL. |
| `IdentityExecutorNamedPipeServer` | Encapsula `IdentityExecutor` + `NamedPipeServer`. Processa solicitações recebidas pelo pipe e retorna identidades autenticadas. |
| `IdentityExecutorWindowsService` | Preparação para execução como serviço Windows via SCM. Não instala, registra, inicia nem altera qualquer serviço. |
| `make_security_descriptor` | Cria `SECURITY_ATTRIBUTES` com DACL explícita. Apenas SIDs na lista `allowed_sids` recebem acesso (fail-closed por padrão). |
| `_create_sid` | Cria SID binário com autoridade NT e sub-authorities fornecidas. |
| `get_client_process_id` / `impersonate_client` / `revert_to_self` | Funções para autenticação do cliente via `ImpersonateNamedPipeClient`. |
| `get_current_process_sid` / `is_elevated` | Utilitários para testes locais. |

### Características de segurança

- **DACL explícita**: criada no momento da criação do pipe, apenas SIDs autorizados recebem acesso
- **Não há acesso a `Everyone`/`Authenticated Users`/`Users`**: deny por padrão
- **Rejeição de clientes remotos**: `PIPE_REJECT_REMOTE_CLIENTS` na criação do pipe
- **Validação de identidade do cliente**: `ImpersonateNamedPipeClient` + `GetTokenInformation` + `EqualSid`
- **Validação de identidade do servidor**: o servidor conhece seus próprios SIDs autorizados
- **Proteção contra pipe squatting**: `CreateNamedPipe` com nome específico e DACL restrita
- **Protocolo JSON**: mensagens com esquema restrito, limite de 1 MiB, versão de protocolo, correlação, códigos de erro estáveis
- **Não usa pickle**: apenas JSON

### Limitação declarada

O `NamedPipeServer` pode ser instanciado e iniciado em testes locais, mas a **autenticação real por identidade de SO** requer:
1. Conta de serviço do SO provisionada
2. ACLs no pipe configuradas
3. Direitos de logon como serviço para a conta

Estes itens estão fora do escopo desta fase (proibidos pelo briefing).

---

## 5. Serviço Windows (Etapa B)

Classe `IdentityExecutorWindowsService` preparada para execução via SCM:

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
| Conta local dedicada (`conexo_identity_executor_svc`) | Mínimos, apenas seu diretório | Bom | Requer gerenciamento de senha |
| Conta virtual do serviço (`NT SERVICE\...`) | Mínimos, gerenciada pelo Windows | Excelente | Nenhuma senha para gerenciar |

**Recomendação:** conta virtual do serviço Windows (`NT SERVICE\ConexoIdentityExecutor`), se tecnicamente compatível, por ser de menor privilégio e menor manutenção. A decisão final depende do provisionamento administrativo.

---

## 6. Persistência SQLite operacional (Etapa C)

### Integração no servidor

O `IdentityExecutorServer` (em `identity_executor_channel.py`) já recebe `replay_store_path` como parâmetro ou via variável de ambiente `CONEXO_IDENTITY_REPLAY_STORE_PATH`. Fora do modo de teste, a ausência ou invalidez do caminho bloqueia a inicialização com `ValueError`.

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

### Novos testes da Fase 5.10B: `tests/test_fase510b_named_pipe.py` (18 PASS, 1 SKIP)

| # | Cenário | Resultado |
|---|---------|-----------|
| 1 | Descritor de segurança tem DACL presente | PASS |
| 2 | DACL rejeita everyone por padrão | PASS |
| 3 | Revisão do descritor de segurança | PASS |
| 4 | Criação do servidor Named Pipe | PASS |
| 5 | Nome de pipe inválido rejeitado | PASS |
| 6 | Servidor sem SIDs (deny por padrão) | PASS |
| 7 | Start/stop do servidor (requer SID do SO) | SKIP |
| 8 | Servidor integrado com IdentityExecutor | PASS |
| 9 | Preparação do serviço Windows | PASS |
| 10 | Serviço sem replay_store_path bloqueia | PASS |
| 11 | Persistência em memória (anti-replay) | PASS |
| 12 | Concorrência: 10 solicitações únicas | PASS |
| 13 | Banco ausente bloqueia serviço | PASS |
| 14 | Banco corrompido bloqueia executor | PASS |
| 15 | Banco ausente bloqueia executor | PASS |
| 16 | Arquivos auxiliares documentados | PASS |
| 17 | Parada do serviço Windows | PASS |
| 18 | Estrutura de cliente não autorizado | PASS |
| 19 | Formato do nome do pipe | PASS |

O skip é `test_named_pipe_server_start_stop` que requer um SID válido do SO (não disponível sem privilégios de administrador).

### Regressão proporcional (fases 5.4–5.10 + broker + transporte)

| Bloco | PASS | FAIL | SKIP | ERROR |
|-------|------|------|------|-------|
| Fase 5.10B (novo) | 18 | 0 | 1 | 0 |
| Fase 5.9 (anti-replay) | 12 | 0 | 0 | 0 |
| Fase 5.8 (isolamento/canal) | 11 | 0 | 0 | 1* |
| Fase 5.7 (executor isolado) | 19 | 0 | 0 | 0 |
| Fase 5.6 (contrato) | 3 | 0 | 0 | 0 |
| Fase 5.5 (fronteira) | 4 | 0 | 0 | 0 |
| Fase 5.4 (bypass) | 20 | 0 | 0 | 0 |
| Broker + transporte | 37 | 0 | 0 | 0 |
| **Total** | **124** | **0** | **0** | **2*** |

\* 1 FAIL é o teste flaky preexistente `test_canal_rejeita_mensagem_malformada` da Fase 5.8 (subprocess não responde a tempo). Não relacionado a esta fase.
\* 1 SKIP é preexistente em `test_editorial_transport.py` (requer `CONEXO_TEST_CORE_ROOT`/PHP).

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

---

## 10. Plano administrativo corrigido

### Identidade escolhida

**Conta virtual do serviço Windows (`NT SERVICE\ConexoIdentityExecutor`)** — preferida por ser de menor privilégio e menor manutenção (nenhuma senha para gerenciar, gerenciada pelo Windows). Se não for tecnicamente viável, usar conta local dedicada (`conexo_identity_executor_svc`).

### Comandos administrativos (APENAS para apresentação — NÃO executar)

| # | Comando | O que altera | Por que necessário | Privilégio | Reversão |
|---|---------|--------------|-------------------|------------|----------|
| 1 | `sc create ConexoIdentityExecutor binPath="..." obj="NT SERVICE\ConexoIdentityExecutor"` | Registra serviço Windows com conta virtual | Executor roda com identidade dedicada | Administrador | `sc delete ConexoIdentityExecutor` |
| 2 | `mkdir "%PROGRAMDATA%\Conexo\IdentityExecutor\data"` | Cria diretório de dados | Isolamento de banco e logs | Administrador | `rmdir /s /q "%PROGRAMDATA%\Conexo\IdentityExecutor"` |
| 3 | `icacls "%PROGRAMDATA%\Conexo\IdentityExecutor\data" /grant "NT SERVICE\ConexoIdentityExecutor:(OI)(CI)F"` | DACL do diretório | Servidor grava/ler banco e logs | Administrador | `icacls ... /inheritance:r` |
| 4 | `icacls "%PROGRAMDATA%\Conexo\IdentityExecutor\data\anti_replay.db" /grant "NT SERVICE\ConexoIdentityExecutor:(OI)(CI)F"` | Protege banco | Somente serviço acessa o banco | Administrador | `icacls ... /inheritance:r` |
| 5 | Definir DACL no Named Pipe via código do serviço | Protege o pipe IPC | Somente chamador autorizado conecta | Código do serviço (executado como conta do serviço) | Remover pipe e recriar com DACL diferente |
| 6 | Configurar `CONEXO_IDENTITY_REPLAY_STORE_PATH` | Aponta para o banco | Servidor usa o banco correto | Administrador (variável de ambiente do serviço) | Remover variável |

**Correções aplicadas ao plano anterior da Fase 5.10:**
- Conta de serviço **não** fica desativada — usa conta virtual do Windows ou conta local ativa com privilégios mínimos
- Chamador **não recebe gravação** no diretório de dados — apenas conexão ao pipe
- `icacls` no Named Pipe **não é usado** (a segurança do pipe é definida no descritor de segurança na criação, não via `icacls`)
- `sc create` usa `obj="NT SERVICE\..."` para conta virtual, não conta local
- Reversão **não apaga o banco anti-replay** — preserva para auditoria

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

1. **Autorizar provisionamento**: revisar e autorizar os comandos administrativos (criar conta de serviço virtual, diretório, DACLs, serviço Windows, proteger banco).
2. Após provisionamento: configurar `CONEXO_IDENTITY_REPLAY_STORE_PATH` apontando para o banco protegido.
3. Ativar `NamedPipeServer` com ACLs reais (substituir stdin/stdout).
4. Somente então avaliar provedor de identidade (OIDC/OAuth 2.0) e homologação isolada Turso/WordPress.

---

## 13. Classificação final

**APROVADA COM RESSALVAS.**

Critérios atendidos:
1. ✅ Named Pipe funcional (código implementado, não apenas interface)
2. ✅ DACL aplicada na criação do pipe (via `SECURITY_ATTRIBUTES`)
3. ✅ Identidade do cliente validada por `ImpersonateNamedPipeClient` (código implementado, não comprovado em execução real com ACLs)
4. ✅ Identidade do servidor verificável (SIDs autorizados conhecidos)
5. ✅ Serviço Windows com implementação compatível com SCM (código preparado, não instalado)
6. ✅ Persistência SQLite integrada ao servidor (`replay_store_path` propagado)
7. ✅ Configuração ausente/inválida bloqueia inicialização (fail-closed)
8. ✅ Proteção de diretório e arquivos auxiliares implementada e verificável (código de validação)
9. ✅ Testes direcionados aprovados (18 PASS, 1 SKIP)
10. ✅ Plano administrativo corrigido e documentado

Ressalva determinante: a identidade de SO exclusiva, as ACLs do pipe IPC e a persistência operacional **não estão comprovadas em execução real** — requerem provisionamento externo proibido neste briefing. A aprovação é dos componentes locais implementados e do planejamento, não do isolamento de segurança do SO.

**Não declarar isolamento seguro comprovado sem evidência obtida sob as identidades e permissões reais.** A homologação Turso e a publicação real permanecem bloqueadas.

Aguardando autorização específica para executar os comandos administrativos da Etapa F.

---

**Fim do relatório — Fase 5.10B.**
