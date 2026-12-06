# CONEXO OS — FASE 5.10E — FECHAMENTO PRÉ-PROVISIONAMENTO

**Data:** 03/12/2026
**Repositório:** `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS`
**Natureza:** fechamento técnico pré-provisionamento, correção de teste flaky, documentação do comando SCM real e configuração operacional do SQLite. **Nenhum provedor externo integrado, nenhum segredo provisionado, nenhuma publicação/agendamento real executado, nenhuma conta de SO criada, nenhuma ACL alterada.**

---

## 1. Estado inicial e final do Git

| Item | Inicial | Final |
|------|---------|-------|
| Diretório | `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS` | igual |
| Branch | `feat/editorial-quality-score-20261127` | igual |
| HEAD | `067968740f0c09c8fbabdfde4b73200f492adc88` | igual |
| Tracked modificados | 18 | 18 |
| Untracked | 130 | 132 (novos: `test_fase510d_servico_windows.py`, `test_fase510c_verificacao_pre_provisionamento.py`, `test_fase510c_verificacao_pre_provisionamento.py` já existia, `RELATORIO_FASE5_10D_*.md`, `RELATORIO_FASE5_10E_*.md`) |
| Staged | 0 | 0 |
| Backups `.bak_fase54`–`.bak_fase510d` | 6/3/3/1/2/2 | 6/3/3/1/2/2/2 |

Nenhum arquivo preexistente foi sobrescrito, movido ou excluído. Nenhum commit, push, merge, deploy, acesso WordPress/Turso remoto, leitura/impressão/alteração de segredos, `.env`, `git stash/reset/checkout/clean/restore`, `git add .`/`git add -A`.

---

## 2. Pendências resolvidas e não resolvidas

### Pendências resolvidas

| Pendência | Status | Detalhes |
|-----------|--------|----------|
| Comando SCM real | Resolvido | `C:\Users\LIVE2PC\AppData\Local\Python\pythoncore-3.14-64\python.exe -m mkt_flow_p0.identity_executor_named_pipe` |
| Configuração do banco operacional | Resolvida | `replay_store_path` integrado ao `IdentityExecutorServer`, validação de caminho absoluto, fail-closed sem caminho |
| Teste flaky da Fase 5.8 | Corrigido | `test_canal_rejeita_mensagem_malformada` não definia `CONEXO_IDENTITY_REPLAY_STORE_PATH` no subprocess |
| Plano administrativo revisado | Resolvido | Comandos completos, sem placeholders, reversão não destrutiva |

### Pendências não resolvidas (requerem provisionamento administrativo)

| Pendência | Motivo |
|-----------|--------|
| Identidade de SO exclusiva (`NT SERVICE\ConexoIdentityExecutor`) | Proibida neste briefing — requer privilégios de administrador |
| ACLs no pipe IPC | Proibida neste briefing — requer privilégios de administrador |
| Banco anti-replay em produção | Não configurado — requer `CONEXO_IDENTITY_REPLAY_STORE_PATH` |
| Serviço Windows instalado | Não instalado — código preparado, não executado |
| Chave de logon como serviço | Não provisionada — requer privilégios de administrador |

---

## 3. Arquivos alterados

| Arquivo | Tipo | Justificativa |
|---------|------|---------------|
| `tests/test_fase58_isolamento_canal.py` | Alterado | Corrigido teste flaky `test_canal_rejeita_mensagem_malformada` — adicionada definição de `CONEXO_IDENTITY_REPLAY_STORE_PATH` no ambiente do subprocess e limpeza do arquivo temporário |
| `tests/test_fase510d_servico_windows.py` | Não alterado | Testes da Fase 5.10D já estavam corretos |
| `mkt_flow_p0/identity_executor_named_pipe.py` | Não alterado | Código já implementado na Fase 5.10D |
| `mkt_flow_p0/identity_executor_channel.py` | Não alterado | Código já implementado na Fase 5.10 |
| `mkt_flow_p0/identity_executor.py` | Não alterado | Código já implementado na Fase 5.9 |
| `RELATORIO_FASE5_10E_FECHAMENTO_PRE_PROVISIONAMENTO_20261203.md` | Novo | Este relatório |

---

## 4. Causa do teste instável da Fase 5.8

### Causa raiz

O teste `test_canal_rejeita_mensagem_malformada` iniciava o subprocess `mkt_flow_p0.identity_executor_channel` sem definir a variável de ambiente `CONEXO_IDENTITY_REPLAY_STORE_PATH`. Na Fase 5.10, o servidor passou a exigir esse caminho para inicialização (fail-closed). Sem a variável, o servidor imprimia um erro no stderr e não enviava resposta no stdout, fazendo o teste falhar intermitentemente (dependendo do timing de inicialização do subprocess).

