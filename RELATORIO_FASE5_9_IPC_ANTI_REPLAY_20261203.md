# CONEXO OS — FASE 5.9 — ISOLAMENTO E CANAL AUTENTICADO

**Data:** 03/12/2026
**Repositório:** `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS`
**Natureza:** persistência anti-replay local (SQLite, transações atômicas) e documentação da identidade de SO e proteção de IPC. **Nenhum provedor externo integrado, nenhum segredo provisionado, nenhuma publicação/agendamento real executado.**

---

## 1. Estado inicial e final do Git

| Item | Inicial | Final |
|------|---------|-------|
| Diretório | `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS` | igual |
| Branch | `feat/editorial-quality-score-20261127` | igual |
| HEAD | `067968740f0c09c8fbabdfde4b73200f492adc88` | igual |
| Tracked modificados | 18 | 18 |
| Untracked | 109 | 113 (novos: 2 backups, 1 teste, 1 relatório) |
| Staged | 0 | 0 |
| Backups `.bak_fase54`–`.bak_fase59` | 6/3/3/1 | 6/3/3/2 |

Nenhum arquivo preexistente foi sobrescrito, movido ou excluído. Nenhum commit, push, merge, deploy, acesso WordPress/Turso remoto, leitura/impressão/alteração de segredos, `.env`, `git stash/reset/checkout/clean/restore`, `git add .`/`git add -A`.

---

## 2. Diagnóstico do processo e IPC (Etapa 3)

Conforme relatório da Fase 5.8:

| Item | Valor |
|------|-------|
| Plataforma | Windows (`win32`) |
| Mecanismo IPC | `subprocess.Popen` com pipe stdin/stdout |
| Protocolo | JSON linha a linha, esquema restrito, sem `pickle` |
| Processo executor | Subprocess com mesmo usuário do SO do chamador |
| Endpoint IPC | Pipe stdin/stdout, sem ACLs de SO |
| Anti-replay anterior | Apenas em memória (sets Python), perdido na reinicialização |

**Limitações identificadas:**
- Sem identidade de SO exclusiva para o executor (proibida neste briefing)
- Sem ACLs no pipe IPC (proibida neste briefing)
- Anti-replay em memória não sobrevive à reinicialização

---

## 3. Proposta de identidade exclusiva (Etapa 4)

Documentada como dependência pendente (não implementada, pois requer privilégios de SO):

