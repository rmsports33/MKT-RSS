# Radar de pesquisa de produtos e palavras-chave — 14/12/2026

## Princípio

O projeto mede três coisas diferentes e nunca as confunde:

| Sinal | Fonte | O que mede | O que NÃO mede |
|---|---|---|---|
| Sugestão | Google Autocomplete | termos que as pessoas digitam | volume, demanda, tendência |
| Índice | Google Trends (7 dias) | interesse relativo 0–100 | volume absoluto, vendas |
| Exposição | Search Console (export) | impressões/cliques do próprio site | mercado, concorrência |

Nenhum sinal aprova pauta, verifica fato ou autoriza publicação. Toda saída
carrega `publication_authorized: false` e exige revisão humana.

## Módulos

### Já existentes (preservados)

- `mkt_flow_p0/keyword_research.py` — autocomplete gratuito.
- `mkt_flow_p0/research_signals.py` — adaptadores autocomplete/Trends.
- `mkt_flow_p0/demand_normalization.py` — janela de 7 dias fechados.
- `mkt_flow_p0/opportunities.py` — contrato de demanda e triagem de candidatos.
- `mkt_flow_p0/demand_evidence.py` + `demand_evidence_turso.py` — evidência
  imutável com SHA-256 e replay.
- `mkt_flow_p0/demand_queue_binding.py` — vínculo somente leitura com a fila.
- `mkt_flow_p0/live_queue_demand.py` — candidato a partir da fila real.
- `mkt_flow_p0/prioridade_editorial.py` — nota heurística 1–10.
- `mkt_flow_p0/product_catalog.py` + `mkt-flow-escrita/pautas/catalogo-produtos.json`
  — catálogo editorial de referência (18 produtos).

### Novos

| Módulo | Função |
|---|---|
| `mkt_flow_p0/keyword_research.py` (ampliado) | `expandir_consultas` (sementes de compra, pergunta e comparação), `classificar_intencao`, `package_record`; cache em disco opcional (`CONEXO_KEYWORD_CACHE_DIR`) |
| `mkt_flow_p0/product_radar.py` | Relatório por produto: consultas, clusters por intenção, catálogo, deduplicação, demanda, score; radar de títulos |
| `mkt_flow_p0/search_console.py` | Importação CSV/JSON do Search Console; série de 7 dias exata ou recusa com motivo |
| `mkt_flow_p0/search_console_oauth.py` | Conector OAuth somente leitura da API oficial; token privado fora do repositório |
| `mkt_flow_p0/pauta_signals.py` | Quatro tipos de sinal separados, com hash, validade e vínculo revisável à pauta |
| `mkt_flow_p0/market_signals.py` | Autocomplete público (Bing, DuckDuckGo, YouTube) como proxy de mercado, nunca volume |
| `mkt_flow_p0/demand_history.py` | Histórico privado imutável e comparação de direção entre snapshots |
| `mkt_flow_p0/trending_br.py` | Termos em alta agora no Brasil via RSS público do Google Trends; relevância por catálogo e tema |
| `mkt_flow_p0/opportunity_score.py` | Score multi-sinal versionado com cobertura e breakdown |
| `mkt_flow_p0/pauta_promotion.py` | Ponte revisada evidência → fila, somente com confirmação e revisor humanos |
| `research.py` | CLI unificada |

## Correções de contrato

1. **Fallback sintético deixou de ser padrão.** `sugerir_keywords_review`
   retorna `[]` sem autocomplete; sementes só com `usar_fallback=True`
   (consumidores legados). Semente não é sugestão observada.
2. **Registro honesto no pacote canônico.** `pipeline_rss` passa
   `keyword_research=package_record(kws)`; `SUGESTOES_OBSERVADAS` não é `PASS`,
   então o estágio continua `research` até haver medição de 7 dias.
3. **Catálogo antes da regex.** `live_queue_demand.choose_existing` tenta o
   catálogo (`CANDIDATE_MATCH`); a regex `ENTITY` vira fallback e ambiguidade do
   catálogo bloqueia a pesquisa.
4. **Motivo persistido na fila.** `fila_pautas.registrar` grava `item["motivo"]`,
   permitindo rastrear a evidência que originou a pauta.
5. **Leitura leve da fila.** `fila_pautas.listar_todas` evita avaliação de
   oportunidade por linha ao deduplicar.

## CLI

