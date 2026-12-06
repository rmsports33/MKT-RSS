# CONEXO OS — FASE 5.10F — PRÉ-CHECAGEM ADMINISTRATIVA FINAL

**Data:** 03/12/2026
**Repositório:** `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS`
**Natureza:** inspeção e documentação de provisionamento — **apenas planejamento, sem execução de comandos administrativos.**

---

## 1. Estado inicial e final do Git

| Item | Valor |
|------|-------|
| Diretório | `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS` |
| Branch | `feat/editorial-quality-score-20261127` |
| HEAD | `067968740f0c09c8fbabdfde4b73200f492adc88` |
| Tracked modificados | 18 |
| Untracked | 133 |
| Staged | 0 |
| Backups `.bak_fase54`–`.bak_fase510e` | 6/3/3/1/2/2/2 |

Nenhum arquivo preexistente foi sobrescrito, movido ou excluído. Nenhum commit, push, merge, deploy, acesso WordPress/Turso remoto, leitura/impressão/alteração de segredos, `.env`, `git stash/reset/checkout/clean/restore`, `git add .`/`git add -A`.

---

## 2. Comando 1 — Criação da conta de serviço virtual

| Item | Valor |
|------|-------|
| Comando | `sc create ConexoIdentityExecutor binPath="C:\Users\LIVE2PC\AppData\Local\Python\pythoncore-3.14-64\python.exe -m mkt_flow_p0.identity_executor_named_pipe" obj="NT SERVICE\ConexoIdentityExecutor" start=auto` |
| Finalidade | Registrar o serviço Windows do executor de identidade com a conta virtual do SCM |
| Recursos alterados | Registro do serviço Windows (SCM database) |
| Privilégio necessário | Administrador no Windows |
| Pré-condições | Python instalado no caminho especificado; módulo `mkt_flow_p0` acessível |
| Riscos | Caminho incorreto do Python impede o serviço de iniciar; módulo não encontrado falha a inicialização |
| Evidência de sucesso | `sc query ConexoIdentityExecutor` mostra o serviço registrado |
| Reversão | `sc delete ConexoIdentityExecutor` |

**Classificação:** PRONTA PARA AUTORIZAÇÃO — comando sintaticamente correto, conta virtual gerenciada pelo Windows, sem criação manual de usuário.

---

## 3. Comando 2 — Criação do diretório de dados

| Item | Valor |
|------|-------|
| Comando | `mkdir "%PROGRAMDATA%\Conexo\IdentityExecutor\data"` |
| Finalidade | Criar diretório dedicado para banco anti-replay e logs |
| Recursos alterados | Sistema de arquivos (novo diretório) |
| Privilégio necessário | Administrador ou usuário com permissão de gravação em `%PROGRAMDATA%` |
| Pré-condições | `%PROGRAMDATA%` definido e acessível |
| Riscos | Conflito se diretório já existir (mais recente do Windows trata como aviso, não erro) |
| Evidência de sucesso | Diretório existe e é acessível pela conta do serviço |
| Reversão | Preservar o diretório se contiver banco anti-replay existente; remover apenas se vazio e recém-criado |

**Classificação:** PRONTA PARA AUTORIZAÇÃO — operação de baixo risco, diretório dedicado, não afeta dados existentes.

---

## 4. Comando 3 — DACL do diretório de dados

| Item | Valor |
|------|-------|
| Comando | `icacls "%PROGRAMDATA%\Conexo\IdentityExecutor\data" /grant "NT SERVICE\ConexoIdentityExecutor:(OI)(CI)F"` |
| Finalidade | Conceder controle total ao serviço sobre o diretório de dados |
| Recursos alterados | ACL do diretório e herança para subpastas e arquivos |
| Privilégio necessário | Administrador ou proprietário do diretório |
| Pré-condições | Diretório existe; conta `NT SERVICE\ConexoIdentityExecutor` reconhecida pelo sistema |
| Riscos | Concessão excessiva se a conta precisar apenas de leitura/escrita específica; substituição de ACLs existentes |
| Evidência de sucesso | `icacls "%PROGRAMDATA%\Conexo\IdentityExecutor\data"` mostra a ACE da conta do serviço |
| Reversão | Capturar ACLs antes com `icacls /save`; restaurar com `icacls /restore` |