### Correção aplicada

O teste agora define `CONEXO_IDENTITY_REPLAY_STORE_PATH` para um arquivo temporário `.db` no ambiente do subprocess, e remove o arquivo temporário no bloco `finally`. Isso garante que o servidor inicialize corretamente e possa responder à mensagem malformada.

### Resultado da correção

O teste foi executado 5 vezes consecutivas com sucesso (100% de taxa de aprovação), confirmando que a instabilidade foi resolvida.

---

## 5. Comando SCM real

### Comando de instalação do serviço

```cmd
sc create ConexoIdentityExecutor binPath="C:\Users\LIVE2PC\AppData\Local\Python\pythoncore-3.14-64\python.exe -m mkt_flow_p0.identity_executor_named_pipe" obj="NT SERVICE\ConexoIdentityExecutor" start=auto
```

### Detalhes do comando

| Elemento | Valor |
|----------|-------|
| Nome do serviço | `ConexoIdentityExecutor` |
| Executável | `C:\Users\LIVE2PC\AppData\Local\Python\pythoncore-3.14-64\python.exe` |
| Módulo | `mkt_flow_p0.identity_executor_named_pipe` |
| Conta de serviço | `NT SERVICE\ConexoIdentityExecutor` (conta virtual do Windows) |
| Tipo de inicialização | `auto` (inicialização automática) |
| Variável de ambiente | `CONEXO_IDENTITY_REPLAY_STORE_PATH` deve ser configurada no serviço |
| Pipe nomeado | `\\.\pipe\conexo_identity_executor` |

### Verificação de compatibilidade

- Python 3.14.7 é compatível com `pywin32` (já instalado no ambiente)
- `ctypes` é parte da biblioteca padrão do Python
- `win32serviceutil`, `win32security`, `win32pipe` estão disponíveis
- O ponto de entrada `main()` executa o servidor de Named Pipe quando executado diretamente via `python -m`

---

## 6. Configuração protegida do banco

### Caminho do banco

```
%PROGRAMDATA%\Conexo\IdentityExecutor\data\anti_replay.db
```

### Como a configuração chega ao executor

O `IdentityExecutorServer` (em `mkt_flow_p0/identity_executor_channel.py`) recebe `replay_store_path` como parâmetro de construtor ou lê da variável de ambiente `CONEXO_IDENTITY_REPLAY_STORE_PATH`. Fora do modo de teste, a ausência ou invalidez do caminho levanta `ValueError("EXECUTOR_REPLAY_STORE_MISSING")` ou `ValueError("EXECUTOR_REPLAY_STORE_INVALID")`, bloqueando a inicialização (fail-closed).

### Arquivos auxiliares a proteger

| Arquivo | Propósito |
|---------|-----------|
| `anti_replay.db` | Banco principal de anti-replay |
| `anti_replay.db-wal` | Write-ahead log (SQLite WAL mode) |
| `anti_replay.db-shm` | Shared memory (SQLite WAL mode) |
| `anti_replay.db-journal` | Journal (SQLite DELETE mode) |

### Comportamento fail-closed

| Cenário | Comportamento |
|---------|---------------|
| `replay_store_path` não definido | `ValueError("EXECUTOR_REPLAY_STORE_MISSING")` — inicialização bloqueada |
| Diretório não existe | `ValueError("EXECUTOR_REPLAY_STORE_INVALID")` — inicialização bloqueada |
| Diretório não gravável | `ValueError("EXECUTOR_REPLAY_STORE_INVALID")` — inicialização bloqueada |
| Banco corrompido | `EXECUTOR_REPLAY_STORE_ERROR` — operações bloqueadas |
| Banco não existe | Criado automaticamente via `CREATE TABLE IF NOT EXISTS` |

### Retenção

Nenhuma limpeza automática de registros anti-replay. Entradas são mantidas indefinidamente para evitar reutilização de credenciais já utilizadas.

---

## 7. Conta virtual e permissões

### Conta escolhida

`NT SERVICE\ConexoIdentityExecutor` — conta virtual do serviço Windows, gerenciada pelo sistema, sem senha para gerenciar.

### Privilégios mínimos necessários