```bash
# Radar de um produto (offline com --consultas; rede só para autocomplete)
python research.py produto "Samsung Galaxy S26 FE"
python research.py produto "Samsung Galaxy S26 FE" --consultas consultas.json \
    --search-console export.csv --history-dir output/demand_history --queue --json

# Produtos reconhecidos em títulos (arquivo ou fila)
python research.py radar --entrada titulos.json
python research.py radar --queue --queue-limit 200

# Search Console
python research.py search-console export.csv
python research.py search-console export.csv --query "galaxy s26 fe"

# Search Console via API OAuth (uma autorização no navegador)
python research.py search-console --autorizar
python research.py search-console --listar-sites
python research.py search-console --site "https://conexotech.com.br/" --dias 7
python research.py search-console --site "https://conexotech.com.br/" \
    --dias 7 --history-dir output/demand_history
python research.py search-console --site "https://conexotech.com.br/" \
    --dias 28 --observacao
python research.py produto "Samsung Galaxy S26 FE" \
    --search-console-site "https://conexotech.com.br/"

# Proxy de mercado por autocomplete público (não é volume)
python research.py mercado "soundbar" --json

# Trends (exige trendspyg) + histórico
python research.py trends "iphone 17" "galaxy s26" --history-dir output/demand_history
python research.py historico --termo "iphone 17"

# Termos em alta agora no Brasil (RSS público, sem chave)
python research.py tendencias
python research.py tendencias --queue --limit 30

# Promoção para a fila: sem confirmação, apenas lista pendências
python research.py promover --candidate candidato.json
python research.py promover --candidate candidato.json --confirm \
    --reviewer NOME --reason "pauta validada contra a fonte oficial"
```

`--output` grava JSON em arquivo novo (nunca sobrescreve).

## Consistência parcial (3–7 dias)

Sete dias deixaram de ser pré-requisito para existir pesquisa: são o critério de
**consistência**. `search_console.avaliar_consistencia` usa a mesma janela de 7
dias e pontua:

- **Cobertura (40%)** — quantos dias têm dados dentro da janela.
- **Sustentação (35%)** — quantos dias alcançam ao menos metade do pico.
- **Equilíbrio (25%)** — o inverso da concentração no maior dia.

Classificação: `EVIDENCIA_INSUFICIENTE` (<3 dias), `PICO_ISOLADO` (um dia
concentra ≥60%), `DESATUALIZADO` (último dia >72h), `CONSISTENTE_FRACO`,
`CONSISTENTE_MODERADO` e `CONSISTENTE_FORTE` (≥75 pontos e ≥5 dias).
Só `MODERADO`/`FORTE` são elegíveis para pesquisa.

O contrato estrito continua separado: apenas 7 dias consecutivos recentes
produzem `SINAL_OBSERVADO`. Evidência parcial vira
`SINAL_PARCIAL_CONSISTENTE`, entra no score com teto de **0,85** (a série
completa vale 1,0) e nunca representa volume absoluto. Search Console mede a
exposição do próprio site; um pico de promoção relâmpago aparece como
`PICO_ISOLADO` mesmo com 7 dias completos.

A pontuação acompanha a ponte para a fila: `pauta_promotion` registra o sinal e
recomenda `PROSSEGUIR` (≥55) ou `COLETAR_MAIS_DIAS`, mas a decisão continua
humana. Com `--history-dir`, cada consistência é gravada no histórico imutável e
comparada com a execução anterior na próxima rodada.

## Contratos de saída

- Radar: `conexo-product-radar/1`, com `human_review_required: true`.
- Radar de títulos: `conexo-product-radar-titulos/1`; aceita linhas da fila e
  devolve distribuição por estado e nota editorial heurística por produto.
- Search Console: `conexo-search-console-import/1`, `mede_somente_site_proprio: true`.
- Consistência: `conexo-search-console-consistency/1`.
- Histórico: `conexo-demand-history/1`, um arquivo 0600 por snapshot.
- Score: `conexo-opportunity-score/2`, `audiencia_medida: false`.
- Promoção: `conexo-pauta-promotion/1`; sem confirmação retorna
  `AGUARDA_CONFIRMACAO_HUMANA` e não toca no banco.

## Limites e pendências do proprietário

- **Search Console**: importação de arquivo exportado continua suportada; o
  conector OAuth (`search_console_oauth.py`) consulta a API oficial em modo
  somente leitura. A autorização depende da credencial do proprietário; sem
  ela o CLI falha fechado, nunca inventa dados. Tutorial:
  `docs/SEARCH_CONSOLE_OAUTH_20261214.md`.
- **Trends**: `trendspyg` é opcional; sem ele, o estado é
  `PROVEDOR_NAO_INSTALADO`, nunca demanda zero.
- **WordPress**: deduplicação aceita um JSON de títulos/URLs publicados. Leitura
  autenticada direta não foi adicionada para não exigir credenciais no radar.
- **Volume absoluto de busca**: não existe fonte gratuita confiável no projeto;
  o campo permanece `null` em todas as saídas.

## Validação executada

- 50 testes novos: expansão/intenção, Search Console (série estrita e
  consistência parcial), histórico, score, promoção, radar (catálogo antes da
  regex, estados da fila) e tendências do momento.
- Suíte completa executada: 2135 passed, 7 skipped, 7 failed. Seis falhas
  passam isoladas (poluição de ordem/ambiente da suíte). A sétima era um mock
  desatualizado em `test_pipeline_versioning_integration.py`, confirmado no
  commit-base e corrigido neste trabalho.
- 135 regressões de fila, demanda, oportunidades, catálogo, pipeline RSS e
  pesquisa.
- 61 regressões adicionais da fila e transporte editorial (1 skip de ambiente).

Comandos:

```bash
python -m pytest tests/test_keyword_expansion.py tests/test_search_console.py \
  tests/test_demand_history.py tests/test_opportunity_score.py \
  tests/test_pauta_promotion.py tests/test_product_radar.py -q
```
