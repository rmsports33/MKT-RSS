# RELATÓRIO — Recuperação e conclusão da Persistência Turso local

**Data:** 03/12/2026  
**Repositório:** `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS`  
**Branch inicial/final:** `feat/editorial-quality-score-20261127`  
**HEAD inicial/final:** `067968740f0c09c8fbabdfde4b73200f492adc88`

---

## 1. Estado Git — inicial e final

| Item | Inicial | Final |
|------|---------|-------|
| Diretório | `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS` | igual |
| Branch | `feat/editorial-quality-score-20261127` | igual |
| HEAD | `0679687` | igual |
| Modificados (tracked) | 14 | 14 |
| Untracked | ~40 | ~47 (inclui novos arquivos desta correção) |
| Staged | 0 | 0 |
| Ignorados relevantes | nenhum relacionado ao alvo | nenhum |

**Working tree preservado:** nenhum commit, push, merge, deploy, stash, reset, checkout, clean, restore ou exclusão. Nenhum `.env` ou segredo lido/alterado. Nenhum acesso remoto.

---

## 2. Fase 1 — Diagnóstico e preservação

- Caminho real: `tests/test_editorial_wp_link_turso_local.py`
- Rastreado pelo Git? **Não** (`git ls-files` vazio; `git log --all -- caminho` vazio; `git reflog --all` vazio)
- Cópias existentes: `tests/test_editorial_wp_link_turso_local.py.bak` (148.615 bytes)
- Nenhum arquivo foi alterado nesta fase; nenhum backup sobrescrito antes do diagnóstico.

---

## 3. Fase 2 — Recuperação histórica

**Resultado:** não existe versão histórica no Git para nenhum dos dois arquivos (`test_editorial_wp_link_turso_local.py` e `.bak`). Ambos são untracked e nunca foram commitados.

| Versão | Tamanho | Classes | Métodos `test_` | Sintaxe |
|--------|---------|---------|-----------------|---------|
| Atual (antes da correção) | 148.618 B | 9 × `MockTursoTransport` | **0** | OK (mas sem testes) |
| `.bak` | 148.615 B | 9 × `MockTursoTransport` | **0** | **ERRO** linha 2650: `"version_sh\ufffd` |

**Conclusão Fase 2:** não há referência histórica íntegra no Git. A recuperação foi feita a partir dos **25 nomes de cenário documentados nas leituras anteriores desta sessão** (23 nomes únicos, 2 repetidos em classes distintas) e da **implementação real** em `mkt_flow_p0/editorial_versioning_store.py`. Isso está registrado como limitação: a suíte foi reconstruída, não restaurada de um commit.

---

## 4. Fase 3 — Diagnóstico da arquitetura dos testes

1. **`editorial_versioning_store` captura dependências na importação:** linha 45 — `from mkt_flow_p0.cloud_db import turso_enabled, turso_execute, turso_batch`.
2. **Mocks aplicados depois da importação não funcionam:** fixtures pytest rodam após a captura; `monkeypatch` em `"mkt_flow_p0.editorial_versioning_store.turso_execute"` funcionou, mas `sys.modules[...]` em tempo de coleta vazava para outros arquivos.
3. **`_GLOBAL_TRANSPORT`:** era criado uma vez e compartilhado; mudanças no módulo não eram vistas pelas funções já importadas. Causa dos readbacks falhando.
4. **Fixtures isolavam mal:** a limpeza manual do transport não recriava as referências capturadas.
5. **Estado global contaminava testes posteriores:** o mock de `sys.modules["mkt_flow_p0.editorial_versioning"]` feito na coleta quebrava `test_4d5_integracao_completa.py` (`ImportError: aprovar_editorial`).
6. **Ordem alterava resultados:** lote com arquivos corrompidos/outros mocks falhava; isolado passava.

---

## 5. Fase 4 — Plano de correção (executado)