| Item | Especificação |
|------|---------------|
| Nome técnico | `conexo_identity_executor_svc` |
| Privilégios mínimos | Ler/gravar somente seu próprio diretório de dados; iniciar subprocess; sem acesso ao repositório MKT-RSS; sem acesso a credenciais do chamador |
| Diretórios acessíveis | Diretório de dados dedicado (ex.: `%PROGRAMDATA%\conexo\identity-executor\`) |
| Acesso ao IPC | Somente a conta do serviço e a conta do chamador autorizado |
| Acesso negado | Repositório MKT-RSS, credenciais do chamador, contas de administrador |
| Inicialização | Serviço do SO ou tarefa agendada com conta de serviço |
| Encerramento | Sinal de parada graciosa; fechamento de conexões SQLite |
| Monitoramento | Log de eventos de auditoria; health check de processo |
| Recuperação | Reinicialização automática do serviço; banco SQLite preserva estado anti-replay |

**Limite de autorização:** não criar usuários, grupos, serviços ou tarefas agendadas nesta fase sem aprovação específica posterior.

---

## 4. Proteção do IPC (Etapa 5)

Documentada como dependência pendente:

| Medida | Status |
|--------|--------|
| Named Pipes com ACLs explícitas | Não implementado (requer privilégios de SO) |
| Identificação do cliente por SO | Não implementado (requer provisionamento externo) |
| Rejeição de clientes não autorizados | Não implementado (requer ACLs) |
| Proteção contra substituição de endpoint | Não implementado (requer ACLs) |
| Validação de esquema de mensagem | Implementado (JSON restrito, sem `pickle`) |
| Falha segura | Implementado (fail-closed) |

**Documentado:** o pipe stdin/stdout da Fase 5.8 deve ser substituído por Named Pipe com ACLs quando a identidade de SO exclusiva for provisionada. Até lá, o executor opera em modo bloqueado por padrão.

---

## 5. Persistência anti-replay implementada (Etapa 6/7)

Modificado `mkt_flow_p0/identity_executor.py` para usar SQLite local com transações atômicas:

### Schema
```sql
CREATE TABLE IF NOT EXISTS replay_used (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    correlation_id TEXT NOT NULL UNIQUE,
    credential_id TEXT NOT NULL UNIQUE,
    used_at REAL NOT NULL,
    expires_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_replay_correlation ON replay_used(correlation_id);
CREATE INDEX IF NOT EXISTS idx_replay_credential ON replay_used(credential_id);
```

### Propriedades
- **Atomicidade:** `SELECT` + `INSERT` dentro de uma transação (`with conn:`); `UNIQUE` constraints impedem duplicação mesmo em condições de corrida
- **Sem limpeza automática:** entradas nunca são excluídas, evitando reutilização de credenciais ainda válidas
- **Retention:** entradas persistem indefinidamente (compatível com validade de credenciais; não há exclusão que permita reuso)
- **Falha de gravação:** `sqlite3.DatabaseError` → `EXECUTOR_REPLAY_STORE_ERROR` → operação bloqueada
- **Banco indisponível/corrompido:** construtor captura o erro e define `_replay_conn = None`; requisições subsequentes são bloqueadas com `EXECUTOR_REPLAY_STORE_ERROR`
- **Thread safety:** `self._lock` protege acessos ao banco (incluindo `check_same_thread=False` para uso multi-thread)
- **Compatibilidade:** quando `replay_store_path=None`, comportamento em memória é preservado (testes anteriores não afetados)

### API
- `IdentityExecutor(channel, ..., replay_store_path: str | None = None)` — novo parâmetro opcional
- `executor.close()` — fecha conexão SQLite, se houver

---

## 6. Resultados de concorrência e reinicialização

**Novos testes:** `tests/test_fase59_anti_replay_persistente.py` — 12 testes, todos PASS.

| # | Cenário | Resultado |
|---|---------|-----------|
| 1 | Primeiro uso de identificador válido | PASS |
| 2 | Repetição do mesmo `correlation_id` | PASS |
| 3 | Repetição do mesmo `credential_id` | PASS |
| 4 | Dez solicitações concorrentes (todas aceitas, IDs únicos) | PASS |
| 5 | Estado persiste após reinicialização simulada | PASS |
| 6 | `credential_id` continua bloqueado após reinicialização | PASS |
| 7 | Banco indisponível → bloqueado | PASS |
| 8 | Banco corrompido → bloqueado | PASS |
| 9 | Sem loja → comportamento em memória (compatível) | PASS |
| 10 | `credential_id` único por `correlation_id` | PASS |
| 11 | `close()` sem erro (inclusive chamada dupla) | PASS |
| 12 | `issue_operator()` não usa a loja de replay | PASS |

**Anti-replay após reinicialização:** verificado — nova instância do `IdentityExecutor` com o mesmo arquivo SQLite rejeita `correlation_id` e `credential_id` já usados.

---

## 7. Testes de acesso ao IPC

Os testes de IPC da Fase 5.8 (`tests/test_fase58_isolamento_canal.py`) continuam passando (12 PASS). Não há alteração no canal IPC nesta fase; a proteção por ACLs permanece como dependência externa documentada.

---

## 8. Arquivos criados e alterados

| Arquivo | Tipo | Justificativa |
|---------|------|---------------|
| `mkt_flow_p0/identity_executor.py` | Alterado | Adicionado `replay_store_path`, `_init_replay_store`, `_record_replay_persistent`, `_record_correlation`, `_record_credential`, `close`, `_replay_store_configured` |
| `mkt_flow_p0/identity_executor.py.bak_fase59` | Backup | Cópia antes da alteração |
| `mkt_flow_p0/identity_executor_channel.py.bak_fase59` | Backup | Cópia de preservação (não alterado) |
| `tests/test_fase59_anti_replay_persistente.py` | Novo | 12 testes de anti-replay persistente, concorrência, reinicialização |
| `RELATORIO_FASE5_9_IPC_ANTI_REPLAY_20261203.md` | Novo | Este relatório |

Nenhum arquivo de produção fora de `identity_executor.py` foi alterado.

---

## 9. Testes executados e baselines reutilizadas

**Executados nesta fase:**

| Bloco | PASS | FAIL | SKIP | ERROR |
|-------|------|------|------|-------|
| `test_fase59_anti_replay_persistente.py` (12) | 12 | 0 | 0 | 0 |
| Regressão direcionada (5.4–5.8 + broker + transporte) | 101 | 0 | 1 | 0 |

O skip é pré-existente em `test_editorial_transport.py` (requer `CONEXO_TEST_CORE_ROOT`/PHP).

**Baselines reutilizadas, NÃO reexecutadas:**
- 25 testes de persistência local — 25 PASS (relatório Fase 5.4/5.5; `identity_executor.py` não é importado por módulos de persistência)
- 230 + 2 subtests da sequência 4D.1–4D.5 — 230 PASS + 2 subtests (relatório Fase 5.4; nenhum componente da sequência 4D foi alterado)

Justificativa: `identity_executor.py` adiciona um parâmetro opcional `replay_store_path` e um novo método privado; quando `replay_store_path=None` (padrão), o comportamento é idêntico ao anterior (conjuntos em memória). Não há impacto nos componentes de persistência ou na sequência 4D.

---

## 10. Dependências administrativas pendentes

| Dependência | Status | Motivo |
|-------------|--------|--------|
| Identidade de SO exclusiva (`conexo_identity_executor_svc`) | Não criada | Requer privilégios de administrador; proibida neste briefing |
| ACLs no pipe IPC / Named Pipe | Não configuradas | Requer privilégios de administrador; proibida neste briefing |
| Persistência anti-replay SQLite | Implementada | Usa arquivo local temporário; sem privilégios externos |
| Cofre de credenciais | Não provisionado | Fora do escopo |
| Provedor de identidade (OIDC/OAuth 2.0) | Não escolhido | Fora do escopo |
| Homologação Turso/WordPress remota | Pendente | Fora do escopo |

---

## 11. Riscos remanescentes

| Risco | Impacto | Mitigação |
|-------|---------|-----------|
| Sem identidade de SO exclusiva | Qualquer processo com mesmas permissões pode acessar o pipe | Documentado; requer provisionamento de SO |
| Sem ACLs no IPC | Canal stdin/stdout acessível a qualquer processo do mesmo usuário | Documentado; requer Named Pipe com ACLs |
| Anti-replay em memória (modo sem loja) | Replay possível se executador reiniciar sem SQLite | Loja SQLite está disponível via `replay_store_path` |
| Banco SQLite corrompido | Requisições bloqueadas (fail-closed) | Comportamento seguro; requer intervenção manual |

---

## 12. Próxima ação recomendada

1. Provisionar identidade de SO exclusiva e ACLs no pipe IPC (fora deste briefing, requer permissão de administração).
2. Configurar `replay_store_path` em produção para anti-replay persistente entre reinicializações.
3. Substituir o modo de teste local por autenticação de SO real no canal.
4. Somente então avaliar provedor de identidade e homologação isolada.

---

## 13. Classificação final

**APROVADA COM RESSALVAS.**

Critérios atendidos:
1. ✅ Persistência anti-replay sobrevive à reinicialização (SQLite local)
2. ✅ Concorrência não permite duplicação de identificadores (transações atômicas + UNIQUE constraints)
3. ✅ Falhas de persistência resultam em bloqueio (`EXECUTOR_REPLAY_STORE_ERROR`)
4. ✅ Arquitetura de identidade exclusiva definida (documentada como dependência)
5. ✅ IPC protegido preparado; dependência externa documentada
6. ✅ Testes locais correspondentes passam (12 PASS)
7. ✅ Nenhum caminho alternativo de publicação sem executor
8. ✅ Limitações separadas entre comprovadas e pendentes

Ressalva determinante: a fronteira de segurança do sistema operacional (identidade exclusiva + ACLs) **não está comprovada** — requer provisionamento externo proibido neste briefing. A aprovação é dos componentes locais implementados (persistência anti-replay SQLite, comportamento fail-closed, testes), não do isolamento de SO.

Não declarar isolamento de segurança comprovado sem evidência. A homologação Turso e a publicação real permanecem bloqueadas.

---

**Fim do relatório — Fase 5.9.**
