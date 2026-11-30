# Resumo do Conexo OS — 30/11/2026

Documento local de trabalho. Não é aprovação editorial, não autoriza merge, deploy ou publicação e não registra segredos. Fontes: repositórios locais, GitHub (`gh`), contrato v1.1 e memória do projeto.

---

## 1. O que é o Conexo OS (linguagem simples)

O Conexo OS não é um programa único instalado no computador. É o **conjunto de regras, contratos e rotinas** que decide como o ConexoTech produz artigos:

1. Coleta RSS e pautas → 2. pesquisa fontes → 3. escreve com IA autorizada → 4. verifica qualidade → 5. salva rascunho no WordPress → 6. uma pessoa aprova a versão exata → 7. publica uma vez e confirma o resultado.

A regra central: **um gravador por artigo/versão**. Rascunho incompleto pode existir; publicação só com checagem e aceite humano. O MKT-RSS é o **motor** que faz o trabalho; o Conexo OS é o **mapa de regras**; o WordPress é o **destino**; o Gate V1 é a **fechadura** que controla a aprovação e a escrita.

---

## 2. Status atual (30/11/2026)

| Frente | Situação |
|---|---|
| Motor MKT-RSS (coleta → rascunho) | Funcional; validado em vários SHAs |
| Revisor Único + ASVE + score 0–100 | Código pronto; score é **diagnóstico**, não aprovação |
| 13 checagens editoriais | Sincronizadas em quatro fontes; rastreio 13/13 no publicador |
| SEO/GEO/AEO | Integrados como diagnóstico no Revisor Único e na ASVE (trabalho local de 29/11) |
| Gate V1 RC10.4 | Autoridade vigente; homologado **com ressalvas**; rodapé assinado vindo do PR #137 |
| Gate V2 | **Descontinuado** em 27/11; PR #87 fechado sem merge; preservado no histórico |
| Homologação humana A/B cego | **0% — não iniciada** |
| Produção (merge/deploy/publicação) | **Nada executado**; nenhuma alteração em produção nesta etapa |
| Rotação de credenciais | **NOT STARTED** — depende do proprietário nos painéis externos |

Na auditoria de 28/11, quatro PRs foram homologados como código: Gate V1 **#91** (`-site-conexotech`), MKT-RSS **#142**, Bot Redator **#6** e Conexo OS **#86**. Todos continuam **draft, sem merge**. Homologação técnica **não** autoriza publicação.

---

## 3. Repositórios e função de cada um