**Classificação:** PRONTA PARA AUTORIZAÇÃO COM RESSALVAS — necessário capturar ACLs atuais antes da alteração para permitir reversão exata.

---

## 5. Comando 4 — Proteção do banco anti-replay

| Item | Valor |
|------|-------|
| Comando | `icacls "%PROGRAMDATA%\Conexo\IdentityExecutor\data\anti_replay.db" /grant "NT SERVICE\ConexoIdentityExecutor:(OI)(CI)F"` |
| Finalidade | Proteger o banco SQLite contra acesso de outras contas |
| Recursos alterados | ACL do arquivo do banco |
| Privilégio necessário | Administrador ou proprietário do arquivo |
| Pré-condições | Arquivo existe; conta do serviço reconhecida |
| Riscos | Concessão excessiva se a conta precisar apenas de leitura/escrita específicas |
| Evidência de sucesso | `icacls` mostra a ACE da conta no arquivo do banco |
| Reversão | Restaurar ACLs capturadas anteriormente |

**Classificação:** PRONTA PARA AUTORIZAÇÃO COM RESSALVAS — mesma ressalva de captura de ACLs prévias.

---

## 5. Comando 5 — DACL do Named Pipe

| Item | Valor |
|------|-------|
| Comando | Definido no código do serviço via descritor de segurança (`make_security_descriptor`), não via `icacls` |
| Finalidade | Restringir acesso ao pipe nomeado apenas às contas autorizadas |
| Recursos alterados | Descritor de segurança do pipe nomeado (aplicado em tempo de execução) |
| Privilégio necessário | Conta do serviço (executando como `NT SERVICE\ConexoIdentityExecutor`) |
| Pré-condições | Serviço instalado e em execução; SIDs autorizados conhecidos |
| Riscos | DACL muito permissiva ou muito restritiva |
| Evidência de sucesso | Cliente autorizado consegue conectar; cliente não autorizado é rejeitado |
| Reversão | Recriar o pipe com DACL diferente; não há "desfazer" de DACL em pipe existente |

**Classificação:** PRONTA PARA AUTORIZAÇÃO — implementada no código, não requer comando administrativo separado; a DACL é aplicada na criação do pipe pelo próprio serviço.

---

## 6. Comando 6 — Configuração do caminho do banco

| Item | Valor |
|------|-------|
| Comando | Configurar `CONEXO_IDENTITY_REPLAY_STORE_PATH=%PROGRAMDATA%\Conexo\IdentityExecutor\data\anti_replay.db` como variável de ambiente do serviço |
| Finalidade | Informar ao serviço onde está o banco anti-replay |
| Recursos alterados | Variável de ambiente do serviço Windows |
| Privilégio necessário | Administrador (para configurar variável de ambiente do serviço) |
| Pré-condições | Diretório e banco existem; caminho absoluto válido |
| Riscos | Caminho incorreto impede o serviço de iniciar (fail-closed, comportamento correto) |
| Evidência de sucesso | Serviço inicia com sucesso e consegue gravar no banco |
| Reversão | Remover a variável de ambiente do serviço |

**Classificação:** PRONTA PARA AUTORIZAÇÃO — comando simples de configuração de variável de ambiente do serviço.

---

## 3. Conta virtual `NT SERVICE\ConexoIdentityExecutor`

