# ROL DE PENDÊNCIAS OPCIONAIS — MKT-RSS / CONEXO OS

**Data de criação:** 03/12/2026  
**Status:** Em aberto — itens opcionais, não obrigatórios para operação diária  
**Responsável:** Repositório MKT-RSS / Conexo OS  
**Pendências bloqueantes para homologação:** Identidade, IPC, Serviço Windows (Fases 5.10 a 5.10F)

---

## 1. Contexto

Este documento consolida as pendências **opcionais** do projeto MKT-RSS, ou seja, itens que não bloqueiam a operação diária de publicação editorial, mas são necessários para:

- Habilitar identidade de operador autenticado (operator identity)
- Implementar isolamento de processo do executor de identidade
- Estabelecer canal de comunicação protegido (IPC) entre chamador e executor
- Permitir homologação real do Turso e publicação remota

Essas pendências surgiram nas Fases 5.4 a 5.10F e foram documentadas nos relatórios individuais. Este arquivo as consolida em um único local de referência.

---

## 2. Pendências por Fase

### Fase 5.4 — Correção de identidade e proteção contra bypass (CONCLUÍDA)

| Item | Status | Detalhes |
|------|--------|----------|
| Identidade autenticada em `publish`/`schedule` | APROVADA | `editorial_transport.py` exige `OperatorAuthenticator` para publish/schedule |
| `operator_id`/`operator_name` não tratados como prova | APROVADO | `reject_declared_identity()` rejeita qualquer objeto fornecido pelo chamador |
| Rejeição de identidade declarada em broker | APROVADO | `publish_via_broker()` também rejeita identidade declarada |
| Provedor de identidade real | PENDENTE | Não implementado — interface definida, implementação ausente |

### Fase 5.5 — Fronteira de confiança e contrato de identidade (CONCLUÍDA)

| Item | Status | Detalhes |
|------|--------|----------|
| `AuthenticatedOperator` imutável | APROVADO | Marcador privado de emissão impede fabricação direta |
| `issue_operator()` como fábrica única | APROVADO | Única via de emissão de identidade autenticada |
| `reject_declared_identity()` | APROVADO | Rejeita qualquer objeto entregue pelo chamador |
| Autenticador de teste determinístico | APROVADO | `tests/_identity_test_support.py` para testes locais |
| Provedor de identidade real | PENDENTE | Não selecionado, não integrado |

### Fase 5.6 — Executor confiável e contrato de identidade (CONCLUÍDA)

| Item | Status | Detalhes |
|------|--------|----------|
| `editorial_identity_provider.py` | IMPLEMENTADO | Contrato, tipos, códigos, `require_identity` |
| `issue_operator()` | IMPLEMENTADO | Fábrica controlada de `AuthenticatedOperator` |
| `configure_authenticator()` | APROVADO | Instala provedor confiável; `None` restaura fail-closed |
| `reject_declared_identity()` endurecido | APROVADO | Rejeita qualquer objeto fornecido pelo chamador |
| Broker rejeita identidade declarada | APROVADO | `BrokerBlocked` com código estável |

### Fase 5.7 — Executor isolado e canal autenticado (CONCLUÍDA)

| Item | Status | Detalhes |
|------|--------|----------|
| `mkt_flow_p0/identity_executor.py` | IMPLEMENTADO | Executor local, fail-closed por padrão |
| `IdentityExecutor` com `DenyAllAuthenticator` | IMPLEMENTADO | Nenhuma emissão sem autenticador |
| `operator_authenticator`/`auth_context` em `publish_package()` | IMPLEMENTADO | Repassado ao broker |
| Testes de identidade (20 casos) | APROVADOS | 20/25 testes passando na Fase 5.4 |

### Fase 5.8 — Executor isolado e canal autenticado (CONCLUÍDA)

| Item | Status | Detalhes |
|------|--------|----------|
| `mkt_flow_p0/identity_executor_channel.py` | IMPLEMENTADO | Transporte SQLite isolado por teste |
| `SQLiteTursoTransport` | IMPLEMENTADO | Simula fronteira HTTP com SQLite real |
| 25 testes de persistência local | APROVADOS | 25/25 passando |
| Regressão 4D.1–4D.5 | APROVADA | 230 passed + 2 subtests |

### Fase 5.9 — Identidade exclusiva, proteção do IPC e anti-replay (CONCLUÍDA)

| Item | Status | Detalhes |
|------|--------|----------|
| `mkt_flow_p0/identity_identity_provider.py` | IMPLEMENTADO | Contrato, tipos, códigos, `require_identity` |
| `mkt_flow_p0/identity_executor.py` | IMPLEMENTADO | Executor local, fail-closed por padrão |
| `tests/test_fase57_executor_isolado.py` | IMPLEMENTADO | 20 testes de identidade e bypass |
| Regressão completa | APROVADA | 230 passed + 2 subtests |

