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

- **Auditoria obrigatória em qualquer escrita** (`intake_wordpress.py`):
  `execute=True` sem relatório de auditoria válido ⇒ `bloqueado
  auditoria_ausente` / `auditoria_invalida_sem_provedor`, antes de qualquer
  side effect. Auditoria **reprovada não bloqueia mais a escrita**: vira
  candidato com `audit_status=failed` e pendência declarada no recibo assinado
  (o contrato `conexo-receipt/1` é fixo e verificado pelo plugin do Gate;
  `audit_status` fica no recibo local + ledger, não no corpo assinado).
- **Chave do Gate checada antes da escrita** (`gate_key_ausente`): corrige o
  padrão do #10034 (rascunho gravado, assinatura falhou depois, post sem
  recibo).
- **Rota de candidato auditada** (ex-`--permitir-pendente`): pacote estrutural
  válido + pendências de processo ⇒ rascunho privado com recibo assinado
  (`auditoria_sha256` sempre preenchido), `via=wp_rest_pendente`,
  `candidato=true`, `audit_status`, e evento `CANDIDATO_PENDENTE` /
  `CANDIDATO_REUTILIZADO` no ledger. Sem a flag ⇒ bloqueio com a lista de
  pendências. Erros estruturais ⇒ nunca escreve (`schema_invalido`).
- **Tolerância ao aceite humano no pré-check canônico** (`stage_blockers` em
  `diagnosticar_pacote`): só-human_pending ⇒ transporte canônico assinado
  (como `publish_package` já faz em stage/draft). Corrigido o bug da WIP.
- **Pipeline anexa a auditoria** (`intake_pipeline.py`): grava `auditor.json`,
  registra `AUDIT_PASSED`/`AUDIT_FAILED`/`AUDIT_MISSING` no ledger (com o
  mesmo `auditoria_sha256` do recibo) e chama o `intake_wordpress` com
  `--review-report`, `--ledger` e `--permitir-pendente`. Exit 0 = fluxo
  completo rodou; `gate_ready`/`audit_status` são dados, não código de saída
  (candidato entregue com pendências é sucesso operacional — o Gate humano
  decide o resto).
- **Preflight de ambiente antes de gastar token** (PR 3): `WP_URL`, `WP_USER`,
  `WP_APP_PASSWORD`, `CONEXO_CORE` (diretório válido), `CONEXO_ACTOR_ID`,
  `CONEXO_EDITORIAL_GATE_KEY` (≥32) — falta alguma, o pipeline para com
  mensagem clara. Corrige a deriva entre sessões (chave presente numa, ausente
  noutra).
- **Auditoria não finge revisão separada**: o relatório pre-Gate não entra mais
  em `reviews[]` do pacote canônico (não é a revisão de 10 critérios do núcleo;
  anexá-la virava PASS genérico disfarçado). Ela vive no recibo, no ledger e
  no `auditor.json`.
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
  `tests/test_intake_contrato_nucleo.py`: 26 passed.
- Suíte intake completa (11 arquivos): 124 passed.
- Transporte/recibo/staging (`test_conexo_receipt`, `test_editorial_transport`,
  `test_wp_draft_staging`, broker, assessment, seo safety): 50 passed, 1 skip.
- Smoke CLI dry-run do pacote do incidente: exit 0, `publication_authorized=false`.

### Ainda pendente (não cobre este PR)

1. **Plugin do Gate** (repo `-site-conexotech`): painel não pode mostrar
   "recibo válido" em verde com `auditoria_sha256` vazio ou pendências
   bloqueadoras; deve exibir todas as pendências (25, não 8). Fora deste repo.
2. **Reprocessar #10027 e #10034** pelo fluxo corrigido (rascunhos atuais
   permanecem inválidos para aprovação; nada foi publicado).
3. **MISMATCH de origem conhecido**: o contrato intake aceita
   `origin_kind=EXTERNAL_RESEARCH`, mas o transporte assinado só aceita
   RSS_LIVE/QUEUED_RSS/ORIGINAL_TOPIC/PRODUCT_DATA (Cláusula Pétrea). Isso
   reforça que intake nunca passa pelo canônico — decisão sobre o kind é do
   proprietário; o transporte não foi alterado.
4. Push/merge deste branch: aguarda decisão do proprietário.
## Correções aplicadas neste repo (2026-12-26)

- mkt_flow_p0/intake_wordpress.py: execute agora exige review_report de auditoria válido (auditor_provider + gate_eligible=true + sem BLOCKER); sem auditoria => acao=bloqueado (fail-closed), sem escrita no WP.
- --permitir-pendente não cria mais rascunho no WP nem grava recibo de bypass; retorna bypass_pendente_desativado_fluxo_unico com bloqueios/erros para correção.
- Antes do stage canônico, o pacote é pré-validado (diagnosticar_pacote): erros estruturais ou blockers bloqueiam sem escrita.
- Recibo assinado só é montado com auditoria válida (auditoria_sha256 obrigatório) e só é gravado em ações de sucesso/reuso.
- mkt_flow_p0/intake_mcp.py: auditoria grava status explícito AUDITED_PASSED / AUDITED_FAILED.
- Testes de regressão atualizados/adicionados em tests/test_intake_wordpress.py e tests/test_intake_mcp.py.

## Pendente fora deste repo

- Plugin WP/Conexo Gate: mostrar todas as pendências do recibo (não truncar c1-c8) e não exibir estado verde quando auditoria_sha256 estiver vazio ou houver pendências bloqueadoras.
- Reprocessar o draft #10027 pelo fluxo único após corrigir pacote/claims/evidências (não publicar a versão atual).