| Repositório (local) | Remoto GitHub | Função em uma frase |
|---|---|---|
| `MKT-RSS` | `rmsports33/MKT-RSS` | Motor editorial completo: RSS, pautas, pesquisa, redação, SEO, imagens, revisão e entrega de rascunho no WordPress. |
| `conexo-os` | `rmsports33/conexo-os` | Cérebro do sistema: `AGENTS.md`, contrato v1.1, DNA editorial, mapa operacional, protocolos e inventário de interfaces. |
| `-site-conexotech` | `rmsports33/-site-conexotech` | Tema WordPress + plugin **Conexo Editorial Gate V1** (onde o PR #91 trabalha) e ferramentas antigas de SEO/GEO. |
| `site-conexotech` | `rmsports33/-site-conexotech` | Outro checkout local do **mesmo** repositório do site, na branch `docs/editorial-quality-contract-20261126`, com alterações locais não commitadas. |
| `site-conexotech-editorial-gate` | `rmsports33/-site-conexotech` | Terceiro checkout do mesmo remoto, na branch `fix/gate-v1-minimal-versioning-20261127`, com alterações locais não commitadas. O nome `site-conexotech-editorial-gate` não existe como repo no GitHub. |
| `conexotech-panel` | `rmsports33/conexotech-panel` | Painel protótipo em Next.js; ainda é simulação/fail-closed, não é produção. |
| `conexo-os-runner` | `rmsports33/conexo-os-runner` | Runner/fila sintética offline para testes de executor; não é publicador. |
| `bot-redator-artigo` | `rmsports33/bot-redator-artigo` | Redator separado de comparativos com specs verificadas; validado em Linux. |

**Atenção:** existem três checkouts locais do mesmo remoto `-site-conexotech`, em branches diferentes (`gate-v2-local-test`, `docs/editorial-quality-contract-20261126` e `fix/gate-v1-minimal-versioning-20261127`), todos com alterações locais não commitadas. O checkout `gate-v2-local-test` também tem o remoto GitLab `conexotech-group/site-conexotech-espelho` e o único `.circleci/`. Antes de qualquer ação, conferir `git branch --show-current` para não mexer no checkout errado. Outros repos (`conexo-os`, `conexo-os-runner`, `conexotech-panel`) também têm alterações locais preservadas.

### Módulos dos repositórios (além do MKT-RSS)

| Repo | Módulos de topo | Função |
|---|---|---|
| `-site-conexotech` | `conexotech/` | Tema WordPress: `functions.php`, `style.css`, servidor MCP, `rank-math.php`, templates de review/comparativo. |
| | `conexotech-affiliates/` | Plugin de afiliados: 16 classes (preço, banco, REST, Telegram, UTM, A/B, GEO, tutoriais). |
| | `plugins/conexo-gate-agenda-nativa/` | Publicação imediata e fila administrativa. |
| | `plugins/conexo-editorial-gate-v2/` | Gate V2 (MVP 0.3.0) — existe só neste checkout; descontinuado, escrita desligada. |
| | `ops/gate-provenance-rc10.5/` | Patch kit isolado do Gate V1: validador, aplicador idempotente, testes e rollback (PR #79). |
| | `bot/primary/`, `cloudflare/` | Bot Telegram (Fly.io) e Cloudflare Worker. |
| | `tools/` (1.128 arquivos), `mkt-flow-escrita/`, `.github/workflows/` (29) | Auditorias pontuais, prompts/pautas e automações do site. |
| `site-conexotech` | `docs/UNIFICACAO_CONEXO_GATE_PLANO_TECNICO_20261123.md` | Plano de unificação dos Gates: aponta 13 checks duplicados, write/readback duplicado e duas páginas admin; PR #86. |
| `site-conexotech-editorial-gate` | `plugins/conexo-editorial-gate/` | Plugin Gate V1 convencional (candidato RC3) com `includes/` e READMEs de remoção de identidade/remediação. |
| | `docs/GATE_V1_REPRODUCIBILITY_INVENTORY_20261127.md` | 17 `MATCH`, 2 divergências documentadas, 1 redacionada, 1 duplicata, zero inexplicadas. |
| | `docs/GATE_V1_SIGNED_RECEIPT_EVIDENCE_20261128.md` | Prova em WordPress 7.1.5 + MariaDB efêmeros: escrita assinada, HTTP 200 e readback `VERSAO_OK`. |
| `bot-redator-artigo` | `src/collectors/`, `src/editorial/`, `src/generator/`, `src/evergreen.py`, `data/curated_specs.json`, `tests/` | Comparativos: coleta de specs, contrato editorial 1.0 (anti-invenção), render HTML/JSON-LD, fichas do fabricante e 10 arquivos de teste. Validado em Linux (143 testes). |
| `conexo-os` | `contracts/`, `data/editorial/`, `docs/operational-map/`, `scripts/`, `tasks/`, `tests/` | Contrato v1.1, registro de fontes primárias, mapa operacional com `interfaces.json`, validadores, contratos de tarefa e 14 testes. |
| `conexo-os-runner` | `scripts/`, `windows/`, `config/modules.json`, `tests/` | Fila SQLite idempotente e worker seguro com tarefas sintéticas; 4 workers Windows opt-in; validate.yml só por disparo manual. Protótipo, não produção. |
| `conexotech-panel` | `src/app/api/{admin,pautas,rss,p0}/route.ts`, `tests/contract.test.ts` | Painel Next.js em leitura/dry-run; trava de contrato proíbe termos de publicação nas respostas. Protótipo, não produção. |

Status segundo `interfaces.json`: governança/tarefas do `conexo-os`, `gate-v1-versioned`, `bot-redator` e `wordpress-supervised` aparecem como **código/execução verificada**; SEO nativo, runner e painel como **protótipo**; `site-mcp-source` como **runtime não verificado**.

---

## 4. Módulo do site (WordPress + Gate)

### Tema ConexoTech
- `functions.php`: JSON-LD (Organization, Article, VideoObject, FAQPage), breadcrumb, suporte a imagem destacada e integração com **Rank Math** (ainda vigente).
- Exibe crédito de imagem; tamanhos `conexo-wide` (1200×675) e `conexo-thumb`.
- Ferramentas antigas de GEO/AEO e `llms.txt` ficam em `-site-conexotech/tools/2026-10-*`; são auditorias pontuais, sem ligação automática com o revisor.

### Plugin Conexo Editorial Gate V1 (RC10.4)
- Única autoridade de aprovação e escrita editorial.
- **13 checagens obrigatórias**: versão, título, categoria, capa, licença da imagem, fontes, alegações, links internos, SEO, HTML/estrutura, revisão substantiva, visual 390 px e visual 1440 px.
- Três coisas diferentes, que não podem ser confundidas:
  1. **parecer de qualidade** (`/quality/record`) — registra o relatório privado;
  2. **aprovação humana** (`/review/approve`) — registra quem aprovou qual hash;
  3. **envelope assinado de escrita** (`/editorial/write`) — HMAC + nonce + `expected_sha256` + readback.
- Proteções já presentes: lock por post, nonce/idempotência, comparação de hash, readback, identidade do revisor (rejeita autor, conta de serviço e, no modo independente, o próprio proprietário), modo `owner` separado.
- Limites confirmados: não há prova de atomicidade de banco nem de bloqueio de escrita REST direta fora da rota do Gate; falta WordPress efêmero com chave real.
- **Gate V2** (16 checks, núcleo novo) foi descontinuado. Não reativar.

---

## 5. Módulo MKT-RSS (por família de arquivos)

| Família | Módulos principais | O que faz |
|---|---|---|
| Coleta e fila | `rss_ingestor.py`, `rss_queue_collect.py`, `pipeline_rss.py`, `fila_pautas.py`, `content_filter.py`, `prioridade_editorial.py`, `rss_editorial_triage.py` | Lê RSS, normaliza, deduplica, pontua e monta a fila de pautas. |
| Demanda e banco | `demand_evidence.py`, `demand_queue_binding.py`, `live_queue_demand.py`, `cloud_db.py`, `price_evidence_turso.py`, `vault.py` | Liga pautas a evidências, grava no Turso/SQLite e controla preços com data. |
| Pesquisa e fontes | `research_candidates.py`, `research_signals.py`, `public_source_context.py`, `primary_source_registry.py`, `editorial_secondary_analysis.py`, `contrato_evidencias_noticia.py`, `lastro_offline_noticia.py` | Busca fontes primárias/complementares e monta o dossiê por afirmação. |
| Redação e voz | `rewriter.py`, `editorial_development.py`, `editorial_prompt_contract.py`, `editorial_identity.py`, `editorial_voice_adapter.py`, `editorial_golden_set.py`, `provider_budget.py` | Gera o texto com provedor autorizado (Groq Free etc.), aplica DNA/voz e controla cota. |
| Qualidade e gate | `revisor_qualidade_unico.py`, `wp_quality_executor.py`, `editorial_quality_score.py`, `editorial_readiness.py`, `auditoria_cobertura_pos_ia.py`, `gate_editorial_pos_ia.py`, `broker_revisor_guard.py`, `review_keys.py` | Produz o parecer, a nota diagnóstica 0–100, a ASVE e o sidecar de rastreabilidade. |
| Trilha e recibos | `editorial_trace.py`, `editorial_trace_turso.py`, `editorial_trace_gate.py`, `editorial_gate_traceability.py`, `conexo_gate_trace.py`, `seo_delivery_signing.py`, `editorial_transport.py` | Registra os 11 estágios por versão, gera sidecar ASVE e envelope HMAC de escrita. |
| SEO/GEO/AEO | `seo.py`, `keyword_research.py`, `links_internos.py`, `related_posts.py`, `diagnosticar_seo_geo_aeo()` (novo, dentro do Revisor) | Gera `llms.txt`, FAQ schema, keywords gratuitas e agora diagnóstico SEO/AEO/GEO no mesmo parecer. |
| Imagens | `image_protocol.py`, `image_handler.py`, `stock_media_multi_source.py`, `stock_media_workflow.py`, `image_watermark.py`, `image_prompt_from_article.py` | Verifica licença (CC0, CC BY, CC BY-SA, Pexels, Unsplash, Pixabay), ALT, crédito, marca d'água e prompt de imagem. |
| WordPress | `wp_publisher.py`, `wp_draft_staging.py`, `wp_destination.py`, `wp_identity_preflight.py`, `wordpress_blocks.py`, `readback_e1e2.py` | Cria rascunho privado, valida identidade/destino e confirma por readback. |
| Afiliados/comparativos | `comparativo_flow.py`, `product_catalog.py`, `product_links.py`, `landing.py`, `roi.py`, `link_tracker.py`, `price_collector.py` | Monta comparativos, catálogo de produtos, landings com GA4 e links de afiliado. |
| Ferramentas | `tools/*.py`, `scripts/`, `tests/`, `ops/hostinger/` | Publicação_owner, auditoria de preços, golden set, fila Hostinger e suítes de teste. |

**Fluxo real:** RSS → fila → pesquisa → redação → identidade/voz → imagem licenciada → SEO → pacote com hash → Revisor Único → ASVE → score → sidecar → rascunho WordPress → readback → revisão humana → publicação autorizada.

---

## 6. Pull requests (inventário GitHub em 30/11/2026)

**87 PRs abertos** (quase todos draft). Números por repo: MKT-RSS 28, `-site-conexotech` 24, `conexo-os` 27, `conexotech-panel` 2, `conexo-os-runner` 3, `bot-redator-artigo` 3.

### PRs que realmente importam agora

| PR | Repo | Estado | Papel |
|---|---|---|---|
| **#142** | MKT-RSS | draft, mergeável | Avaliador 0–100 e cadeia dos 13 checks + SEO/GEO/AEO. É a branch do trabalho atual. |
| **#141** | MKT-RSS | draft, mergeável | Contrato único de qualidade v1.1 (documento). |
| **#91** | `-site-conexotech` | draft | Gate V1 RC10.4 reproduzível; homologado com ressalvas. |
| **#86** | `conexo-os` | draft, checks instáveis | Contrato v1.1 no repositório de regras; homologado como código. |
| **#6** | `bot-redator-artigo` | draft | Prompt do bot alinhado ao contrato v1.1; homologado como código. |
| **#134, #133** | MKT-RSS | draft, **conflito** | Painel novo e destino fail-closed; precisam de rebase. |
| **#130, #129** | MKT-RSS | draft | Exigem Revisor Único nos caminhos de publicação/agendamento (fecham bypass). |
| **#87** | `-site-conexotech` | **fechado sem merge** | Gate V2 — descontinuado. |
| **#131** | MKT-RSS | **fechado sem merge** | Ponte Gate v3 — não ativada. |
| **#137, #136, #135, #140** | MKT-RSS | **mergeados** | Registro assinado, guarda do Revisor Único, layout nativo do Gate e resiliência de provedor. |

Dependabot mantém PRs de atualização de dependências em `-site-conexotech` (#92–#95, #77, #41, #33, #32), sem relação com a conclusão editorial.

### Índice completo dos PRs abertos

**MKT-RSS (28):** #142, #141, #134, #133, #130, #129, #128, #124, #104, #41, #39, #37, #36, #35, #34, #32, #30, #27, #26, #23, #21, #20, #15, #14, #13, #12, #4, #1.

**`-site-conexotech` (24):** #95, #94, #93, #92, #91, #86, #81, #77, #70, #64, #63, #61, #59, #58, #53, #52, #49, #47, #46, #45, #43, #41, #33, #32.

**`conexo-os` (27):** #86, #85, #79, #77, #76, #73, #65, #51, #47, #45, #43, #42, #41, #37, #36, #35, #34, #25, #18, #17, #16, #11, #10, #8, #3, #2, #1.

**`conexotech-panel` (2):** #3, #1. **`conexo-os-runner` (3):** #5, #4, #3. **`bot-redator-artigo` (3):** #6, #3, #1.

Muitos PRs antigos estão em conflito porque já foram substituídos por código mesclado. Não fechar nem mesclar em massa sem decisão específica.

---

## 7. Issues abertas que travam ou orientam o trabalho

| Repo / issue | Pedido |
|---|---|
| MKT-RSS #121 | Criação de rascunho só pela rota autenticada do Gate; proibir REST genérico. |
| MKT-RSS #114 | Reconciliar ~149 rascunhos antigos (21 sem capa, 8 sem categoria) e ligar prontidão ao produtor. |
| MKT-RSS #111 / Conexo OS #6 | Bloquear entrega de rascunho incompleto à revisão. |
| MKT-RSS #102, #68 | Validar e deduplicar radar de produtos; checar pauta do teclado do iPhone. |
| Conexo OS #52 | Integrar o Revisor Único existente ao fluxo WordPress supervisionado, sem criar outro motor. |
| Conexo OS #50 | Provar rastreabilidade E2E e diagnóstico SEO por versão. |
| Conexo OS #49 | Usar nota editorial 1–10 para priorizar rascunhos; nota não autoriza publicação. |
| Conexo OS #38 | Homologar auditor SEO nativo somente leitura, sem Actions. |
| Conexo OS #9 | Corrigir gate fail-open: preço sem data, data sem preço e fonte única não podem aprovar. |
| `-site-conexotech` #26 | Auditoria diária de frescor de preços (12 preços vencidos). |
| `-site-conexotech` #24, #35 e grupo #36/#31/#30/#29/#28/#27 | Pendências de CI, espelho GitLab, backup e health do Codespace. |

---

## 8. Pendências em ordem de relevância

1. **Corrigir o cegamento do piloto A/B antes de qualquer produção.** Decisão do proprietário em 29/11: OpenCode continua coordenador; produtor deve ser um agente novo; chave antiga tratada como comprometida, com nova chave sob custódia separada; manter **control nos dois braços** (A sem diagnóstico, B com diagnóstico SEO/GEO/AEO), mesmo rascunho-base, mesmo DNA e mesmos parâmetros; fechar o item REVIEW com evidência de execução.
2. **Homologação humana do A/B cego** (notícia, análise econômica, artigo explicativo) — ainda 0%.
3. **Parecer humano do artigo #9925** (Paradoxo de Jevons): pacote pronto, hash `7cdd3e…`; aguardando dois revisores independentes; minuta à EPE não enviada.
4. **Rotação de credenciais** (WordPress, OpenRouter, Turso, GitHub/GitLab, chaves de imagem). Checklist em `docs/CREDENTIAL_ROTATION_CHECKLIST_20261128.md` está `NOT STARTED`.
5. **Prova de escrita atômica e bloqueio de bypass REST** — hoje só com stubs; falta WordPress efêmero, chave HMAC real e núcleo externo verificado.
6. **Consumo do score 0–100 pelo Gate** e decisão sobre limiar (contrato mantém `confirmed=false`, `publication_threshold=null`).
7. **Equivalência arquitetural/higienização** — mapa pronto, remoções `NOT STARTED`; depende de autorização. Duplicatas e workflows órfãos preservados.
8. **Suíte completa do MKT-RSS no Windows** — 1544 aprovados, 1 ignorado e 8 falhas de limpeza de temporário classificadas como ambientais; não é falha funcional provada.
9. **Provisionamento do Gate V1** (UUID, chaves, opções) — `NOT APPLICABLE`; rotas de remediação continuam desativadas.
10. **Aviso antigo `menos_de_tres_links_internos` em `seo.py`** diverge do contrato v1.1 (sem quota); workflows que chamam arquivos `.mjs`/`conexotech_seo_*.py` ausentes.
11. **Pendências legadas do site** (`implemntaçõe spendentes.txt` e `INVENTARIO.md`): links reais do S26, revogar senha do Bot.editor, guia de TVs, páginas E-E-A-T/LGPD, newsletter real, Google News, rotina de preços 2×/semana, Search Console, adapter redator→WP, WP Telegram, comando bot→site e CI com gates; `site-mcp-source` aparece como runtime não verificado.
12. **Pendências do Bot Redator**: 8 modelos faltantes em `curated_specs.json` (caiu de 12 para 4), `og:image` de S23/Redmi Note 13/Motorola Edge 40, foto própria, dado medido e limpeza do rodapé E-E-A-T; aderência real ao contrato v1.1 fora do runtime 1.0.
13. **Painel e runner** são protótipos (`panel-routes` e `runner-offline`); não devem ser tratados como produção.
14. **CI remota do núcleo** (run `40322549570`) terminou em `failure` sem logs acessíveis; Vercel também falhou, causa não comprovada.
15. **Merge, deploy, ativação e publicação** — nenhum autorizado nesta etapa.

---

## 9. Tarefa que está sendo executada agora

**No código (checkout local, branch `feat/editorial-quality-score-20261127`, HEAD `aa2b132`):**
integração do diagnóstico **SEO/GEO/AEO** no Revisor Único e na ASVE. Arquivos alterados ainda não commitados:

- `mkt_flow_p0/revisor_qualidade_unico.py` — nova função `diagnosticar_seo_geo_aeo()` (schema `conexo-editorial-seo-geo-aeo-diagnostic/1`), sem alterar veredito, sem aprovar, sem publicar.
- `mkt_flow_p0/editorial_secondary_analysis.py` — três novas dimensões na ASVE (`seo_tecnico`, `aeo_resposta_direta`, `geo_entidades_e_fontes`) e campo `editorial_diagnostics` no pedido.
- `mkt_flow_p0/wp_quality_executor.py` — anexa o diagnóstico ao parecer e o envia à ASVE e ao sidecar.
- `tools/publish_owner_approved.py` — rastreio dos 13 checks corrigido para 13/13.
- `docs/REVISOR_QUALIDADE_UNICO_P0.md` — regra de links sem quota.
- `docs/EDITORIAL_13_CHECKS_GEO_AEO_20261129.md` — documentação da etapa.
- `tests/test_integracao_seo_geo_aeo_revisor.py` e `tools/audit_price_dates.py` — novos arquivos locais.

**Validação executada hoje (30/11):** `python -m pytest -q` nos seis testes focados → **80 passed, 25 subtests**, 0 falhas.

**Na governança:** aguardando a decisão do proprietário sobre o A/B cego (novo produtor, nova chave, control nos dois braços). Nada disso foi executado; nenhum commit, push, merge ou publicação foi feito.

---

## 10. Programas e ferramentas (instalados e online)

### Instalados e confirmados neste computador
| Ferramenta | Uso |
|---|---|
| Windows 10 + PowerShell | ambiente local |
| Git + GitHub CLI `gh` 2.101.0 | versionamento; `gh` autenticado como `rmsports33` (escopos `repo`, `workflow`, `read:org`) |
| Python 3.14.7 + pytest 9.1.1 | testes locais e motor MKT-RSS |
| Node 26.7.0 + npm | painel Next.js |
| PHP (via scoop) | lint/testes do plugin Gate V1 |
| Docker Desktop + WSL2 | container Linux `python:3.11-slim` validou o Bot Redator (143 testes) |
| OpenSSH | acesso ao terminal Hostinger |
| OpenCode + navegador nativo, skills e MCPs | execução, pesquisa e imagens |

### Online / conectados
| Serviço | Papel |
|---|---|
| GitHub | código, PRs, issues, histório e evidências |
| GitLab | espelho do site (remote configurado em checkout do site) |
| CircleCI | conta criada e MCP autorizado; **não é executor padrão** |
| WordPress `conexotech.com.br` (REST/MCP) | rascunhos, leitura autenticada, Gate V1, Rank Math |
| Hostinger (hPanel/terminal/API) | arquivos do tema, fila Turso, variáveis de ambiente |
| Turso | fila durável e dedup entre dias |
| Groq Free / OpenRouter | geração de texto (Groq é o provedor atual do MKT-RSS) |
| Google Drive V3 / Sheets / Analytics / Search Console | memória oficial, planilhas, medição e palavras-chave reais |
| Google Autocomplete | pesquisa de keywords **gratuita**, sem API paga |
| Unsplash / Pixabay / Pexels / Wikimedia | imagens com licença verificável; Pollinations foi removido |
| ai-memory | memória complementar do projeto |
| cron-job.org | watchdog opcional do `daily.yml` (documentado, não ativado aqui) |
| Vercel | landings estáticas (histórico) |

**Regra vigente de execução:** GitHub Actions, CircleCI e serviços pagos **não** são executores padrão. Exceções preservadas: coleta diária MKT-RSS (`--queue-only`) e, no site legado, verificação de preços e backup. Nenhuma dessas ferramentas foi usada nesta etapa de resumo.

---

## 11. O que depende do proprietário

1. Autorizar (ou não) a nova distribuição do A/B: novo produtor, nova chave, control nos dois braços.
2. Confirmar revogação/rotação das credenciais listadas no checklist.
3. Fornecer/validar os pareceres humanos (#9925 e A/B).
4. Decidir sobre limiar do score 0–100 (hoje não existe).
5. Autorizar separadamente qualquer merge, deploy, ativação de rota do Gate ou publicação.

Enquanto isso, o trabalho técnico continua local, com testes focados, sem tocar produção.