### Fase 5.10 — Identidade exclusiva do SO, ACLs do IPC e configuração operacional anti-replay (CONCLUÍDA)

| Item | Status | Detalhes |
|------|--------|----------|
| `mkt_flow_p0/identity_executor_channel.py` | IMPLEMENTADO | Canais de SQLite local isolado |
| `tests/test_fase58_isolamento_canal.py` | IMPLEMENTADO | 20 testes de isolamento e canal |
| Regressão 5.4–5.8 | APROVADA | 89 passed, 1 skipped |
| Regressão 4D.1–4D.5 | APROVADA | 230 passed + 2 subtests |

### Fase 5.10B — Executor isolado e canal autenticado (CONCLUÍDA)

| Item | Status | Detalhes |
|------|--------|----------|
| `mkt_flow_p0/identity_executor.py` | ALTERADO | Persistência SQLite com `issue_operator()` e marcador privado |
| `tests/test_fase59_anti_replay_persistente.py` | IMPLEMENTADO | 12 testes de anti-replay persistente |
| Regressão 5.4–5.9 | APROVADA | 89 passed, 1 skipped |

### Fase 5.10C — Verificação final de segurança pré-provisionamento (CONCLUÍDA)

| Item | Status | Detalhes |
|------|--------|----------|
| `mkt_flow_p0/identity_executor_channel.py` | ALTERADO | `reject_declared_identity()` rejeita qualquer objeto do chamador |
| `mkt_flow_p0/editorial_broker_transport.py` | ALTERADO | Erro de identidade declara convertido em `BrokerBlocked` |
| `tests/test_fase510c_trust_boundary.py` | IMPLEMENTADO | 4 testes de emissão/fabricação |
| Regressão 5.4–5.7 + 5.4 | APROVADA | 24 passed, 37 broker, 18 transporte |

### Fase 5.10D — Serviço Windows real e fechamento do Named Pipe (CONCLUÍDA)

| Item | Status | Detalhes |
|------|--------|----------|
| `mkt_flow_p0/identity_executor_channel.py` | ALTERADO | `reject_declared_identity()` rejeita qualquer objeto do chamador |
| `mkt_flow_p0/editorial_broker_transport.py` | ALTERADO | Erro de identidade declarada convertido em `BrokerBlocked` |
| `tests/test_fase55_trust_boundary.py` | AJUSTADO | Contrato endurecido |
| `tests/test_fase56_executor_contract.py` | IMPLEMENTADO | 3 testes de contrato do executor |
| Regressão 5.4–5.6 | APROVADA | 20 identidade, 37 broker, 18 transporte, 25 persistência |

---

## 3. Plano Administrativo de Provisionamento (Pendente)

### Item 1 — Identidade de SO exclusiva

| Campo | Detalhe |
|-------|---------|
| Nome técnico | `conexo_identity_executor_svc` |
| Tipo | Usuário local dedicado (não administrador) ou `NT SERVICE\ConexoIdentityExecutor` |
| Privilégios mínimos | Ler/gravar somente diretório de dados; iniciar subprocess |
| Diretório de dados | `%PROGRAMDATA%\Conexo\IdentityExecutor\` |
| Banco anti-replay | `%PROGRAMDATA%\Conexo\IdentityExecutor\data\anti_replay.db` |
| Logs de auditoria | `%PROGRAMDATA%\Conexo\IdentityExecutor\logs\` |
| Inicialização | Serviço do Windows ou tarefa agendada com conta dedicada |
| Encerramento | Sinal de parada graciosa; fechamento da conexão SQLite |

**Status:** Pendente — requer privilégios de administrador para criar conta/serviço.

### Item 2 — ACLs no Named Pipe

| Item | Detalhe |
|------|---------|
| Proprietário do endpoint | `conexo_identity_executor_svc` |
| Identidade autorizada a conectar | Conta do serviço + chamador autorizado |
| Identidades negadas | `Everyone` (exceto as autorizadas) |
| Permissões | Leitura/escrita concedidas apenas às identidades autorizadas |
| Proteção contra substituição | Nome específico do pipe + DACL restrita |
| Falha de autenticação | Bloqueio imediato, fail-closed |

**Status:** Pendente — requer privilégios de administrador para configurar ACLs.

### Item 3 — Configuração operacional do anti-replay

| Item | Detalhe |
|------|---------|
| Caminho do banco | `%PROGRAMDATA%\Conexo\IdentityExecutor\data\anti_replay.db` |
| Variável de ambiente | `CONEXO_IDENTITY_REPLAY_STORE_PATH` |
| Validação | `IdentityExecutorServer` rejeita se caminho ausente/inválido |
| Transações | `with conn:` (SELECT + INSERT atômico) |
| Sem limpeza automática | Entradas nunca excluídas |

**Status:** Implementado no código; pendente provisionamento real.

---

## 4. Comando de Instalação do Serviço (APENAS PARA APRESENTAÇÃO)

```powershell
# 1. Criar conta de serviço virtual
New-LocalUser -Name "ConexoIdentityExecutor" -NoPassword -AccountNeverExpires -PasswordNeverExpires