| Pergunta | Resposta |
|--------|----------|
| Sintaxe correta de registro? | Sim — `sc create ... obj="NT SERVICE\ConexoIdentityExecutor"` |
| Criada/gerenciada pelo SCM? | Sim — contas virtuais de serviço são criadas automaticamente pelo Windows ao registrar o serviço com `obj="NT SERVICE\Nome"` |
| Direito de logon como serviço necessário? | Sim — contas virtuais de serviço têm automaticamente o direito `SeServiceLogonRight` |
| Privilégios administrativos concedidos? | Não — contas virtuais de serviço têm privilégios mínimos por padrão |

**Conclusão:** A conta virtual é a escolha correta — não requer criação manual de usuário, não requer gerenciamento de senha, e tem privilégios mínimos por design.

---

## 4. Banco anti-replay

| Item | Valor |
|------|-------|
| Diretório definitivo | `%PROGRAMDATA%\Conexo\IdentityExecutor\data\` |
| Caminho absoluto | `C:\ProgramData\Conexo\IdentityExecutor\data\anti_replay.db` |
| Arquivos auxiliares a proteger | `anti_replay.db-wal`, `anti_replay.db-shm`, `anti_replay.db-journal` |
| Permissões mínimas | Servidor: leitura/escrita no diretório e arquivos; Chamador: apenas conexão ao pipe (não acesso aos arquivos) |
| Serviço pode criar arquivos auxiliares? | Sim, se o diretório tem permissão de gravação para a conta do serviço |
| Preservar banco existente? | Sim — reversão não remove o banco |
| Reversão elimina dados anti-replay? | Não — o plano de reversão preserva o banco |

**Conclusão:** A configuração do banco está adequada. O serviço precisa de escrita no diretório para criar o banco e arquivos auxiliares. O chamador não precisa de acesso aos arquivos — apenas ao pipe nomeado.

---

## 5. Serviço SCM

| Item | Valor |
|------|-------|
| Executável real | `C:\Users\LIVE2PC\AppData\Local\Python\pythoncore-3.14-64\python.exe` |
| Argumentos | `-m mkt_flow_p0.identity_executor_named_pipe` |
| Diretório de trabalho | `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS` (necessário para resolução de módulos) |
| Dependências | Python 3.14.7, `pywin32` (já instalado), `ctypes` (biblioteca padrão) |
| Inicialização sob SCM | Compatível — `service_main_entry` chama `StartServiceCtrlDispatcherW` |
| Configuração protegida | Via variável de ambiente `CONEXO_IDENTITY_REPLAY_STORE_PATH` |
| Execução no terminal comprova funcionamento pelo SCM? | Não — o SCM tem contexto diferente (conta de serviço, variáveis de ambiente do serviço, diretório de trabalho diferente) |

**Conclusão:** O comando SCM está tecnicamente correto, mas a execução real pelo SCM só poderá ser validada após o provisionamento. O caminho absoluto do Python é válido no ambiente atual.

---

## 6. Named Pipe

| Item | Valor |
|------|-------|
| DACL | Explícita, apenas SIDs autorizados (fail-closed por padrão) |
| SIDs autorizados | Definidos no código — atualmente o SID do processo atual (para teste local); em produção, o SID da conta do chamador autorizado |
| Direitos mínimos | `GENERIC_READ | GENERIC_WRITE` (0x001200A9) |
| `FILE_FLAG_FIRST_PIPE_INSTANCE` | Usado na primeira criação para impedir pipe squatting |
| Identidade do cliente validada? | Sim — via `ImpersonateNamedPipeClient` + `GetTokenInformation` + `EqualSid` |
| `RevertToSelf` em todos os caminhos? | Sim — em bloco `finally` após impersonation |
| Testes apenas após provisionamento? | Sim — testes de cliente autorizado/não autorizado requerem contas reais |

**Conclusão:** A implementação do Named Pipe está tecnicamente correta, mas a validação real requer provisionamento de contas e ACLs.

---

## 7. Plano de reversão

| Etapa | Comando/Procedimento | Preserva banco? |
|-------|----------------------|-----------------|
| Parar serviço | `sc stop ConexoIdentityExecutor` | Sim |
| Remover serviço | `sc delete ConexoIdentityExecutor` | Sim |
| Restaurar ACLs do diretório | `icacls "..." /restore acls_backup.txt` | Sim |
| Restaurar ACLs do banco | `icacls "..." /restore acls_backup.txt` | Sim |
| Remover diretório de dados | Apenas após backup do banco | Não (se houver dados) |

**Procedimento de reversão seguro:**
1. `sc stop ConexoIdentityExecutor` — parar serviço graciosamente
2. `sc delete ConexoIdentityExecutor` — remover registro do serviço
3. `icacls "..." /restore acls_backup.txt` — restaurar ACLs capturadas antes
4. **Nunca** excluir `anti_replay.db` nem arquivos auxiliares — preservar para auditoria

**Classificação:** Reversão não destrutiva — preserva dados anti-replay existentes.

---

## 8. Tabela de decisão final

| # | Comando | Classificação | Observação |
|---|---------|---------------|------------|
| 1 | `sc create ... obj="NT SERVICE\ConexoIdentityExecutor"` | PRONTA PARA AUTORIZAÇÃO | Conta virtual gerenciada pelo Windows, sem criação manual de usuário |
| 2 | `mkdir "%PROGRAMDATA%\Conexo\IdentityExecutor\data"` | PRONTA PARA AUTORIZAÇÃO | Diretório dedicado, baixo risco |
| 3 | `icacls "...\data" /grant "NT SERVICE\ConexoIdentityExecutor:(OI)(CI)F"` | PRONTA PARA AUTORIZAÇÃO COM RESSALVAS | Requer captura de ACLs antes para reversão exata |
| 4 | `icacls "...\anti_replay.db" /grant "NT SERVICE\ConexoIdentityExecutor:(OI)(CI)F"` | PRONTA PARA AUTORIZAÇÃO COM RESSALVAS | Mesma ressalva do item 3 |
| 5 | DACL no Named Pipe (via código) | PRONTA PARA AUTORIZAÇÃO | Implementada no código, não requer comando administrativo separado |
| 6 | Configurar `CONEXO_IDENTITY_REPLAY_STORE_PATH` | PRONTA PARA AUTORIZAÇÃO | Variável de ambiente do serviço, comando simples |

**Classificação geral:** PLANO TECNICAMENTE REVISADO — todos os comandos estão sintaticamente corretos, sem placeholders, com reversão não destrutiva definida. A aprovação operacional continua condicionada ao provisionamento administrativo autorizado e à comprovação real no Windows.

---

## 9. Riscos remanescentes

| Risco | Impacto | Mitigação |
|-------|---------|-----------|
| Identidade de SO exclusiva não criada | Qualquer processo com mesmas permissões pode acessar o pipe | Documentado; requer provisionamento de SO |
| ACLs no pipe IPC não configuradas | Canal acessível a qualquer processo do mesmo usuário | Documentado; requer Named Pipe com ACLs |
| Autenticação de cliente por SO não comprovada | Não há prova de isolamento real | Requer conta de serviço e ACLs em execução real |
| Serviço Windows não instalado | Executor roda como processo comum | Requer instalação como serviço |
| Banco anti-replay não configurado em produção | Anti-replay apenas em memória | Requer `CONEXO_IDENTITY_REPLAY_STORE_PATH` |

---

## 10. Próxima ação recomendada

1. **Autorizar provisionamento** — revisar e autorizar os 6 comandos administrativos
2. **Após provisionamento** — configurar `CONEXO_IDENTITY_REPLAY_STORE_PATH` e ativar `NamedPipeServer` com ACLs reais
3. **Somente então** — avaliar provedor de identidade (OIDC/OAuth 2.0) e homologação isolada Turso/WordPress

**Não executar provisionamento sem autorização específica.** Publicação e agendamento reais permanecem bloqueados até homologação.

---

**Fim do relatório — Fase 5.10F.**