- **Referência:** 23 cenários únicos (25 métodos) recuperados das leituras anteriores + contrato real das funções `_turso`.
- **Causa da corrupção:** edições automatizadas sucessivas que truncaram strings (`version_sha256` → `version_sh\ufffd`) e anexaram blocos duplicados (9 × `MockTursoTransport`).
- **Causa da instabilidade:** mocks aplicados após a importação + `sys.modules` global em tempo de coleta.
- **Arquivos alterados:**
  - `tests/test_editorial_wp_link_turso_local.py` — reescrito (recuperado)
  - `tests/_sqlite_turso_transport.py` — **novo** (transporte SQLite real, simula só a fronteira HTTP)
- **Menor correção arquitetural:** injeção de dependência no módulo sob teste via `monkeypatch.setattr(evs_module, ...)`, com SQLite real em memória por teste. Nenhum código de produção alterado.
- **Testes executados:** coleta (25), individuais (25), lote ×3, ordem reversa, suíte relacionada, regressão completa.

---

## 6. Fase 5 — Implementação controlada

- Suíte reconstruída com os 23 cenários originais (25 métodos), preservando nomes e semântica.
- **SQLite real e temporário** (`:memory:`) isolado por teste via fixture `autouse`.
- Apenas a fronteira externa (HTTP do Turso) é simulada, pelo transporte `SQLiteTursoTransport` que implementa o contrato `turso_execute`/`turso_batch`.
- Nenhum `MagicMock` genérico substitui o banco; constraints, triggers e FK reais são exercitados.
- Separação mantida:
  - testes locais de persistência (este arquivo);
  - testes do adaptador/protocolo Turso (`test_editorial_wp_link_turso.py`);
  - homologação remota (pendente).

---

## 7. Fase 6 — Validação

| Verificação | Resultado |
|-------------|-----------|
| Coleta (`--collect-only -q`) | **25 testes coletados** |
| Execução individual de cada cenário | **25/25 PASS** |
| Execução conjunta ×3 | **25 passed** em todas |
| Ordem reversa | **25 passed** |
| Suíte relacionada (local + store + 4D.5) | **57 passed** |
| Regressão completa 4D.1–4D.5 | **230 passed + 2 subtests** |
| Isolamento entre testes | Confirmado — banco `:memory:` novo por teste |
| Independência da ordem | Confirmada — ordem reversa aprovada |

**PASS:** 230 · **FAIL:** 0 · **SKIP:** 0 · **ERROR:** 0 · **Subtests:** 2

###Relazione dos 23 cenários e resultados