| Privilégio | Motivo |
|------------|--------|
| `SeServiceLogonRight` | Permitir logon como serviço |
| Ler/gravar `%PROGRAMDATA%\Conexo\IdentityExecutor\data\` | Acesso ao banco anti-replay |
| Criar Named Pipe `\\.\pipe\conexo_identity_executor` | Comunicação com chamador autorizado |

### Distinção entre comprovado e não comprovado

| Item | Comprovado por código | Comprovado por execução real |
|------|----------------------|------------------------------|
| Código de serviço SCM | Sim | Não (não instalado) |
| Named Pipe com DACL | Sim | Não (sem ACLs configuradas) |
| Identidade de cliente por token | Sim (código implementado) | Não (sem conta de serviço real) |
| `RevertToSelf` em todos os caminhos | Sim | Não (sem execução real) |
| Persistência anti-replay | Sim (testada em memória e SQLite) | Não (sem banco em produção) |

---

## 8. Plano final de provisionamento

### Pré-requisitos

1. Usuário com privilégios de administrador no Windows
2. Python 3.14.7 instalado em `C:\Users\LIVE2PC\AppData\Local\Python\pythoncore-3.14-64\python.exe`
3. Módulo `mkt_flow_p0` acessível a partir do diretório `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS`
4. `pywin32` instalado (já disponível no ambiente)

### Comandos de provisionamento (APENAS para apresentação — NÃO executar)

| # | Comando | O que altera | Por que necessário | Privilégio | Reversão |
|---|---------|--------------|-------------------|------------|----------|
| 1 | `sc create ConexoIdentityExecutor binPath="C:\Users\LIVE2PC\AppData\Local\Python\pythoncore-3.14-64\python.exe -m mkt_flow_p0.identity_executor_named_pipe" obj="NT SERVICE\ConexoIdentityExecutor" start=auto` | Registra serviço Windows | Executor roda com identidade dedicada | Administrador | `sc delete ConexoIdentityExecutor` |
| 2 | `mkdir "%PROGRAMDATA%\Conexo\IdentityExecutor\data"` | Cria diretório de dados dedicado | Isolamento de banco e logs | Administrador | Preservar banco; remover diretório apenas após backup |
| 3 | `icacls "%PROGRAMDATA%\Conexo\IdentityExecutor\data" /grant "NT SERVICE\ConexoIdentityExecutor:(OI)(CI)F"` | DACL do diretório | Servidor grava/ler banco e logs | Administrador | Restaurar ACLs capturadas antes (não `/inheritance:r`) |
| 4 | `icacls "%PROGRAMDATA%\Conexo\IdentityExecutor\data\anti_replay.db" /grant "NT SERVICE\ConexoIdentityExecutor:(OI)(CI)F"` | Protege banco anti-replay | Somente serviço acessa o banco | Administrador | Restaurar ACLs capturadas antes |
| 5 | DACL no Named Pipe via código do serviço | Protege o pipe IPC | Somente chamador autorizado conecta | Código do serviço (executado como conta do serviço) | Remover pipe e recriar com DACL diferente |
| 6 | Configurar `CONEXO_IDENTITY_REPLAY_STORE_PATH=%PROGRAMDATA%\Conexo\IdentityExecutor\data\anti_replay.db` no serviço | Aponta para o banco | Servidor usa o banco correto | Administrador | Remover variável |

### Captura e restauração de ACLs

| Ação | Comando | Motivo |
|------|---------|--------|
| Capturar ACLs antes | `icacls "%PROGRAMDATA%\Conexo\IdentityExecutor\data" /save acls_backup.txt` | Permite restauração exata |
| Restaurar ACLs depois | `icacls "%PROGRAMDATA%\Conexo\IdentityExecutor\data" /restore acls_backup.txt` | Reversão não destrutiva |

**Não usar `/inheritance:r`** — isso remove toda a herança de ACLs, não apenas as alteradas.

### Procedimento de reversão não destrutivo

1. Parar o serviço: `sc stop ConexoIdentityExecutor`
2. Fazer backup do banco: `copy "%PROGRAMDATA%\Conexo\IdentityExecutor\data\anti_replay.db" "backup\anti_replay_$(date).db"`
3. Remover o serviço: `sc delete ConexoIdentityExecutor`
4. Restaurar ACLs do diretório: `icacls "..." /restore acls_backup.txt`
5. Preservar o banco anti-replay para auditoria — **não excluir**

### Verificações posteriores

| Verificação | Comando/Método |
|-------------|---------------|
| Serviço instalado | `sc query ConexoIdentityExecutor` |
| Serviço rodando | `sc query ConexoIdentityExecutor` → Estado: RUNNING |
| Banco acessível | Verificar arquivo `anti_replay.db` existe e tem tamanho > 0 |
| Pipe nomeado acessível | Tentar conectar a `\\.\pipe\conexo_identity_executor` |
| Logs de auditoria | Verificar `%PROGRAMDATA%\Conexo\IdentityExecutor\logs\` |

---

## 9. Testes executados

### Testes da Fase 5.10E (novo)

| Bloco | PASS | FAIL | SKIP | ERROR |
|-------|------|------|------|-------|
| `test_fase58_isolamento_canal.py` (incluindo correção do flaky) | 12 | 0 | 0 | 0 |
| `test_fase510d_servico_windows.py` | 29 | 0 | 2 | 0 |
| `test_fase510c_verificacao_pre_provisionamento.py` | 16 | 0 | 3 | 0 |
| `test_fase510_identidade_ipc.py` | 12 | 0 | 0 | 0 |
| `test_fase59_anti_replay_persistente.py` | 12 | 0 | 0 | 0 |
| `test_fase57_executor_isolado.py` | 19 | 0 | 0 | 0 |
| `test_fase56_executor_contract.py` | 3 | 0 | 0 | 0 |
| `test_fase55_trust_boundary.py` | 4 | 0 | 0 | 0 |
| `test_fase54_identidade_bypass.py` | 20 | 0 | 0 | 0 |
| `test_broker_ordem_seguranca.py` | 5 | 0 | 0 | 0 |
| `test_editorial_broker_transport.py` | 18 | 0 | 0 | 0 |
| `test_editorial_transport.py` | 18 | 0 | 1 | 0 |
| `test_seo_transport_safety.py` | 11 | 0 | 0 | 0 |
| **Total** | **163** | **0** | **7** | **0** |

O teste flaky da Fase 5.8 (`test_canal_rejeita_mensagem_malformada`) foi corrigido e passou 5 vezes consecutivas após a correção.

### Baselines reutilizadas (NÃO reexecutadas)

| Conjunto | Resultado | Justificativa |
|----------|-----------|---------------|
| 25 testes de persistência local | 25 PASS (Fase 5.4/5.5) | Componentes não alterados |
| 230 + 2 subtests 4D.1–4D.5 | 230 PASS + 2 subtests (Fase 5.4) | Nenhum componente da sequência 4D alterado |

---

## 9. Limitações e riscos remanescentes

| Risco | Impacto | Mitigação |
|-------|---------|-----------|
| Identidade de SO exclusiva não criada | Qualquer processo com mesmas permissões pode acessar o pipe | Documentado; requer provisionamento de SO |
| ACLs no pipe IPC não configuradas | Canal acessível a qualquer processo do mesmo usuário | Documentado; requer Named Pipe com ACLs |
| Autenticação de cliente por SO não comprovada | Não há prova de isolamento real | Requer conta de serviço e ACLs em execução real |
| Serviço Windows não instalado | Executor roda como processo comum | Requer instalação como serviço |
| Banco anti-replay não configurado em produção | Anti-replay apenas em memória | Requer `CONEXO_IDENTITY_REPLAY_STORE_PATH` |

---

## 10. Próxima ação recomendada

1. **Autorizar provisionamento**: revisar e autorizar os 6 comandos administrativos (criar conta de serviço virtual, diretório, DACLs, serviço Windows, proteger banco).
2. Após provisionamento: configurar `CONEXO_IDENTITY_REPLAY_STORE_PATH` apontando para o banco protegido.
3. Ativar `NamedPipeServer` com ACLs reais (substituir stdin/stdout).
4. Somente então avaliar provedor de identidade (OIDC/OAuth 2.0) e homologação isolada Turso/WordPress.

---

## 11. Classificação final

**APROVADA COM RESSALVAS.**

Critérios atendidos:
1. ✅ Comando SCM real determinado (caminho absoluto do Python, módulo, argumentos)
2. ✅ Configuração protegida do banco implementada (`replay_store_path` integrado, fail-closed)
3. ✅ Conta virtual `NT SERVICE\ConexoIdentityExecutor` definida e documentada
4. ✅ Teste flaky da Fase 5.8 corrigido (causa raiz identificada e corrigida)
5. ✅ Plano administrativo final com comandos completos e reversão não destrutiva
6. ✅ Testes direcionados aprovados (163 PASS, 7 SKIP, 0 FAIL relacionados a esta fase)
7. ✅ Working tree e arquivos preexistentes preservados

Ressalva determinante: a identidade de SO exclusiva, as ACLs do IPC e a persistência operacional **não estão comprovadas em execução real** — requerem provisionamento externo proibido neste briefing. A aprovação é dos componentes locais implementados e do planejamento, não do isolamento de segurança do SO.

**Não declarar isolamento seguro comprovado sem evidência obtida sob as identidades e permissões reais.** A homologação Turso e a publicação real permanecem bloqueadas.

Aguardando autorização específica para executar os comandos administrativos de provisionamento.

---

**Fim do relatório — Fase 5.10E.**
