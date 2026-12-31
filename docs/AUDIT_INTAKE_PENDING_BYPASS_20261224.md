# Auditoria do incidente — rascunhos criados sem auditoria via bypass pendente

Data: 24/12/2026 · Autor da investigação: agente OpenCode (sessão de análise) ·
Solicitante: proprietário Reinaldo Mendes.

Este documento substitui o registro vazio criado em 24/12 pela sessão anterior
(arquivo existed com 0 linhas). Segue a Política de Desburocratização
(22/12/2026): resultado, limite honesto, próximo passo.

---

## 1. Resultado (o que aconteceu)

Dois artigos foram gravados como rascunho no WordPress **sem auditoria anexada
ao recibo**, por desvio do fluxo canônico:

| Artigo | Post WP | Evidência |
|---|---|---|
| evergreen-camera-50mp-2026-12-22-v5 ("Por que 50 MP não garantem…") | #10027 | `intake-pipeline-out/wordpress.json` (canônico bloqueado), `wordpress_pendente.json` (criado), `wordpress_pendente_v6.json` (reutilizado + recibo gravado) |
| huawei-supercomputador-rio-2026-12-23-v2 | #10034 | `intake-pipeline-out/huawei-supercomputador-rio-2026-12-23-v2/wordpress.json` (criado via `wp_rest_pendente`; `recibo_meta: "falhou: chave do Gate ausente no ambiente"`) |

No caso #10027 o recibo assinado existe mas declara `auditoria_sha256=""`
(nenhuma auditoria anexada) e 25 pendências. No caso #10034 nem o recibo foi
assinado (chave do Gate ausente no ambiente daquela sessão): o rascunho está
no site **sem nenhum registro assinado**.

Nenhum dos dois pode ser aprovado/publicado como está. Nenhum foi publicado.

## 2. Causa raiz (verificada em código e artefatos)

Não foi "a auditoria quebrou". A auditoria **não chegou a ser anexada** e o
fluxo permitiu — em duas ocasiões — gravar o rascunho por outro caminho.
Causas, da mais estrutural à mais operacional:

### R1. O fluxo único não é único na execução: há três rotas de escrita
- Transporte canônico assinado (`editorial_transport.publish_package`).
- REST cru de rascunho pendente (`intake_wordpress._criar_rascunho_pendente`,
  flag `--permitir-pendente`).
- Checklist de release local (`intake_release`) — terceira noção de "Gate".

A auditoria de 22/12 (`AUDITORIA_MOTOR_CONTEUDO_20261222.md`, seção
"Gargalos e bloqueios") já registrava isso: "Múltiplas rotas de escrita… Três
noções de 'Gate'". O incidente de 22–23/12 é essa falha prevista acontecendo.

### R2. Nenhuma rota de escrita exige relatório de auditoria (lacuna de fiação)
- `intake_pipeline.run()` roda auditor+corretor (`correct()`), mas o
  subprocess que chama `mkt_flow_p0.intake_wordpress` **não passa
  `--review-report`**. Mesmo um pipeline perfeito produz recibo com
  `auditoria_sha256=""`.
- O MCP (`intake_mcp.py`) tem `audit_article` (marca AUDITED) mas **não tem
  ferramenta de escrita** — `draft_plan` é só dry-run. A única rota de escrita
  é a CLI `intake_wordpress`, cujo `--permitir-pendente` cria rascunho com
  bloqueios de conteúdo aceitos.
- Consequência: não existe caminho ferramenta-a-ferramenta que "audite e só
  então escreva com recibo auditado". O desvio é um comando de distância.

