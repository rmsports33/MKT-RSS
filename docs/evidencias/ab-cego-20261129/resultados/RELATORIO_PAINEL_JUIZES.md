# Relatorio do Painel de Juizes ? Teste A/B Cego

Ju?zes dispon?veis: nvidia/nemotron-3.5-lightning:free, openai/gpt-oss-20b.
Gemma 31B e 26B: indispon?veis (429 upstream).

| Codigo | nemotron | gptoss | Mediana geometrica |
|---|---:|---:|
| AB2-008 | 8.5 | 9.0 | 8.746 |
| AB2-014 | 10.0 | 8.0 | 8.944 |
| AB2-012 | 10.0 | 7.0 | 8.367 |
| AB2-002 | 10.0 | 9.0 | 9.487 |
| AB2-016 | 9.7 | 9.0 | 9.343 |
| AB2-006 | 10.0 | 9.0 | 9.487 |
| AB2-004 | 10.0 | 9.0 | 9.487 |
| AB2-001 | 10.0 | 10.0 | 10.000 |
| AB2-013 | 9.0 | N/A | 9.000 |
| AB2-011 | 9.4 | 8.0 | 8.672 |
| AB2-009 | 9.4 | 8.0 | 8.672 |
| AB2-015 | 10.0 | 7.0 | 8.367 |
| AB2-007 | 5.0 | 6.0 | 5.477 |
| AB2-010 | 9.0 | 9.0 | 9.000 |
| AB2-005 | 7.0 | 7.0 | 7.000 |
| AB2-003 | 10.0 | 8.0 | 8.944 |

## Medias por produtor

| Fonte | Produtor A | Produtor B |
|---|---:|---:|
| nemotron | 8.725 | 9.65 |
| gptoss | 7.714285714285714 | 8.625 |
| anterior_gptoss | 6.9625 | 5.75 |
| anterior_nemotron | 7.95 | 9.5875 |
| painel_agregado | 8.266460557666827 | 9.107655732570217 |

## Preferencia do painel agregado

Produtor B

## Comparacao com resultados anteriores

- GPT-OSS sozinho preferiu o Produtor A (ver RELATORIO_REVELACAO.md).
- Nemotron sozinho preferiu o Produtor B (ver RELATORIO_COMPARATIVO_JUIZES.md).
- Painel agregado por mediana geometrica: Produtor B.

Ressalva: o painel prefere B; os juizes de familias distintas convergiram, o que e mais confiavel.

Este relatorio nao autoriza publicacao, merge ou deploy.

## Ressalvas e limitacoes

- **R1 — Instabilidade do GPT-OSS:** o GPT-OSS mudou de voto entre a rodada isolada (A 6,96 > B 5,75) e o painel (A 7,71 < B 8,63). Isso reforca que sua preferencia anterior era instavel e possivelmente enviesada por familia.
- **R2 — Painel com 2 juizes, nao 3:** o Gemma 31B e o fallback 26B falharam com 429 no OpenRouter, e o Google AI Studio direto falhou com 503. O painel operou com apenas 2 juizes (Nemotron e GPT-OSS).
- **R3 — Margem nao confiavel:** a direcao B e consistente, mas a margem numerica exata (8,266 vs 9,108) nao deve ser tratada como precisa. Discordancias de ate 3,0 pontos entre os juizes mostram que o valor absoluto e incerto.
- **R4 — Concordancia na media, nao artigo a artigo:** 10 dos 16 codigos tiveram discordancia >= 1,0 ponto entre os juizes (5 em artigos do Produtor A e 5 do Produtor B — equilibrado, portanto nao favorece nenhum produtor). O Nemotron e sistematicamente mais generoso que o GPT-OSS. A preferencia por B vem das medias, nao de um favorecimento artigo a artigo.