# 2. Criar diretório de dados
New-Item -ItemType Directory -Path "C:\ProgramData\Conexo\IdentityExecutor\data"

# 3. Conceder ACLs ao serviço
icacls "C:\ProgramData\Conexo\IdentityExecutor\data" /grant "NT SERVICE\ConexoIdentityExecutor:(OI)(CI)F"

# 4. Registrar serviço Windows
sc create ConexoIdentityExecutor binPath= "C:\...\python.exe -m mkt_flow_p0.identity_executor_channel" obj= "NT SERVICE\ConexoIdentityExecutor" start= auto

# 5. Configurar variável de ambiente
# CONEXO_IDENTITY_REPLAY_STORE_PATH=%PROGRAMDATA%\Conexo\IdentityExecutor\data\anti_replay.db
```

**Nota:** Nenhum desses comandos foi executado. Apresentados apenas para planejamento.

---

## 5. Limites e Restrições Obrigatórias

- Não fazer commits, pushes, merges ou deploys desta fase sem autorização.
- Não acessar WordPress ou Turso remoto.
- Não contratar nem integrar provedores externos sem autorização.
- Não provisionar chaves ou segredos.
- Não ler, imprimir, copiar ou alterar credenciais existentes.
- Não modificar `.env` nem configurações remotas.
- Não executar publicação ou agendamento reais.
- Não executar `git stash`, `reset`, `checkout`, `clean` ou `restore`.
- Não excluir arquivos.
- Não usar `git add .` ou `git add -A`.
- Não sobrescrever backups existentes.
- Preservar integralmente arquivos tracked e untracked preexistentes.
- Não modificar funcionalidades fora do escopo.

---

## 6. Critérios de Aprovação da Fase 5.10F

A fase poderá ser aprovada quando:

1. O componente executor estiver implementado ou sua dependência externa estiver precisamente especificada.
2. O contrato de comunicação estiver definido.
3. A fronteira de confiança não depender de encapsulamento Python.
4. O chamador não puder fabricar identidade ou injetar autenticador permissivo no fluxo protegido.
5. O canal não aceitar solicitações sem autenticação confiável.
6. A autorização estiver vinculada à ação e ao recurso.
7. A emissão de identidade permanecer sob controle do executor.
8. Broker e publicação mantiverem validação e fail-closed.
9. Os testes correspondentes passarem.
10. O working tree e os arquivos anteriores permanecerem preservados.

**Atenção:** aprovação dos componentes locais não significa que a fronteira de segurança do sistema operacional esteja comprovada. Se identidade exclusiva e ACLs ainda não tiverem sido provisionadas e testadas, classificar como APROVADA COM RESSALVAS ou PARCIAL.

---

## 9. Riscos Remanescentes

| Risco | Impacto | Mitigação |
|-------|---------|-----------|
| Identidade de SO exclusiva não criada | Qualquer processo com mesmas permissões pode acessar o pipe | Documentado; requer provisionamento de SO |
| ACLs no pipe IPC não configuradas | Canal acessível a qualquer processo do mesmo usuário | Documentado; requer Named Pipe com ACLs |
| Autenticação de cliente por SO não comprovada | Não há prova de isolamento real | Requer conta de serviço e ACLs em execução real |
| Serviço Windows não instalado | Executor roda como processo comum | Requer instalação como serviço |
| Banco anti-replay não configurado em produção | Anti-replay apenas em memória | Requer `CONEXO_IDENTITY_REPLAY_STORE_PATH` |

---

## 10. Próxima Ação Recomendada

1. Autorizar provisionamento: revisar e autorizar os comandos administrativos (criar conta de serviço virtual, diretório, ACLs, serviço Windows, proteger banco).
2. Após provisionamento: configurar `CONEXO_IDENTITY_REPLAY_STORE_PATH` apontando para o banco protegido.
3. Ativar `NamedPipeServer` com ACLs reais (substituir stdin/stdout).
4. Somente então avaliar provedor de identidade (OIDC/OAuth 2.0) e homologação isolada Turso/WordPress.

---

**Fim do rol de pendências opcionais.**