### R3. O caminho canônico bloqueia por mismatch intake → núcleo (o gatilho)
`wordpress.json` (#10027) mostra o gate canônico barrando com erros de schema
e conteúdo: "schema_version inválida; hash da versão divergente;
payload.title/author/genre/durability/audience/question/contribution/
brazil_context/disclosure exige texto; …; prontidão exige schema
editorial-workflow/2; migrar metadados antigos; mapear alegações às evidências;
apuração sem fontes…". Ou seja: o pacote que o intake monta não atendia ao
schema `editorial-workflow/2` do núcleo pinado por hash na época da execução
(a auditoria de 22/12 já apontava que `brief.question/contribution/
brazil_context` não existem no contrato do intake e caem em "não informado";
e que o núcleo exige alegação amarrada a evidência — daí os blocos "alegação
não conferida: c1…c11"). Com o canônico bloqueado, a tentação estrutural é o
bypass — e ele existe, é suportado por código e por teste
(`tests/test_intake_wordpress.py::test_modo_pendente_*`).

### R4. Ambiente não é fixado por execução (deriva entre sessões/modelos)
- `CONEXO_EDITORIAL_GATE_KEY` **não está no `.env` atual**; a gravação do
  recibo do #10034 falhou por isso ("chave do Gate ausente no ambiente"),
  enquanto o recibo do #10027 foi assinado — ou seja, a sessão de 22/12 tinha
  a chave no ambiente e a de 23/12 não tinha. Comportamento muda conforme a
  sessão que executa.
- O job do MCP referencia `intake_path` em workspace temporário
  (`…\Temp\opencode\mkt-rss-base\…`) e `draft_path` em
  `primeira-geracao-local/v5`; os artefatos chegou ao repositório por cópia
  posterior (mesmo carimbo 23/12 08:55:03). O banco usado é `mcp_jobs.db`,
  enquanto o padrão do código é `intake_jobs.db` — outra deriva de ambiente.
- Isso é a resposta objetiva ao "está acontecendo isto após a troca de
  modelos": **o modelo gerador não quebrou o mecanismo** (geração e lint
  funcionaram). O que muda entre sessões é o ambiente e a improvisação de
  quem executa: cada sessão/modelo diante de um canônico bloqueado escolhe
  um caminho diferente, porque o código permite e nada registra a escolha.

### R5. O desvio não deixa rastro na fonte única de verdade
`intake-pipeline-out/ledger.jsonl` do caso camera tem **um único evento**
(GENERATED). Não há evento de auditoria (rodada ou ausente), nem de bypass.
O job parou em `LINTED` com `auditor_json=null`. Sem rastro, auditoria futura
não distingue "auditoria falhou" de "auditoria nunca foi chamada".

### R6. A UI do Gate mascarou o estado
O painel mostrou "Recibo assinado do motor: válido" + apenas c1–c8. O recibo
real tinha `auditoria_sha256=""` e 25 pendências. Assinatura válida ≠ artigo
auditado/pronto. (Correção é no plugin `-site-conexotech`, repo separado.)

### Observação menor já corrigida
O linter do job #10027 registrou `estrutura.placeholder` como BLOCKER
(evidence "todo" — falso positivo com a palavra portuguesa "todo" em "entregar
todo o seu potencial"). O código atual já trata placeholder como WARN, conforme
a tabela da Política de Desburocratização (commit e9590ab, 23/12). Vale
confirmar se o regex `\bTODO\b` ainda pode casar com texto português em outro
contexto.

## 3. Limite honesto (o que não dá para provar pelos artefatos)

- Qual versão exata do código e qual `core_root` cada execução usou (os
  artefatos não registram). A sequência canônico-bloqueado → pendente é
  comprovada; o pareamento exato código↔execução, não.
- A intenção de quem/sessão escolheu o bypass (não fica registrado — e agora
  R2/R5 mostram que ela estava a um comando de distância).
- Se o mismatch canônico (#10027) já foi totalmente resolvido pelo código
  atual: `pacote_canonico_intake` hoje preenche os campos que antes faltavam,
  mas **não há teste de contrato** que garanta que o pacote do intake passa
  `diagnosticar_pacote(for_staging=True)` no núcleo pinado. Sem esse teste, a
  recorrência do bloqueio canônico (e do bypass) não está impedida.

## 4. Correções recomendadas (proporcionais, uma por PR)

**PR 1 — Fechar o furo sem mudar o conceito de rascunho candidato (recomendado):**
1. `criar_rascunho_intake(execute=True)`: exigir `review_report` (dict válido
   do auditor) em **qualquer** escrita. Sem ele → `acao=bloqueado,
   motivo=auditoria_ausente` (fail-closed). Vale para as duas rotas
   (canônica e pendente).
2. `intake_pipeline.run()`: passar `--review-report` com o relatório de
   `correct()` na chamada ao `intake_wordpress`.
3. `--permitir-pendente`: manter como rota de **rascunho candidato privado**
   (conceito já sanccionado no AGENTS.md), mas com recibo sempre auditado
   (`auditoria_sha256` preenchido) e estado explícito
   (`auditado=true/false`, `via=wp_rest_pendente`); nunca como "pronto para
   Gate". Alternativa mais estrita (decisão do proprietário): remover a flag
   e deixar o pendente só em dry-run/diagnóstico.
4. Ledger/DB: gravar eventos `AUDIT_PASSED` / `AUDIT_FAILED` /
   `AUDIT_MISSING` / `BYPASS_PENDENTE`; promover job sem `AUDIT_*` é bloqueado.
5. Testes de regressão: sem `review_report` + execute ⇒ bloqueado, nada grava;
   com relatório mas BLOCKER factual ⇒ não promote; bypass não produz artefato
   apresentável como pronto.

**PR 2 — Fazer o canônico funcionar de novo (remove o gatilho do bypass):**
- Corrigir `pacote_canonico_intake`/contrato intake para o schema
  `editorial-workflow/2` do núcleo pinado (mapear `question/contribution/
  brazil_context` a campos reais do intake; amarrar claims a evidência no
  formato que o núcleo exige).
- Teste de contrato: pacote montado pelo intake ⇒ `diagnosticar_pacote(...,
  for_staging=True)` sem `errors` no núcleo pinado; bloqueios de conteúdo
  aparecem só como `blockers`.

**PR 3 — Ambiente fixo e fail-fast (antes de gastar token):**
- Preflight no início do pipeline/MCP: `CONEXO_EDITORIAL_GATE_KEY` (≥32
  bytes), `CONEXO_CORE` válido com lock, caminho do DB único, raiz do repo.
  Ausente ⇒ parar com mensagem clara, nunca no meio do fluxo.
- Executar sempre a partir da raiz do repositório (o `intake_path` em Temp é
  sintoma deworkspace descartável).

**Fora deste repo (plugin `-site-conexotech`):**
- UI do Gate: recibo com `auditoria_sha256` vazio ou pendências bloqueadoras
  deve exibir "recibo íntegro, NÃO AUDITADO, NÃO PRONTO" — nunca "válido" em
  verde — e listar **todas** as pendências do recibo (25, não 8).

**Operacional imediato (sem código):**
- Tratar #10027 e #10034 como rascunhos inválidos para aprovação. Não
  publicar. Reprocessar cada um pelo fluxo único corrigido (auditoria anexada,
  claims conferidas, imagens com visual check, aceite humano na versão nova).

## 5. Resolução implementada — 27/12/2026

O proprietário orientou "siga a recomendação": implementada a **variante B**
(rascunho candidato privado auditado), preservando o conceito já sancionado de
"rascunhos candidatos pendentes" (AGENTS.md) e a política de 22/12 ("depois
disso vai ao Gate como está"). Branch: `fix/intake-auditoria-obrigatoria-20261227`.

**Houve uma implementação parcial prévia no working tree** (26/12, 17h11, não
commitada, patch preservado em `%TEMP%\opencode\wip_intake_fluxo_unico_20261226.patch`).
Ela seguia a variante estrita (A: bypass desativado + auditoria PASS obrigatória
para escrever) e tinha dois problemas: (1) corrompia a codificação dos dados de
teste novos (`alega??o n?o conferida`); (2) o pré-check canônico bloqueava em
*qualquer* pendência, inclusive o aceite humano — que é pendente **por desenho**
no stage — o que, com o bypass desativado, tornava o fluxo incapaz de gravar
qualquer coisa. Além disso, a investigação do validador do núcleo pinado
(`conexo-os@b485d91`, checkout conferido com `editorial_core.lock.json`) mostrou
que o staging canônico de um pacote intake é **impossível por desenho**: o
núcleo exige registros completos de processo (claims PASS, keyword_research,
process_steps, substantive_review, revisão separada de 10 critérios, visual_check
de imagens) que o intake honestamente não produz e não pode fabricar
(`pacote_canonico_rss.py`: "campos que exigem apuração/revisão humana NUNCA são
fabricados"). Ou seja: a variante A equivaleria a nunca mais entregar rascunho
de intake ao WordPress. A WIP foi preservada onde correta (validação de
presença da auditoria, `AUDITED_PASSED/AUDITED_FAILED` no MCP) e corrigida onde
necessário.

### O que mudou (PR 1+3: código; PR 2: contrato)

- **Auditoria obrigatória e validada em qualquer escrita** (`intake_wordpress.py`):
  `execute=True` sem relatório válido ⇒ bloqueado antes de qualquer side
  effect (`auditoria_ausente`, `auditoria_schema_invalido`,
  `auditoria_invalida_sem_provedor`, `auditoria_mesmo_provedor`,
  `auditoria_counts_invalido`/`auditoria_counts_divergentes`,
  `auditoria_findings_invalido`, `auditoria_fingerprint_invalido`/
  `auditoria_fingerprint_divergente`, `auditoria_gate_eligible_invalido`).
  O relatório precisa ter schema `conexo-draft-review/1`, `counts` coerentes
  com `findings`, fingerprint igual ao da versão atual (`lint_draft(markdown,
  pkg)`) e provedor diferente do redator (`writer_provider` /
  `auditor_equals_writer`). Auditoria **reprovada não bloqueia mais a
  escrita**: vira candidato com `audit_status=failed` e pendência declarada
  como PRIMEIRA pendência do recibo assinado (o contrato `conexo-receipt/1`
  é fixo e verificado pelo plugin do Gate; `audit_status` fica no recibo
  local + ledger, não no corpo assinado).
- **Chave do Gate validada (≥32 bytes) e recibo assinado ANTES do post**:
  `gate_key_ausente` / `gate_key_curta` bloqueiam antes de qualquer HTTP, e o
  recibo (cujos campos não dependem de `post_id`) é assinado antes de criar
  o rascunho. Corrige o padrão do #10034 (post gravado, assinatura falhou
  depois, post sem recibo). Se a gravação da meta falhar depois do post, a
  ação vira `falha_recibo` (exit ≠ 0) e o ledger registra
  `CANDIDATO_RECIBO_FALHOU`/`CANONICO_RECIBO_FALHOU` com o `post_id` — nunca
  sucesso silencioso. Falha de readback do candidato registra
  `CANDIDATO_FALHA` com o `post_id` criado.
- **Rota de candidato auditada** (ex-`--permitir-pendente`): pacote estrutural
  válido + pendências de processo ⇒ rascunho privado com recibo assinado
  (`auditoria_sha256` sempre preenchido), `via=wp_rest_pendente`,
  `candidato=true`, `audit_status`, e evento `CANDIDATO_PENDENTE` /
  `CANDIDATO_REUTILIZADO` no ledger. Sem a flag ⇒ bloqueio com a lista de
  pendências. Erros estruturais ⇒ nunca escreve (`schema_invalido`).
- **Reprocessamento da mesma versão** (28/12): rascunho existente com o mesmo
  slug só é atualizado (`rascunho_pendente_atualizado`, evento
  `CANDIDATO_ATUALIZADO`) quando está em `draft` e tem recibo assinado válido
  com a mesma `idempotency_key`; sem essa prova de posse, falha fechado como
  `versao do rascunho divergente` registrando o `post_id` sem escrever
  (`escreveu=false`). Atualização tem readback e recibo novo por cima do
  mesmo post, preservando o histórico de revisões do WordPress.
- **Tolerância ao aceite humano no pré-check canônico** (`stage_blockers` em
  `diagnosticar_pacote`): só-human_pending ⇒ transporte canônico assinado
  (como `publish_package` já faz em stage/draft). Corrigido o bug da WIP.
- **Pipeline anexa a auditoria** (`intake_pipeline.py`): grava `auditor.json`,
  registra `AUDIT_PASSED`/`AUDIT_FAILED`/`AUDIT_MISSING` no ledger (com o
  mesmo `auditoria_sha256` do recibo) e chama o `intake_wordpress` com
  `--review-report`, `--ledger` e `--permitir-pendente`. Exit 0 = fluxo
  completo rodou; `gate_ready`/`audit_status` são dados, não código de saída
  (candidato entregue com pendências é sucesso operacional — o Gate humano
  decide o resto). Se `correct()` falhar (provedor indisponível etc.), o
  ledger registra `AUDIT_MISSING` com `markdown_path` e `wp_write=false`, o
  rascunho gerado permanece preservado localmente e NADA é escrito no
  WordPress: sem relatório real, a variante B não grava; repetir a auditoria
  depois, nunca transformar falha em PASS.
- **Preflight de ambiente antes de gastar token** (PR 3):
  `WP_URL` (allowlist do WordPress), `WP_USER`, `WP_APP_PASSWORD`,
  `CONEXO_CORE` (diretório com TODOS os arquivos do
  `editorial_core.lock.json` presentes e com hash correto),
  `CONEXO_ACTOR_ID`, `CONEXO_EDITORIAL_GATE_KEY` (≥32 bytes) — falta ou
  diverge alguma coisa, o pipeline para com mensagem clara. Corrige a deriva
  entre sessões (chave presente numa, ausente noutra). As CLIs carregam o
  `.env` local (cofre central + raiz do repo) com `override=False`, sem
  sobrescrever o ambiente exportado.
- **Auditoria não finge revisão separada**: o relatório pre-Gate não entra mais
  em `reviews[]` do pacote canônico (não é a revisão de 10 critérios do núcleo;
  anexá-la virava PASS genérico disfarçado). O recibo assinado leva o hash
  (`auditoria_sha256`); o relatório completo fica no `auditor.json` e no
  ledger locais — não é enviado como conteúdo para o WordPress.
- **MCP**: `audit_article` registra `AUDITED_PASSED`/`AUDITED_FAILED` (WIP,
  preservado); `intake_jobs.STATUS` atualizado.
- **Contrato com o núcleo pinado** (PR 2, `tests/test_intake_contrato_nucleo.py`):
  o pacote montado pelo intake não pode ter erros estruturais no validador real
  (o sintoma do #10027 foi lista de erros de schema no gate canônico — pacote
  legado de fallback avaliado em vez do `editorial-workflow/2`); pendências
  honestas só como blockers. Teste pula automaticamente onde o núcleo
  pinado não está disponível; nesta máquina rodou contra o checkout que confere
  com o lock.

### Testes

- `tests/test_intake_wordpress.py` + `tests/test_intake_pipeline.py` +
  `tests/test_intake_contrato_nucleo.py`: 40 passed (inclui regressões de
  chave curta, relatório sem schema/fingerprint/provedor diferente, falha de
  assinatura antes do post, falha de meta como `falha_recibo`, ledger de
  falha com `post_id`, preflight de lock do núcleo e atualização controlada
  de rascunho divergente só com recibo assinado válido).
- Suíte intake completa (14 arquivos): 164 passed.
- Transporte/recibo/staging (`test_conexo_receipt`, `test_editorial_transport`,
  `test_wp_draft_staging`, broker, assessment, seo safety, pacote canônico):
  52 passed, 3 skip.
- Smoke CLI dry-run do pacote do incidente: exit 0, `publication_authorized=false`.

### Ainda pendente / limites honestos (não cobre este PR)

1. **Plugin do Gate** (repo `-site-conexotech`): correção de código mesclada
   em 28/12 via PR #104 (`4942f4e`) e **instalada no WordPress via SSH em
   29/12** (PR #105, `d1851fc`) — `cxgna_signed_receipt` expõe
   `auditoria_sha256`/`auditado`/`pronto`, `cxgna_draft_readiness` bloqueia
   recibo sem auditoria ou com pendências, e o painel lista todas as
   pendências sem "válido" em verde. Backup prévio e hashes conferidos por
   releitura; fixture de drift sincronizado
   (`docs/DRIFT_PAINEL_RECIBO_HONESTO_20261228.md` naquele repo).
2. **Bloqueios factuais do #10034** (valores R$ 1,2 bi / R$ 1,276 bi,
   fornecedor e papéis Huawei/iFlytek, capacidade/acesso): o rascunho
   recebeu recibo assinado e auditoria real em 28/12 (`audit_status=failed`),
   mas segue pendente de apuração humana e não está pronto para Gate ou
   publicação. #10027 também segue pendente de Gate humano; nada foi
   publicado.
3. **MISMATCH de origem conhecido**: o contrato intake aceita
   `origin_kind=EXTERNAL_RESEARCH`, mas o transporte assinado só aceita
   RSS_LIVE/QUEUED_RSS/ORIGINAL_TOPIC/PRODUCT_DATA (Cláusula Pétrea). Isso
   reforça que intake nunca passa pelo canônico — decisão sobre o kind é do
   proprietário; o transporte não foi alterado.
4. **Rota candidata é a via real do intake**: o núcleo pinado bloqueia o
   staging canônico de um pacote intake honesto (exige registros de processo
   que o intake não pode fabricar), então `--permitir-pendente` é o caminho
   padrão na prática. A rota REST crua grava o rascunho privado com o recibo
   assinado (`_cxeg_signed_receipt`, contendo `auditoria_sha256` e
   `package_sha256`), mas não envia ao post a metadata `producer=mkt_rss` /
   `origin.kind` / `content_sha256` da Cláusula Pétrea. Decisão pendente do
   proprietário sobre como aplicar essa cláusula ao rascunho candidato; o
   transporte canônico e o núcleo pinado não foram alterados.
5. **Falha do provedor auditor não gera rascunho**: a variante B proíbe
   escrever sem relatório real. O rascunho local é preservado, o ledger
   registra `AUDIT_MISSING`/`wp_write=false`, e a operação para até uma nova
   auditoria; isso não é um PASS nem um rascunho pendente no WordPress.
6. Push/merge: PR #191 mesclado na `master` (`37bddbf`) em 28/12/2026; os registros posteriores de reprocessamento ficam apenas neste documento local.

## Reprocessamento executado (2026-12-27)

- Auditoria Groq inicial (mesmo provedor do redator): FAIL com 2 BLOCKER (nota-tarefa no intake; typo real 1 pólo na tabela do Huawei).
- Correções: typo para 1 polegada em primeira-geracao-local/v5/evergreen-camera-50mp-2026-12-22-v5.md; pending_items zerados em pautas/inbox/evergreen-camera-v5.intake.json (nota já cumprida; human_gate_required mantido).
- Auditoria independente OpenRouter (nemotron-3.5-super-vl:free, max_tokens=16000): PASS, gate_eligible=true, 0 BLOCKER, 13 WARN, 1 INFO. Relatório: intake-pipeline-out/evergreen-camera-50mp-2026-12-22-v5.audit.json (vision não executado: WARN registrado).
- Diagnóstico canônico (core temp/opencode/conexo-core-b485, lock b485d910 MATCH): errors=0, blockers 25 -> 24. Restam evidências de processo (claims c1-c11, keyword PASS, corrections/review PASS estruturados, visual_check x5, revisão substantiva localizada, evergreen) que não devem ser fabricadas.
- Tentativa de execução pelo fluxo único em 27/12: bloqueado fail-closed gate_key_ausente (CONEXO_EDITORIAL_GATE_KEY + CONEXO_ACTOR_ID ausentes naquele ambiente), escreveu=false, nenhuma escrita no WP. Registro: intake-pipeline-out/evergreen-camera-50mp-2026-12-22-v5.execucao.json.
- **Execução real em 28/12**: chave localizada no `.env` raiz (64 bytes), `CONEXO_ACTOR_ID=4` (mesmo autor do post) e `CONEXO_CORE` no checkout pinado b485d910 com lock conferido. A primeira tentativa bloqueou em `versao do rascunho divergente` porque #10027 continha a versão antiga; implementada a atualização controlada da mesma versão (exige recibo assinado válido da mesma `idempotency_key`). Repetição atualizou o post #10027 (`acao=rascunho_pendente_atualizado`, `recibo_meta=gravado`, evento `CANDIDATO_ATUALIZADO` no ledger).
- **Readback autenticado do #10027 (28/12)**: status `draft`, slug `evergreen-camera-50mp-2026-12-22-v5-b0cbd70d315f`, conteúdo HTML idêntico ao draft corrigido, `version_sha256=8b963503...`, `auditoria_sha256` igual ao hash do `audit.json`, assinatura do recibo válida com a chave do Gate e 24 pendências. Nada publicado; aprovação humana continua pendente e #10027 não é "pronto para Gate".
- Testes focados: 40 passed (wordpress/pipeline/contrato_nucleo); suíte intake 164 passed.
- PR #191 (merge `37bddbf`) aprovado e mesclado na `master` pelo proprietário em 28/12/2026.

## Execução com credenciais completas (2026-12-28)

- Fonte das credenciais localizada pelo proprietário: C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS\.env (GATE_KEY e REVIEW_KEY 64B, ACTOR_ID 1 dígito, Shopee/WP). Valores Gate/Shopee idênticos aos do .env atual (comparação por igualdade, sem exibir valores). WP_USER difere entre clones, mas ambos autenticam o mesmo ID 4 no WordPress (users/me).
- .env raiz atualizado (gitignored): CONEXO_ACTOR_ID=4 e CONEXO_CORE=...conexo-core-b485 (hashes do lock b485d910 conferem; conexo-os em Documents diverge do lock).
- Execução fluxo único (permitir_pendente=True, review_report=audit.json OpenRouter PASS): acao=rascunho_reutilizado, post_id=10027, via=wp_rest_pendente, candidato=true, audit_status=passed, recibo_meta=gravado, 24 pendências declaradas, publication_authorized=false.
- Readback WP pós-execução: status=draft; recibo conexo-receipt/1 com assinatura válida (verificar=True com a chave do .env), auditoria_sha256 com 64 hex, 24 pendências; conteúdo exibe 1 polegada e não exibe o typo pólo. Nada publicado.
- Registro local: intake-pipeline-out/evergreen-camera-50mp-2026-12-22-v5.execucao.json.

## Reprocessamento do #10034 (2026-12-28)

- Auditoria independente real (`intake_auditor`, OpenRouter `nvidia/nemotron-3.5-super-vl:free`, `writer_provider=groq`, `max_tokens=16000`) sobre o draft exato `intake-pipeline-out/huawei-supercomputador-rio-2026-12-23-v2/huawei-supercomputador-rio-2026-12-23-v2.md`: fingerprint `c04cdf5a...`, `gate_eligible=false`, 3 BLOCKER (os três bloqueios factuais já declarados no pacote), 3 WARN, 2 INFO. Relatório: `intake-pipeline-out/huawei-supercomputador-rio-2026-12-23-v2/auditor.json`; evento `AUDIT_FAILED` registrado no `ledger.jsonl` da pauta.
- Execução `intake_wordpress --execute --review-report ... --ledger ... --permitir-pendente`: reutilizou o post existente (conteúdo/título/slug/capa idênticos) e gravou o recibo assinado (`acao=rascunho_reutilizado`, `audit_status=failed`, `recibo_meta=gravado`), sem criar post novo nem publicar. Registro: `.../wordpress_20261228.json`; evento `CANDIDATO_REUTILIZADO` no ledger.
- **Readback autenticado do #10034**: status `draft`, slug `huawei-supercomputador-rio-2026-12-23-v2-99aa3579d938`, HTML idêntico ao draft local, `content_sha256=f30fc6c7...`, `version_sha256=c04cdf5a...`, assinatura `conexo-receipt/1` válida com a chave do `.env`, `auditoria_sha256` igual ao hash do `auditor.json` e 22 pendências (a primeira declara `audit_status=failed`). Nada publicado.
- Limite honesto: os 3 bloqueios factuais (valores R$ 1,2 bi / R$ 1,276 bi, fornecedor e papéis Huawei/iFlytek, capacidade/acesso) seguem não resolvidos; o recibo agora é íntegro e auditado, mas o artigo **não** está pronto para o Gate nem para publicação.

## Por que incompleto como pacote canônico + texto genérico (investigação 2026-12-28)

### Pacote canônico incompleto (estrutural, não falha da auditoria)

- claims c1-c11: montar_pacote_canonico só marca PASS com claims_conferidas=True; pacote_canonico_intake nunca passa o parâmetro e o handoff grava review_status=UNKNOWN -> validador emite nao conferida por claim, por desenho (nunca PASS automático).
- keyword_research: conversor não passa o parâmetro -> default PENDING nao executado nesta pauta.
- process_steps.corrections: sem parâmetro correcoes -> PENDING.
- process_steps.review + revisao separada da versao: review_separada=None no pacote intake (relatorio de auditoria nao entra em reviews[]) -> PENDING.
- imagem sem visual_check x5: entradas de imagem do conversor nao tem campo visual_check.
- manutencao evergreen: nao existe campo maintenance no conversor -> blocker sempre para durability=evergreen.
- revisao substantiva localizada: substantive_review so e convertida com corpo_publicavel+brief+review; handoff intake nao tem editorial_brief nem editorial_substance_review -> ausente.
- Diretrizes: montar_pacote_canonico embute hashes reais das diretrizes do nucleo no pacote (passo 1), mas isso e referencia de contrato, nao avaliacao substantiva aplicada ao texto.

### Diretrizes/DNA na geracao: usadas parcialmente, com prova de tempo

- DNA editorial do nucleo entrou no prompt em commit 2026-12-22 13:46 (-03); o job v5 foi criado 2026-12-22 22:46 UTC (19:46 -03) -> DNA provavelmente incluido.
- Contrato de forma (prosa primeiro, H2 com 2+ paragrafos, max 2 listas/tabelas) so foi commitado 2026-12-22 23:30 (-03), DEPOIS da geracao -> nao se aplicou a v5.
- Nao ha prova por versao no caminho intake (hash DNA/persona aplicado) como no caminho RSS; recibo de geracao nao traz prompt_sha256.

### Texto generico/em topicos (evidencia nos dois drafts)

- Titulos H2 copiam literalmente brief.structure do intake (Abertura/Megapixels medem/Cadeia da luz...) nos dois arquivos (intake-out e primeira-geracao v5, com ou sem numeracao) -> o modelo tratou estrutura sugerida como sumario.
- Marcadores [cN] obrigatorios no prompt ficaram no texto (33 a 50 ocorrencias; [sN] idem na v5 local) e a conversao para HTML nao os remove -> cara de relatorio de claims.
- Entrada e enumeracao de fichas tecnicas (11 claims) e saida de 3517 tokens comprimindo specs -> tom enciclopedico/generico, sem loop de reescrita substantiva (assess_substance exige brief+review, ausentes no intake).
- Linter ja sinalizava: WARN estilo.h2_sem_prosa em secoes sem prosa; WARN nao bloqueia por politica (desburocratizacao), entao o formato passou.

### Correcao (ordem)

1. Regerar com prompt atual (DNA+contrato de forma ja commitados): proibir titulos literais de brief.structure, citar fontes em prosa (segundo DXOMARK...) em vez de [cN] visivel ou remover marcadores na pos-geracao mantendo o mapa no pacote; preferir modelo mais forte se disponivel.
2. Fechar o conversor: campos explicitos no intake/pacote para maintenance (dono/ultima revisao/proxima/reason/triggers), keyword_research real, correcoes (registro da rodada de correcao da auditoria), visual_check por imagem (auditoria de visao ou humano), claims_conferidas somente apos conferencia claim a claim com evidencia, e revisao substantiva localizada (brief editorial + assess_substance) antes de montar o pacote.
3. Teste de contrato: pacote intake completo -> diagnosticar_pacote com errors=[] e blockers apenas aceite humano; teste de geracao: sem marcadores [cN] visiveis e titulos H2 diferentes de brief.structure.
4. Ate la, manter rota candidato auditada (nunca publica) + aceite humano no Gate sobre snapshot exato.

## Regeneração v6 (2026-12-28, sem escrita no WP)

- Causa do texto generico/em topicos: geracao v5 de 22/12 ocorreu antes do contrato de forma (commit 23:30 -03); titulos H2 copiados de brief.structure e marcadores [cN] visiveis no corpo.
- Correcao no conversor: intake_wordpress remove marcadores [cN]/[sN] apenas na conversao para HTML (Markdown auditado preserva rastreabilidade; linter mantem contrato). Testes: tests/test_intake_wordpress.py 28 passed.
- v6 (primeira tentativa, texto limpo por remocao pos-geracao): reprovada por texto.referencias (contrato exige marcadores no MD) + METHOD_HANDS_ON (inferencia OIS apresentada como comportamento observado; frase corrigida no arquivo v6).
- v6b (regeneracao marcada, prompt atual completo): lint PASS (0 BLOCKER, 2 WARN); auditoria OpenRouter inicial FAIL com DXOMARK_PROTOCOL_MIX (comparacao v6 x v5 sem ressalva) e PRICE_REQUIRED_FOR_BUY_RECO (relacao custo-beneficio sem preco datado); ambas corrigidas com ressalva de protocolo explicita e remocao da alegacao de custo; reauditoria PASS (gate_eligible=true, 0 BLOCKER, 6 WARN, 2 INFO) em primeira-geracao-local/v6b/evergreen-camera-50mp-2026-12-22-v5.audit.json.
- v6b: 7069 chars, 7 H2 com titulos de argumento (sem numeracao/copia literal), 17 marcadores no MD (removidos no HTML), claims c1-c10 citadas (c11 nao usada nas duas tentativas v6).
- Nenhuma escrita no WordPress nesta etapa: post #10027 segue com a versao anterior ate autorizacao de substituicao pela v6b (nova auditoria+recibo sobre o texto final).

## v6b gravada no #10027 (2026-12-29, autorizacao do proprietario)

- Execucao candidato auditada: acao=rascunho_pendente_atualizado, post_id=10027, via=wp_rest_pendente, audit_status=passed, recibo_meta=gravado, publication_authorized=false, 24 pendencias declaradas. Registro: primeira-geracao-local/v6b/evergreen-camera-50mp-2026-12-22-v5.execucao.json.
- Readback WP: status=draft (modified 2026-12-29T07:25:32); assinatura valida; auditoria_sha256 do recibo identico ao hash do relatorio OpenRouter v6b; corpo publicado sem marcadores [cN]/[sN] (limpeza na conversao HTML), sem numeracao de sumario e sem typo polo. Nada publicado; aceite humano no Gate continua pendente e obrigatorio.

## Deploy do painel honesto do Gate (2026-12-29)

- PR #104 (`4942f4e`) + PR #105 (`d1851fc`) no repo `-site-conexotech`: dois arquivos do plugin corrigidos e instalados via SSH com backup em `~/conexo_backups/gate-painel-honesto-20261229/`, `php -l` no servidor e hashes normalizados iguais ao código versionado (`fd6292a2...` e `8c103c29...`).
- O painel do Gate agora mostra "NÃO PRONTO" e todas as pendências para #10027 e #10034; nenhuma aprovação ou publicação decorre do deploy.

## Consolidação das sessões + v6c do #10027 (2026-12-31)

Relatórios colados pelo proprietário (6 sessões: #10027/auditor expandido, bloqueios/diagnósticos
em clone `%TEMP%\opencode\mkt-rss-base`, microSD #10020, 4 reviews, Huawei v2 somente leitura e
comparativos/Gate no clone `Documents\GitHub\MKT-RSS`) foram conferidos por leitura dos 3 clones.
Nenhum trabalho foi sobrescrito; os portes abaixo foram adaptados aos defeitos encontrados.

### Código portado/corrigido nesta sessão unificada

- **Sessão #10027 (working tree, agora commitado):** auditor ampliado (caveat obrigatória,
  causalidade rotulada, cobertura, contexto BR, macroestrutura), `evidence_annex` determinístico,
  `require_vision`, evidências executadas no pipeline (keyword via autocomplete, correções,
  manutenção evergreen, claims conferidas só com auditoria aprovada, visual_checks de URLs
  declaradas) via `--evidence`, limpeza de `[cN]/[sN]` só no HTML com guarda anti-vazamento.
- **Sessão bloqueios/diagnósticos (clone B):** `editorial_import` ganha `gate_blocked`/
  `gate_block_reason` no resultado e `bloquear_se_incompleto=True` (CLI) levanta `ValueError`
  fail-closed — o código original lia `readiness`/`handoff_path` antes de existirem (NameError) e
  foi corrigido, não copiado literal. `wp_draft_staging` valida o destino via `wp_destination`
  com as credenciais explícitas do chamador antes de qualquer rede (ambiente `rss-homolog` e
  destino fora do site canônico bloqueiam); a chamada original usava assinatura inexistente
  (`wp_url=`) com `TypeError` não capturado. As 6 deleções de `.gitkeep`/`__init__.py` e os
  untracked do clone B **não** foram portados.
- **Sessões microSD/reviews/comparativos (clone C):** regra de preço literal/datado no prompt
  (`d12d57f`, ausente nesta base); `sortType: 1` obrigatório na busca Shopee por keyword;
  `motor.py` + `comparativo_package.py` + `test_motor_cli.py` portados (dependiam só de
  `review_flow`/`pacote_canonico_rss` já presentes). O ajuste cosmético em `review_contract.py`
  **não** foi portado: nesta base `_tabela_ficha` já difere da base daquela branch (sem
  `_rotulo_fonte`), e aplicar seria inventar mudança. Os 4 arquivos `sed*` permanecem não
  rastreados no clone C (origem não verificada, nenhum sobrescrito). `editorial_core.lock.json`
  do clone C **não** substitui o pinado `b485d910` desta base.
- **Novos defeitos corrigidos no caminho:** reuso de mídia por slug agora confere os bytes
  (slug igual com arquivo corrigido não reaproveita a cópia defeituosa — caso do diagrama do
  #10027, mídia 10023 substituída pela corrigida); links internos publicados
  (`conexotech.com.br`) são permitidos pelo `validate_generated` (artigos relacionados
  verificados são contexto editorial legítimo exigido no corpo pelo núcleo).

### #10027 v6c (artigos relacionados no corpo + reauditoria)

- Inseridos 3 artigos **publicados e verificados via REST** (9152 megapixels/câmera, 9960 celular
  como webcam, 9242 iPhone 18 Pro no Brasil) em seção "Leia também"; o núcleo exigia os links
  no corpo (`artigo relacionado não corresponde ao corpo` sem eles).
- Auditoria OpenRouter sobre a nova versão: correções de caveat/causalidade/recomendação sem
  preço (c3, c5, c6, c7, c8, c10) + corretor do fluxo (2 ciclos) + ressalva do telefoto de
  200 MP do Xiaomi 15 Ultra → **PASS** (`gate_eligible=true`, 0 BLOCKER, 26 WARN), fingerprint
  `3b0676a2...`, em `primeira-geracao-local/v6c/` (artefato local, não versionado).
- Execução candidata auditada: `rascunho_pendente_atualizado`, post 10027, `audit_status=passed`,
  diagrama corrigido enviado como mídia nova (10052), recibo regravado com **4 pendências**
  (revisão humana separada, `process_steps.review`, revisão separada da versão, aceite humano).
  Readback: `draft`, assinatura válida, `auditoria_sha256` igual ao relatório v6c, "Leia também"
  no corpo, sem marcadores `[cN]/[sN]`. Nada publicado.

### Demais temas reanalisados

- **#10020 (microSD Switch 2):** readback REST em 31/12 — `draft`, capa oficial 10036, preço
  R$ 1.388 e link Shopee/disclosure intactos do restage v7. A meta intake
  `_cxeg_signed_receipt` está vazia porque a proveniência é a do pacote canônico (não o recibo
  intake). Falta apenas a conferência visual no painel (agora com o plugin honesto instalado) e
  o aceite humano.
- **4 reviews documentais (clone C):** tentativa Shopee datada (31/12) com `sortType: 1` —
  resultados são acessórios (capas/películas) ou variantes ambíguas; **nenhuma oferta
  inequívoca** dos aparelhos, portanto nenhum preço foi inserido (preço errado é pior que
  placeholder). Pendência manual mantida, agora com evidência da tentativa.
- **#114 (inbox):** `evergreen v2/v3/v4` são versões superadas por v5/v6c (manter arquivos,
  tratar como histórico); `exemplo-*` é template (manter como exemplo); `galaxy-tab-s10-fe` e
  `hisense-qd6sf` correspondem aos reviews já gerados na sessão de reviews; `huawei-*` é a pauta
  ativa do #10034 (não arquivar).
- **#68 (`teclado do iPhone`):** termo existe no `live_queue_demand` como consulta evergreen;
  pauta efetiva na fila/Turso **não verificada** nesta sessão — não inventar estado.
- **#121 (Binance):** issue segue aberta; exige rota stage-only do Gate no plugin e handoff em
  `conexo-os`/servidor. A rota canônica de estágio já existe no transporte, mas a execução
  desta versão específica (hash `d2ccb99e...`, mídia 9892) **não foi executada** — requer leitura
  do contrato real no plugin e uma única tentativa por idempotency key, com ordem própria.

### Testes desta consolidação

- Intake + pacote + import + staging + motor + prompt: **276 passed, 2 skipped** (1 falha de
  invocação em `test_image_protocol.py` pré-existente por `PYTHONPATH=tests`; isolada, 6 passed).
- Transporte/recibo/broker/assessment/SEO/Shopee/autoral/review: **128 passed, 1 skipped**.
- Working tree da sessão #10027 conferido exatamente como relatado (236+/27−) antes dos portes.

## Verificação do proprietário no #10027 + v7 em linguagem simples (2026-12-31)

O proprietário leu o #10027 no painel e apontou: tecnicidade exagerada para o leitor leigo,
texto como amontoado de resumos por seção, dúvida sobre as diretrizes do motor e a presença de
metodologia/metodo aparente. Verificação completa:

- **Título/corpo atuais NÃO contêm "método"** (readback WP: título
  "50 MP garantem fotos boas? Entenda o que realmente importa" na v7; v6c também sem a palavra).
  A impressão vinha da v5 (blockquote "Método documental") e/ou do painel.
- **Contradição real encontrada no prompt:** `SYSTEM_PROMPT` mandava "declare" o método
  documental (linha antiga) e o contrato de forma logo abaixo proibia seção/parágrafo sobre
  método — as duas ordens coexistiam. Corrigido: corpo sem seção de método; atribuição
  "medido por" mantida; disclosure de uma linha só quando o gênero exigir.
- **Corretor reescrevia fora das diretrizes:** o prompt de correção não incluía o
  `SYSTEM_PROMPT` (DNA + contrato de forma). Corrigido: reescrita usa o mesmo system prompt.
- **Diretrizes na geração:** o DNA entra no `SYSTEM_PROMPT` da geração (com sha), mas a lente
  MDA (`writing_instruction`) não é usada no caminho intake — lacuna registrada, não corrigida
  aqui para não reabrir o contrato de voz sem teste A/B.
- **Ordem de remoção do método:** nenhuma ordem escrita de remoção geral foi localizada no repo;
  o `AGENTS.md` ainda manda frase de método **só para reviews** (Contrato Review v1, D1).
  O linter penaliza palavra de método no **título** (regra mantida, texto do aviso corrigido)
  e exige declaração de método **apenas** em review/comparativo.
- **Tecnicidade confirmada na v6c:** 24 parágrafos curtos, um resumo por claim/seção, jargões
  sem explicação (`µm` ×12, `OIS`, `ISP`, notas DXOMARK sem tradução prática).
- **v7 (reescrita simples, auditoria PASS):** abertura com resposta direta, explicação de cada
  termo na primeira vez, cada seção abre com o significado prático, títulos em linguagem de
  leitor, conclusão simples e nenhuma recomendação de compra/preço. Correções de caveat
  mantidas (protocolos c6/c7/c10, SKU c7, telefoto c10, formato c3, fantasmas c8).
  Revisão substantiva assistida refeita sobre a v7 (`assess_substance` PASS, trechos literais).
- **Gravação:** candidato atualizado no #10027 (`rascunho_pendente_atualizado` →
  `rascunho_reutilizado` na regrava final), diagrama corrigido reutilizado pelos bytes corretos
  (mídia 10054), recibo com **4 pendências** (revisão humana separada ×2 registros,
  `process_steps.review`, aceite humano). Readback: `draft`, assinatura válida, hash da
  auditoria v7 íntegro, sem "método" no corpo, sem marcadores `[cN]`. Nada publicado.
- Correção estrutural junto: `_subir_midia` agora escolhe entre **todas** as cópias do mesmo
  slug a de bytes iguais (antes pegava a primeira e duplicava a cada regrava).

## v8: abertura chamativa + capa antes/depois (2026-12-31)

- O proprietário relatou: texto ainda com cara de relatório, introdução fraca e
  "método documental" visível **na imagem da capa** (estava desenhado na faixa azul da arte
  tipográfica antiga, mídia 10022). Confirmado por leitura direta dos arquivos.
- **Capa nova:** composição antes/depois montada sobre a foto licenciada já verificada do
  pacote (`foto_uso_real`, Pexels/Anton Uniqueton): esquerda borrada/apagada, direita nítida
  com a pessoa segurando o celular; rótulos mínimos "antes/depois", **sem** a palavra método.
  Geração por IA foi tentada e falhou por falta de créditos, então a capa é derivada local
  (PIL) da foto verificada. Slot `capa` do intake atualizado para a proveniência real:
  `rights_status=verified`, crédito "Foto: Anton Uniqueton/Pexels - composição antes/depois
  ConexoTech", alt novo; verificação do proprietário de 22/12 reutilizada para a fonte.
- **Texto v8:** reescrita com abertura de cena (comparar dois celulares na loja), resposta
  curta e promessa do guia; estrutura em 4 movimentos com títulos de leitor comum
  ("O número que todo mundo olha primeiro", "A foto é uma cadeia...", "Tamanho do pixel
  importa mais que a contagem", "Quando vale a pena mais megapixels, afinal?"), analogia da
  receita/corrente, cada termo explicado na primeira vez e conclusão simples. O corretor
  automático degradou a v8 uma vez (perdeu "Leia também"/Fontes) e foi descartado; a versão
  final veio do texto bruto com Fontes da v7 restaurado + correções manuais de caveat
  (c3 formato, c6/c7 protocolos, c7 SKU, c5 geometria, c9 sem causalidade) e remoção da frase
  sem claim (memória/térmico/shutter lag). Auditoria OpenRouter final: **PASS**
  (`gate_eligible=true`, 0 BLOCKER, 26 WARN), fingerprint `20b01fd0...`.
- **Gravação:** candidato atualizado no #10027 com texto v8 + capa nova (mídia 10058, bytes
  conferidos por download), recibo regravado com **4 pendências** (revisão humana separada,
  `process_steps.review`, revisão separada da versão, aceite humano). Readback: `draft`,
  assinatura válida, hash da auditoria v8 íntegro, abertura de loja presente, sem "método" no
  corpo, sem marcadores `[cN]`. Nada publicado.

## v9: guia com comparativo de dois destaques + ficha da melhor câmera (2026-12-31)

- Decisão do proprietário: tratar o artigo como **guia**, com comparativo de dois celulares de
  destaque mostrando as diferenças entre eles e de suas câmeras, e quais especificações a
  melhor câmera teria.
- **Par escolhido (mesmo protocolo DXOMARK v6, comparáveis):** Huawei Pura 80 Ultra (c6:
  principal 50 MP, sensor 1", pixel nativo 1,6 µm, abertura variável f/1,6-4,0, dual-pixel
  PDAF + OIS, nota 175 do sistema completo) × Xiaomi 15 Ultra (c10: principal 50 MP, sensor
  1", pixel efetivo 3,2 µm após binning, OIS, telefoto 200 MP influenciando o zoom, nota 159).
  Campos sem evidência nas fontes ("não informada nas fontes consultadas"): abertura e foco do
  Xiaomi, telefone do Huawei. Nenhuma especificação inventada.
- **Seções novas:** tabela lado a lado com cada célula citada, parágrafo de diferenças em
  linguagem simples e "Então, o que seria a melhor câmera?" com o conjunto repetido nos
  exemplos bem avaliados (sensor grande, pixel efetivo maior, abertura em torno de f/1,6 nos
  exemplos, OIS/foco, processamento HDR+/Night Sight com ressalva), sempre com citação e sem
  recomendação de compra (preço datado à parte).
- Auditoria OpenRouter sobre a v9: correções de causalidade/afirmações sem claim em 2 rodadas
  → **PASS** (`gate_eligible=true`, 0 BLOCKER, 28 WARN), fingerprint `3d372845...`. Revisão
  substantiva assistida refeita sobre a v9 (`assess_substance` PASS).
- **Gravação:** candidato atualizado no #10027 (texto v9, capa antes/depois 10058 reutilizada),
  recibo regravado com **4 pendências humanas**. Readback: `draft`, assinatura válida, hash da
  auditoria v9 íntegro, tabela e seção da melhor câmera presentes, abertura de loja presente,
  sem "método" no corpo, sem marcadores `[cN]`. Nada publicado.
