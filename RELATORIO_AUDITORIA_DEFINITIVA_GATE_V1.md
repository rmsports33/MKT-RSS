# RELATÓRIO DE AUDITORIA DEFINITIVA — GATE V1

**Data:** 01/12/2026
**Projeto:** ConexoTech / MKT-RSS
**Modo:** READ-ONLY (leitura). Nenhum commit, merge, deploy, publicação, upload, ativação de plugin ou escrita no WordPress foi feito. A única exceção é este próprio arquivo de relatório, expressamente solicitado.
**HEAD da auditoria:** `efd329abd2d7e8c9783c6a1f33163e0260f70842` (branch `feat/editorial-quality-score-20261127`)
**HEAD do master:** `ef1f26cba4168046ed5d61bb553598237ae5dc4d` — é ancestral do HEAD auditado, portanto PRs #135/#136/#137 estão presentes no código examinado.

> **Como ler:** "IMPLEMENTADO" = existe código e há prova de que funciona no estado auditado. "PARCIAL" = existe código, mas falta prova de funcionamento real, há limitação ou está quebrado em produção. "AUSENTE" = não existe no código auditado. Documentação **nunca** foi contada como implementação.

---

## A. Estado executivo

| Item | Conclusão com evidência |
|---|---|
| **Percentual de conclusão comprovado** | **≈ 50%**. Código: ~85%. Layout: ~60%. Integração: ~55%. Homologação: ~40%. Produção utilizável: ~20%. O número é uma síntese das linhas abaixo, não um resultado de teste. |
| **Estado real do desenvolvimento** | PRs **#135, #136 e #137 estão MERGEADOS no master** (Proof: `gh pr view ... --json state,mergedAt,mergeCommit`). O código existe e os testes focados passam. Porém existe uma **segunda implementação concorrente**, PR **#134**, aberta, draft, em conflito, que contém o painel completo original e **não foi mesclada**. |
| **Estado real do layout** | O layout mergeado (#135) tem estrutura de duas colunas, 14 motivos, abas e botões no código. **Em produção ele está quebrado**: o template enfileira CSS/JS de `mkt_flow_p0/`, mas os arquivos foram instalados em `includes/`. As URLs efetivas retornam **404** (prova por HTTP abaixo). Sem CSS/JS não há colunas, preview, abas nem botões funcionando. |
| **Estado da integração** | Parcial. A rota assinada está registrada e protegida em produção; a guarda do Revisor Único está ligada ao broker e 71 testes focados passam. Faltam: parecer humano vigente, identidade autorizada na rota, backend CAS atômico, consumo de ASVE/score pelo Gate e leitura das rejeições pelo MKT-RSS. |
| **Estado da homologação** | Parcial. Foram executados agora **71 testes Python** e **30 asserções PHP**, todos PASS no HEAD auditado. Os números antigos ("10 testes Gate V1", "11/11 WordPress+Gate", "15 testes do painel") não estão vinculados ao SHA atual e **não podem** ser usados como prova desta versão. Não há captura de tela nem teste E2E com WordPress real e chave real. |
| **Estado da publicação** | **O layout não está publicado de forma utilizável.** Os arquivos do PR #135 estão fisicamente no plugin de produção (CSS/JS com hash idêntico ao repo, trocando apenas CRLF por LF), a rota `registry/{id}` está ativa e protegida, mas o carregamento dos assets falha e não existe parecer humano vigente para exercitar o fluxo. Nenhuma autorização de publicação foi encontrada. |

### Achados mais graves (resumo)

1. **CRÍTICO — caminho dos assets errado em produção.** `mkt_flow_p0/gate_v1_layout_nativo_template.php:23-25` chama `plugins_url('mkt_flow_p0/', __FILE__)`. Como o arquivo está instalado em `includes/`, o WordPress monta `/includes/mkt_flow_p0/...`, que retorna **404**. Os arquivos reais estão em `/includes/...` (HTTP 200).
2. **CRÍTICO — dois painéis concorrentes.** PR #134 (painel completo, com REST própria `cxgv1/v1`) está aberto/draft/em conflito; PR #135 (painel "nativo", sem lógica paralela) foi mergeado e instalado. Mesclar #134 reintroduziria exatamente a duplicidade que #135 evitou.
3. **CRÍTICO — sem parecer humano vigente.** `GET /wp-json/conexo/v1/editorial/quality/{id}` autenticado devolve `valid_for_current_version=false` e sem `report` para #9900, #9906 e #9925. Consequentemente a rota assinada não tem registro para devolver.
4. **CRÍTICO — identidade de leitura incorreta.** A conta configurada em `.env` é `bot-editor`, ID **4**, sem papel de proprietário. A rota `registry/9906` responde **403** ( conflito com a exigência de `cxeg_owner_current()` ou ator `mkt_rss`). A guarda falha fechada — correto para segurança, mas bloqueia o fluxo.
5. **CRÍTICO — CAS sem backend.** `editorial_atomic_transition.py:3-6` declara que o `commit_if_unchanged` deve ser uma transação atômica no servidor e que GET+POST por REST **não** serve. O backend não existe na integração atual (confirmação em `docs/EDITORIAL_WORDPRESS_PUBLISH_GATE.md`).
6. **O commit `83df620` não foi encontrado** em nenhum repositório da organização nem nos branches locais (busca por API do GitHub, `git log --all`, `git cat-file`). Os candidatos reais são `505702d` (integração CAS, **somente em branches não mergeados**) e `4d79395` (correção do contrato do registro assinado, mergeado via #137). A referência do pedido está provavelmente errada; não há como auditar `83df620`.

---

## B. Matriz de requisitos do layout

Evidências: `mkt_flow_p0/gate_v1_layout_nativo.php`, `..._template.php`, `..._css`, `..._js`, `tests/test_gate_v1_layout_nativo.{py,php}` e testes HTTP em produção.

| # | Requisito | Estado | Evidência / por quê |
|---|---|---|---|
| 1 | Interface em duas colunas | **PARCIAL** | CSS `.cxgv1nat-layout{display:grid;grid-template-columns:...}` (`gate_v1_layout_nativo.css:14`), mas o CSS retorna **404** na URL que o template enfileira. No navegador de produção não há duas colunas. |
| 2 | Lista de artigos | **PARCIAL** | `cxgv1nat_list_drafts()` (`...nativo.php:45-88`) e render em `..._template.php:69-89`. Limitada a **5** rascunhos (`:56`) e depende de `?post_id=` na URL (`:45-48`). |
| 3 | Miniaturas dos artigos | **IMPLEMENTADO** | `..._template.php:76-78` usa `thumbnail_url` com placeholder "Sem imagem"; `get_post_thumbnail_id()` em `...nativo.php:62-64`. Não depende do CSS para existir. |
| 4 | Preview completo do artigo | **PARCIAL** | `cxgv1nat_get_detail()` traz título, data e conteúdo (`...nativo.php:120-134`), mas o corpo tem `max-height:200px; overflow:auto` (`css:29`); não mostra imagem, subtítulo nem categorias no preview. Além disso o JS que faz o preview está com 404 em produção. |
| 5 | Navegação entre artigos | **IMPLEMENTADO** | `..._nativo.js:67-80` troca `?post_id=<novo>` e recarrega para renovar nonce/hash. Decisão de segurança documentada em `docs/patches/GATE_V1_CARREGAMENTO_PAINEL.md:53-60`. |
| 6 | Abas e organização visual | **PARCIAL** | 3 abas em `..._template.php:104-119` e lógica em `..._nativo.js:182-190`. Sem o JS carregando (404), as abas não respondem. |
| 7 | Botão APROVAR | **PARCIAL** | Existe como `APROVAR E PUBLICAR` (`..._template.php:124`). A ação real é o formulário nativo (`..._nativo.js:131-157`), que exige os 13 checks humanos. Não foi exercitado em produção; o JS falha no carregamento. |
| 8 | Botão REPROVAR | **PARCIAL** | `NÃO APROVAR` em `..._template.php:125`; handler em `..._template.php:151-185` com nonce e hash. Não exercitado em produção; depende do JS com 404. |
| 9 | Os 14 motivos de reprovação | **IMPLEMENTADO** | `cxgv1nat_rejection_reasons()` (`...nativo.php:140-157`) contém exatamente 14 chaves. Conferidas uma a uma; as mesmas 14 do PR #134. |
| 10 | Campo de justificativa adicional | **IMPLEMENTADO** | `..._template.php:133-134`; obrigatoriedade em `...nativo.php:263-265` e teste PHP "Reprovação sem justificativa bloqueia" (PASS). |
| 11 | Botão SALVAR RESPOSTA | **PARCIAL** | `..._template.php:136` e `..._nativo.js:127-180`. Começa `disabled`; depende do JS que não carrega em produção. |
| 12 | Persistência das decisões | **IMPLEMENTADO** | Aprovação grava `cxeg_review_` e `cxeg_quality_` via `cxeg_owner_approve()` (`...nativo.php:213-220`); reprovação grava `cxeg_review_` com `decision=rejected` (`:267-283`). Teste PHP "Histórico nativo preservado" PASS. |
| 13 | Feedback visual das operações | **PARCIAL** | `showMsg()` em `..._nativo.js:33-37`, com classes `ok`/`err` no CSS (`:48-50`). Não há indicador de carregamento. Em produção o JS não carrega. |
| 14 | Responsividade | **PARCIAL** | `@media(max-width:1050px)` em `css:51`. Não foi feita inspeção visual (sem sessão administrativa). CSS retorna 404 na URL enfileirada. |
| 15 | Estados de carregamento, erro e sucesso | **PARCIAL** | Erro/sucesso existem no JS; **estado de carregamento ausente** no layout mergeado (só existe no PR #134: "Carregando rascunhos..."). Nenhum estado foi visto em produção. |
| 16 | Compatibilidade com identidade visual ConexoTech | **PARCIAL** | CSS usa paleta genérica (`--p:#2256cc`, verde `#17683e`, vermelho `#b32d2e`) em `css:4-50`. Não há tokens/design system da marca nem captura que comprove alinhamento visual. |

**Contagem:** 5 IMPLEMENTADO · 11 PARCIAL · 0 AUSENTE.
**Interpretação honesta:** o layout foi **codificado**, mas **não está integralmente implementado em produção**. O defeito de caminho dos assets (item 1) derruba a maioria dos itens "PARCIAL".

---

## C. Auditoria funcional (fluxo completo)

| Etapa | Estado | Evidência |
|---|---|---|
| 1. Recebimento dos artigos pelo MKT-RSS | IMPLEMENTADO | `pipeline_rss.py`, `rss_queue_collect.py`, `wp_draft_staging.py`; resumo em `docs/RESUMO_CONEXO_OS_20261130.md:94-110`. |
| 2. Encaminhamento ao Gate V1 | PARCIAL | `cxgv1nat_list_drafts()` usa `cxgna_eligible_drafts()` (`...nativo.php:51-54`). A função é nativa do plugin, mas não foi possível ler o PHP instalado via HTTP para confirmar a presença dela. |
| 3. Exibição na interface | **NÃO COMPROVADO EM PRODUÇÃO** | HTML pode ser gerado pelo hook `admin_notices` (`...template.php:145`), mas não houve sessão administrativa para abrir `wp-admin/tools.php?page=conexo-owner-review&post_id=...`. Sem captura de tela. |
| 4. Abertura e leitura do preview | PARCIAL | Rota nativa `/conexo/v1/editorial/snapshot/{id}` existe em produção (GET no `/wp-json/`). O JS que a consome está 404 na URL enfileirada. |
| 5. Aprovação | PARCIAL (código pronto) | `cxgv1nat_approve()` valida hash, readiness, SEO e 13 checks (`...nativo.php:163-236`). 7 asserções PHP PASS. Não exercitado com artigo real. |
| 6. Reprovação | PARCIAL (código pronto) | `cxgv1nat_reject()` + handler `admin_init` (`...template.php:151-185`). 4 asserções PHP PASS. Não exercitado com artigo real. |
| 7. Seleção dos motivos | IMPLEMENTADO no código | 14 motivos; handler sanitiza com `sanitize_key` (`...template.php:173-174`). |
| 8. Registro da justificativa | IMPLEMENTADO no código | `sanitize_textarea_field` (`:175`), obrigatoriedade (`:176-178`). |
| 9. Salvamento da decisão | PARCIAL | Aprovação usa formulário nativo; reprovação usa `fetch` POST. Ambos dependem do JS em produção (404). |
| 10. Persistência e rastreabilidade | IMPLEMENTADO no código | `cxeg_review_{id}` com `snapshot_sha256`, `version_sha256`, `review_mode`, `decision_source` (`...nativo.php:268-283`). |
| 11. Retorno correto ao MKT-RSS | **PARCIAL / AUSENTE para rejeição** | Aprovações podem ser lidas pelo envelope `registry/{id}` (rota ativa). Para **rejeição não existe leitor no MKT-RSS**: busca por `cxeg_review_`, `rejection_reasons` e "fila de correção" em `mkt_flow_p0/`, `tools/` e `editorial_*.py` não retornou nenhum consumidor. |
| 12. Proteção contra duplicidade / alterações concorrentes | PARCIAL | Guarda do broker verifica certificado, registro assinado, E1/E2 e hash (`broker_revisor_guard.py`, `editorial_broker_transport.py`). Porém `editorial_atomic_transition.py:3-6` exige backend CAS atômico que **não existe na integração**. |

### Controles de segurança

| Controle | Estado | Evidência |
|---|---|---|
| HMAC do registro | Implementado no código; não exercitado com dado real | `cxeg_registry_read()` — `hash_hmac('sha256', $canonical, $key)` (`gate_v1_registry_route.php:193-198`); teste PHP "HMAC válido" PASS. Em produção: `registry/9906` anônimo = 401, autenticado (conta ID 4) = 403, OPTIONS = 200. |
| Chaves separadas | Implementado | `cxeg_registry_key()` exige ≥32 chars e distinta de `CONEXO_EDITORIAL_GATE_KEY` (`...:24-37`, `:183-187`). Ambas existem no `.env` local; a chave do servidor está em MU-plugin segundo `docs/EVIDENCIA_CHAVE_SERVIDOR_20261126.md` (documentação, não lida diretamente). |
| Snapshot / hash da versão | Implementado | `cxeg_snapshot()` + `cxeg_hash()` com `hash_equals()` em approve e reject (`...nativo.php:168-175`, `:247-254`); teste "Hash divergente bloqueia" PASS. |
| CAS / compare-and-swap | **AUSENTE na integração** | `editorial_atomic_transition.py:3-6` e `docs/EDITORIAL_WORDPRESS_PUBLISH_GATE.md`. O commit `505702d` que traz `gate_certified_publish.py` não está no master (`git merge-base --is-ancestor 505702d master` → falso). |
| Permissões e proteção de rotas | Implementado e verificado em produção | `cxeg_registry_permission()` (`gate_v1_registry_route.php:204-211`); OPTIONS/GET anônimo/autenticado conforme tabela acima. |
| Não publicação automática | Implementado | `cxgv1nat_approve()` usa `hold` como padrão e passa pelo destino nativo (`...nativo.php:219-223`); teste Python `test_sem_publicacao_automatica_no_aprovador` PASS. |

---

## D. Auditoria de integração

| Componente | Compatibilidade | Evidência / divergência |
|---|---|---|
| Gate V1 ↔ MKT-RSS | PARCIAL | Rota registrada em produção; guarda ligada ao broker (`editorial_broker_transport.py` importa `require_broker_review`, `build_registry_adapter` e as duas chaves). Falta parecer vigente e identidade autorizada. |
| Revisor Único | IMPLEMENTADO no código | PR #136 mergeado; `broker_revisor_guard.py` fail-closed; 3 arquivos de teste PASS agora. |
| Broker | IMPLEMENTADO no código | Guarda antes do único POST, E1/E2 obrigatórios, readback preservado. Testes `test_broker_ordem_seguranca.py` e `test_editorial_trusted_review.py` PASS. |
| ASVE | **PENDENTE no código vigente** | `docs/CLOSURE_RECORD_20261128.md:55` e `:80`: sidecar é produzido, mas o consumidor está na branch do PR #91 (`-site-conexotech`), draft/não mergeado. Instalado em produção não foi comprovado. |
| Score 0–100 | PARCIAL | Anexado ao parecer como diagnóstico; Gate não consome semanticamente (`CLOSURE_RECORD_20261128.md:56`). |
| Bot Redator | Fora do fluxo Gate | Repositório separado, validado em Linux conforme `CLOSURE_RECORD_20261128.md:41`; sem ligação direta com o layout. |
| Plugin WordPress | PARCIAL | Arquivos do PR #135 presentes em `/includes/` (HTTP 200 + hash normalizado idêntico). Boot confirmado apenas pela rota `registry` registrada; hook `admin_notices` não verificado. |
| Rotas REST | Divergência confirmada | Produção expõe `/conexo/v1/...` (inclusive `registry`, `snapshot`, `atomic-commit`). **Não** expõe `/cxgv1/v1/...` do PR #134 — prova de que o painel completo não está ativo. |
| Bootstrap / carregamento | Parcialmente verificado | `docs/EVIDENCIA_APLICACAO_PATCH_GATE_V1_20261126.md:19-25` registra 3 `require_once` aditivos; a rota ativa confirma pelo menos o `gate_v1_registry_route.php`. |
| Funcionalidades duplicadas | **Sim — risco alto** | PR #134 cria menu próprio, 4 rotas `cxgv1/v1` e gravação própria; PR #135 usa apenas mecanismos nativos. `tests/test_gate_v1_layout_nativo.py:25-38` prova que #135 NÃO duplica, mas #134 permanece aberto. |

**Preservação do MKT-RSS:** nenhuma alteração foi feita. As mudanças mergeadas (#135/#136/#137) são aditivas e os testes de regressão focada passaram. O risco de regressão vem de uma futura mesclagem do PR #134, não do estado atual.

---

## E. Auditoria do WordPress (quatro camadas)

| Camada | Resultado |
|---|---|
| Código existente no repositório | MKT-RSS contém **duas** implementações: a mergeada (`gate_v1_layout_nativo.*`, `gate_v1_registry_route.php`) e a do PR #134 (`gate_v1_painel_*`, aberta). Em `-site-conexotech/master` não há fonte do plugin — apenas o kit `ops/gate-provenance-rc10.5` (não instalável, segundo o próprio README via GitHub API). |
| Código no pacote do plugin | Não existe um pacote único versionado do plugin com o layout; existem documentos de patch (`docs/patches/GATE_V1_CARREGAMENTO_PAINEL.md`, `GATE_V1_REGISTRY_ASSINADO.md`) e o kit RC10.5. |
| Código efetivamente instalado | **PR #135 instalado.** Prova: `HTTP 200` para `/wp-content/plugins/conexo-editorial-gate/includes/gate_v1_layout_nativo.{css,js,php}` e `gate_v1_registry_route.php`; CSS e JS com **hash idêntico** ao arquivo do repo após normalizar CRLF→LF (4080 e 9361 bytes, conferem com `EVIDENCIA_APLICACAO_PATCH_GATE_V1_20261126.md`). **PR #134 não instalado**: `gate_v1_painel_aprovacao.{css,js}` → 404. |
| Código efetivamente ativo | Rota `registry/{id}` ativa e protegida (401/403/OPTIONS 200). Layout: não foi possível confirmar o hook `admin_notices` sem sessão administrativa; os assets que ele enfileira retornam 404. |
| Código disponível em produção | Mesmo do item "instalado". **Não é correto afirmar que o layout está publicado e funcionando** — falta a correção do caminho dos assets e a inspeção visual. |

**Comandos de reprodução da inspeção (somente GET):**

```powershell
# rotas registradas
$j = curl.exe -s https://conexotech.com.br/wp-json/ | ConvertFrom-Json
$j.routes.PSObject.Properties.Name | Where-Object { $_ -match 'conexo|editorial' }

# arquivos instalados
curl.exe -s -o NUL -w "%{http_code}" https://conexotech.com.br/wp-content/plugins/conexo-editorial-gate/includes/gate_v1_layout_nativo.css
curl.exe -s -o NUL -w "%{http_code}" https://conexotech.com.br/wp-content/plugins/conexo-editorial-gate/includes/mkt_flow_p0/gate_v1_layout_nativo.css

# identidade e proteção da rota (usa .env local, sem imprimir segredos)
curl.exe -s -u "$($envf['WP_USER']):$($envf['WP_APP_PASSWORD'])" "$($envf['WP_URL'])/wp-json/wp/v2/users/me"
curl.exe -s -o NUL -w "%{http_code}" -u "$pair" "$base/wp-json/conexo/v1/editorial/registry/9906"
```

---

## F. Auditoria dos testes

### Executados agora, no HEAD `efd329a` (todos PASS)

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
python -m pytest -q -p no:cacheprovider `
  tests/test_gate_v1_layout_nativo.py `
  tests/test_gate_v1_registry_contract.py `
  tests/test_gate_v1_registro_cross_language.py `
  tests/test_broker_revisor_guard.py `
  tests/test_broker_ordem_seguranca.py `
  tests/test_ciclo_editorial_validacao.py `
  tests/test_revisor_registry_e1e2.py `
  tests/test_integrated_closure_20261128.py `
  tests/test_editorial_gate_traceability.py
# resultado: 71 passed in 5.23s

php tests/test_gate_v1_layout_nativo.php     # PASS: 14 | FAIL: 0
php tests/test_gate_v1_registry_route.php    # PASS: 16 | FAIL: 0

php -l mkt_flow_p0/gate_v1_layout_nativo.php
php -l mkt_flow_p0/gate_v1_layout_nativo_template.php
php -l mkt_flow_p0/gate_v1_registry_route.php
# nenhum erro de sintaxe
```

O comando usou `-p no:cacheprovider` e `PYTHONDONTWRITEBYTECODE=1` para não criar arquivos. `git status --short` antes e depois não mostrou alterações em arquivos versionados.

### Resultados antigos — validade

| Resultado citado | Validade para esta versão |
|---|---|
| "Gate V1: 10 testes" | **Não serve.** Vem do PR #91 de `-site-conexotech`, SHA `491061f`/`3796bcf`, branch draft e não mergeada (`docs/PR_HOMOLOGATION_REPORT_20261128.md:7`). Não é o código do HEAD `efd329a`. |
| "Revisor/ASVE: 1 teste" | **Serve parcialmente.** O equivalente é `tests/test_integrated_closure_20261128.py`, executado agora dentro dos 71 testes PASS. Cobre a cadeia produtor→sidecar→consumidor sintético, não WordPress real. |
| "WordPress + Gate: 11/11 testes" | **Não localizado.** Busca por `11/11`, `11 de 11` e "onze testes" em `docs/` não encontrou registro com esse resultado. Não pode ser contabilizado. |
| "15 testes / 46 asserções do painel" | **Não serve para a versão instalada.** Vem do PR #134 (`gate_v1_painel_aprovacao`), que está aberto, em conflito e não instalado. |
| "20 testes Python / 14 asserções PHP do layout nativo" | **Serve.** O arquivo atual tem 20 funções de teste e o PHP imprimiu 14 asserções PASS. Obs.: `docs/FASE1_GATE_V1_LAYOUT_NATIVO_20261126.md:26-27` está desatualizado (diz 11/13). |
| E2E complementares, segurança e integridade | **Parcial.** Existem testes isolados de ordem da guarda, chaves distintas, HMAC, nonce e E1/E2. Não há E2E com WordPress efêmero, chave real e parecer humano (`CLOSURE_RECORD_20261128.md:67`). |

### Cenários ainda não cobertos

- Abertura real da página `wp-admin/tools.php?page=conexo-owner-review&post_id=...` com sessão de proprietário (nenhuma captura).
- Carregamento dos assets pelo navegador (está quebrado — provado por HTTP, mas não registrado em console de navegador).
- Aprovação e reprovação com artigo real, version-bound, com readback.
- Envelope `registry` válido consumido pelo `editorial_trusted_review.py` com chave real.
- Concorrência REST direta e falha parcial entre `wp_insert_post` e atualização de meta.
- Consumo do sidecar ASVE e do score 0–100 pelo plugin instalado.

---

## G. Pendências

### Críticas (bloqueiam o fechamento)

1. **Corrigir o caminho de enfileiramento CSS/JS.** Trocar `plugins_url('mkt_flow_p0/', __FILE__)` por `plugins_url('includes/', __FILE__)` (ou `plugin_dir_url(__FILE__)`) em `gate_v1_layout_nativo_template.php:23-25`, reenviar os arquivos ao local correto, fazer readback e confirmar HTTP 200 na URL que o navegador realmente pede.
2. **Escolher a fonte oficial do layout e encerrar a duplicata.** Manter o PR #135 (mergeado, instalado, sem lógica paralela) e fechar o PR #134 **sem merge**. Mesclar #134 reintroduziria rotas `cxgv1/v1` e gravação paralela.
3. **Obter parecer humano vigente e identidade autorizada.** Hoje `valid_for_current_version=false` para #9900/#9906/#9925 e a conta ID 4 recebe 403 na rota `registry`. É preciso um revisor/proprietário real ou o ator `mkt_rss` corretamente configurado em `cxeg_broker_authorized_actors`.
4. **Fechar o CAS atômico.** O backend `commit_if_unchanged` não existe na integração; é necessário o código do PR #91 (ou equivalente) com prova de exclusão mútua, nonce e idempotência no servidor — sem publicar.
5. **Esclarecer o commit `83df620`.** Não existe. Confirmar com o proprietário se o pretendido era `505702d` (CAS, não mergeado) ou `4d79395` (contrato do registro assinado, mergeado). Sem isso, o item "correção do contrato CAS" da auditoria não tem evidência auditável.

### Altas

6. Exercitar o envelope `{record, signature}` com dados reais e validá-lo em `editorial_trusted_review.verify_independent_review()`.
7. Integrar ao plugin instalado o consumidor do sidecar ASVE e decidir (com o proprietário) se o score 0–100 será consumido — ele hoje é apenas diagnóstico.
8. Criar o retorno das **rejeições** ao MKT-RSS; hoje não há nenhum leitor de `rejection_reasons` no motor.
9. Fazer inspeção visual e funcional em ambiente isolado (ou sessão administrativa autorizada) com capturas de tela das duas colunas, abas, 14 motivos e botões.
10. Corrigir a ausência de estado de carregamento no layout mergeado.
11. Garantir que o layout renderize mesmo quando a página é aberta sem `?post_id=` (hoje `...template.php:45-48` retorna silenciosamente).
12. Repetir a suíte completa no SHA final e tratar/classificar as 8 falhas de limpeza de temporário no Windows registradas em `CLOSURE_RECORD_20261128.md:39`.

### Médias

13. Atualizar `docs/FASE1_GATE_V1_LAYOUT_NATIVO_20261126.md` (11/13 → 20/14) e os documentos que ainda dizem "patch não aplicado", hoje contraditos pelo readback de 26/11.
14. Validar alinhamento com a identidade visual ConexoTech (tokens de cor/tipografia) ou registrar que a paleta genérica foi aceita.
15. Limpar arquivos inofensivos deixados no servidor (`teste_upload.txt`, `=true`) conforme `docs/EVIDENCIA_CHAVE_SERVIDOR_20261126.md:30-37` — depende de autorização de escrita.
16. Tornar o plugin reproduzível: PR #91 (`-site-conexotech`) e PR #142 (MKT-RSS) continuam draft, sem merge.

### Baixas

17. Nomenclatura: o botão diz `APROVAR E PUBLICAR` embora o destino padrão seja `hold` (não publica). Ajustar texto para evitar expectativa errada.
18. A troca de artigo recarrega a página inteira; é uma decisão de segurança documentada, mas deve ser comunicada ao usuário.
19. Registrar a versão exata do plugin instalado (RC10.4 + patches) em local verificável, em vez de depender de documentos soltos.

---

## H. Dependências (o que resolve antes de cada etapa)

| Etapa | Dependência |
|---|---|
| Corrigir assets | Autorização para editar/enviar arquivos do plugin instalado; readback autenticado. |
| Exercitar guarda real | Parecer humano vigente vinculado ao hash; identidade `owner` ou ator `mkt_rss`; chaves já provisionadas. |
| Fechar CAS | Código do PR #91 ou equivalente + testes concorrentes + autorização de instalação em ambiente isolado. |
| Inspeção visual | Sessão administrativa autorizada ou WordPress efêmero; nenhuma captura existe hoje. |
| Integrar ASVE/score | Decisão do proprietário sobre limiar e consumo semântico; merge/instalação do consumidor. |
| Retorno de rejeição | Definição do contrato de leitura pelo MKT-RSS (não há consumidor hoje). |
| Homologação final | Todos os itens críticos fechados + suíte repetida no SHA final + versão de produção identificada. |

---

## I. Plano de fechamento (mínimo, sem reconstruir o que já existe)

1. **Congelar a decisão arquitetural:** layout oficial = PR #135. Não mesclar PR #134; registrá-lo como substituído.
2. **Uma linha no template** para corrigir `plugins_url`; reenviar CSS/JS ao destino que o navegador pede; provar com GET 200 e hash.
3. **Configurar identidade de leitura:** confirmar quem é `CXEG_OWNER_REVIEWER_ID` / ator `mkt_rss`; repetir GET autenticado na rota `registry` até obter 200 com `{record, signature}` — usando um parecer humano real de um rascunho de teste.
4. **Exercitar o fluxo completo em ambiente isolado** (sem publicar): rascunho → parecer → aprovação/reprovação → registry assinado → guarda do broker → readback. Registrar logs e capturas.
5. **Ativar/validar o CAS atômico** já escrito no PR #91, com testes de concorrência e falha parcial. Não criar uma segunda implementação.
6. **Repetir os testes focados no SHA final** (71 Python + 30 PHP já passam no SHA atual) e a suíte completa, classificando as falhas de ambiente do Windows.
7. **Homologação final explícita do proprietário**, com a versão de produção nomeada (SHA do plugin + SHA do motor). Só depois disso considerar publicação — que continua exigindo autorização separada.

---

## J. Critérios de aceite (objetivos)

O Gate V1 poderá ser considerado concluído **somente quando**:

1. As 16 linhas da matriz B estiverem `IMPLEMENTADO` em produção, com pelo menos: duas colunas visíveis, preview lendo o artigo, abas respondendo, 14 motivos, justificativa obrigatória, SALVAR RESPOSTA funcionando e persistindo.
2. `GET` nas URLs de CSS e JS enfileiradas pelo template retornar **200** e o conteúdo for igual ao do repositório.
3. Houver **captura de tela** da página `conexo-owner-review` em ambiente homologado, com o cabeçalho "Revisão editorial — layout nativo".
4. Aprovação e reprovação tiverem sido executadas em artigo de teste com hash travado, com readback do `cxeg_review_{id}`.
5. `GET /wp-json/conexo/v1/editorial/registry/{id}` com identidade autorizada devolver `{record, signature}` e esse envelope for aceito por `verify_independent_review()` com a chave real.
6. O backend CAS atômico estiver instalado e provado contra dupla submissão e alteração concorrente.
7. Os testes do SHA final estiverem verdes (ou com falhas de ambiente classificadas e aceitas) e os números antigos não forem mais usados como prova.
8. A versão de produção estiver identificada (SHA do plugin instalado + SHA do MKT-RSS) e a homologação final estiver registrada pelo proprietário.
9. O PR #134 estiver fechado sem merge (ou formalmente substituído), eliminando a duplicidade.

---

## K. Riscos

| Tipo | Risco | Mitigação |
|---|---|---|
| Regressão | Mesclar o PR #134 traz REST paralela, menu próprio e gravação duplicada; pode sobrescrever decisões nativas. | Fechar #134 sem merge; manter #135 como fonte única. |
| Regressão | Alterar o bootstrap do plugin para corrigir o layout pode quebrar rotas já ativas. | Mudança mínima (uma linha no template), backup do arquivo atual, readback antes/depois. |
| Incompatibilidade | O template usa `.cx10-detail form` para achar o formulário nativo; se o core instalado mudou de classe, a aprovação não encontra o form. | Verificar a classe no core instalado antes de executar; não editar o core. |
| Incompatibilidade | `cxgna_eligible_drafts()` pode não existir na versão instalada; a lista ficaria vazia. | Confirmar a função no plugin instalado; se ausente, adaptar o layout — **sem** criar nova fila. |
| Segurança | Conceder papel de proprietário à conta de serviço para destravar a rota registry enfraqueceria a separação de identidades. | Usar identidade humana real ou configurar explicitamente o ator `mkt_rss` com consentimento registrado; nunca elevar `bot-editor`. |
| Segurança | Publicar com parecer `review_mode=owner` pode violar a regra de independência em certos fluxos. | `cxeg_registry_build_record()` já rejeita owner no modo `independent` (`gate_v1_registry_route.php:131-138`); não alterar essa guarda. |
| Impacto no MKT-RSS | A guarda do broker é fail-closed; enquanto não houver registro assinado válido, **nenhuma publicação passa**. Isso é correto, mas impede o fluxo. | Não desativar a guarda. Provisionar parecer e identidade antes de tentar publicar. |
| Impacto no MKT-RSS | Rejeições não retornam ao motor; o artigo pode ficar preso sem correção. | Implementar leitura de `rejection_reasons` antes de declarar o ciclo fechado. |
| Evidência | Afirmar "layout publicado" sem captura e sem assets carregando seria falso. | Manter o estado como "instalado, mas não utilizável"; só mudar após os critérios de aceite. |

---

## L. Resposta final ao solicitante

1. **O que está efetivamente concluído:** os três PRs (#135, #136, #137) estão mergeados; a lógica nativa de aprovação/reprovação, os 14 motivos, a guarda do Revisor Único no broker e a rota de registro assinado existem e passam 71 testes Python + 30 asserções PHP agora. Os arquivos do PR #135 estão fisicamente no plugin de produção e a rota `registry` está ativa e protegida.
2. **O que falta para fechar:** corrigir o caminho dos CSS/JS (que hoje dão 404), escolher #135 e fechar #134, obter parecer humano vigente + identidade autorizada, exercitar o envelope assinado com dados reais, fechar o CAS atômico, integrar ASVE/score, criar o retorno das rejeições ao MKT-RSS, capturar a tela e repetir os testes no SHA final.
3. **Primeira pendência a resolver:** **o caminho de enfileiramento dos assets** (`mkt_flow_p0/` → `includes/`). É a correção de menor esforço e maior impacto: sem ela o layout simplesmente não funciona no navegador.
4. **Ações que exigem autorização:** editar/enviar arquivos do plugin instalado; configurar identidade/papel na rota `registry`; instalar o backend CAS; mesclar ou fechar PRs; ativar rotas; executar publicação; limpar arquivos no servidor. Nenhuma foi feita nesta auditoria.
5. **O layout solicitado foi integralmente implementado? Não.** No código, a maioria dos requisitos existe (5 IMPLEMENTADO, 11 PARCIAL). Em produção, **não**: o CSS/JS retornam 404 na URL que o template usa, o preview é limitado, não há estado de carregamento, não há captura visual e a identidade ConexoTech não foi comprovada. O painel **completo** que corresponde ao pedido está no PR #134 — aberto, em conflito e não instalado.

**Prioridade:** concluir com o menor retrabalho preservando Conexo OS e MKT-RSS = manter #135, corrigir uma linha do template, não mesclar #134, não desativar a guarda fail-closed e não tocar em produção sem autorização explícita.