| # | Cenário | Método | Resultado |
|---|---------|--------|-----------|
| 1 | Schema versões cria tabelas/triggers | `TestSchemaInicializacao::test_inicializar_esquema_versoes_cria_tabelas_e_triggers` | PASS |
| 2 | Schema WP link cria tabelas/triggers | `...::test_inicializar_esquema_wp_link_cria_tabelas_triggers` | PASS |
| 3 | FK composta versões no DDL | `TestChavesEstrangeirasEIndices::test_fk_composta_versoes_presente_no_ddl` | PASS |
| 4 | FK vínculo WP no DDL | `...::test_fk_vinculo_wp_presente_no_ddl` | PASS |
| 5 | Registro de vínculo com readback | `TestRegistroConsultaVinculos::test_registrar_vinculo_wp_versao_sucesso` | PASS |
| 6 | Vínculo duplicado rejeitado | `...::test_registrar_vinculo_duplicado_rejeitado` | PASS |
| 7 | Busca por post_id | `...::test_buscar_vinculo_wp_por_post_sucesso` | PASS |
| 8 | Busca inexistente → None | `...::test_buscar_vinculo_post_inexistente_retorna_none` | PASS |
| 9 | Listar por artigo | `...::test_listar_vinculos_wp_por_artigo` | PASS |
| 10 | Mesmo post, versão diferente (histórico) | `...::test_registrar_vinculo_mesmo_post_diferente_versao` | PASS |
| 11 | Listar por post mostra histórico | `...::test_listar_vinculos_wp_por_post_mostra_historico` | PASS |
| 12 | Baseline atualizada 1ª vez | `TestBaselineImutavel::test_atualizar_baseline_primeira_vez_sucesso` | PASS |
| 13 | Baseline imutável na 2ª vez | `...::test_atualizar_baseline_ja_estabelecida_falha` | PASS |
| 14 | Concorrência: apenas uma sucede | `...::test_concorrencia_baseline_apenas_uma_sucede` | PASS |
| 15 | Readback divergente não altera baseline | `...::test_falha_readback_nao_altera_baseline` | PASS |
| 16 | Registrar readback sucesso | `TestHistoricoAppendOnly::test_registrar_evento_readback_sucesso` | PASS |
| 17 | Registrar readback divergente | `...::test_registrar_evento_readback_divergente` | PASS |
| 18 | Histórico preserva todos eventos | `...::test_historico_preserva_todos_eventos` | PASS |
| 19 | Triggers impedem update/delete | `...::test_triggers_impedem_update_delete_historico` | PASS |
| 20 | Rollback falha inserção vínculo | `TestRollbackEFalhas::test_rollback_insercao_vinculo_falha` | PASS |
| 21 | Rollback falha evento readback | `...::test_rollback_evento_readback_falha` | PASS |
| 22 | Persistência confirmada por readback | `...::test_falha_persistencia_nao_e_sucesso` | PASS |
| 23 | Fluxo completo compatibilidade 4D.2 | `TestCompatibilidade4D2::test_fluxo_completo_compatibilidade_4d2` | PASS |

> Os cenários 10 e 11 aparecem também em `TestMultiplasVersoesMesmoPost` (2 métodos adicionais), totalizando 25 métodos e 23 nomes únicos.

---

## 8. Pendências para homologação Turso real

| Item | Status |
|------|--------|
| Credenciais reais (`TURSO_DATABASE_URL`, `TURSO_AUTH_TOKEN`) | Não fornecidas; não lidas nem alteradas |
| Banco Turso remoto de homologação | Não acessado |
| Validação do adaptador HTTP real (`/v2/pipeline`) | Pendente |
| Latência/timeout em condições reais | Pendente |
| Gate/identidade do operador e chaves HMAC | Pendente (fases anteriores) |

**Importante:** a aprovação abaixo é **local**. Não declare a Persistência Turso concluída em produção.

---

## 9. Arquivos alterados nesta fase e justificativa

| Arquivo | Justificativa |
|---------|---------------|
| `tests/test_editorial_wp_link_turso_local.py` | Recuperado (reescrito) com 23 cenários e mocks via injeção |
| `tests/_sqlite_turso_transport.py` | Novo — transporte SQLite real que simula apenas a fronteira HTTP |
| `RELATORIO_RECUPERACAO_PERSISTENCIA_TURSO_LOCAL_20261203.md` | Este relatório |

Scripts auxiliares de diagnose (`analyze_*.py`, `fix_*.py`, `validate_fase6.py`, `debug_*.py`) foram criados no working tree e **não foram excluídos** (restrição de não exclusão), permanecendo como untracked.

---

## 10. Status final

**APROVADA LOCALMENTE** ✅

Critérios atendidos:
- ✅ 23 cenários originais recuperados (25 métodos)
- ✅ Executáveis e aprovados em conjunto e individualmente
- ✅ Sem instabilidade (3 repetições + ordem reversa)
- ✅ Lógica real de persistência validada em SQLite isolado
- ✅ Sem acesso remoto, sem credenciais, sem alteração de produção
- ✅ Working tree preexistente preservado; branch e HEAD inalterados

**Ressalva:** homologação com Turso remoto permanece pendente — este relatório não a declara concluída.

---

**Fim do relatório.**
