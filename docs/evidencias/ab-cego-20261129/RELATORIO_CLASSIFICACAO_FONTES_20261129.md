# Relatório de classificação das fontes — A/B cego — 29/11/2026

Autorização expressa do proprietário para consulta **somente leitura** das URLs.
Nenhum briefing, protocolo, chave A/B, repositório, WordPress, Turso, PR ou produção foi alterado.

## Resumo

| Classificação | Quantidade | Sentido |
|---|---:|---|
| PASS | 22 | Fonte disponível e/ou conteúdo coerente com o registro |
| REVIEW | 1 | Divergência ou limite que exige análise |
| BLOCKED | 2 | Fonte indisponível ou evidência insuficiente |

## Discrepância de escopo

Os 12 briefings congelados contêm **15 URLs**; o conjunto completo de evidências versionadas contém **25 URLs**.
As 10 URLs restantes não foram inseridas nos briefings e não alimentarão as variantes A/B.

## Fontes dos 12 briefings (15 URLs)

| Pauta | URL | Classificação | Evidência |
|---|---|---|---|
| PAUTA-01 | https://assets-ir.tesla.com/tesla-contents/IR/TSLA-Q3-2026-Update.pdf | PASS | PDF extraído com pypdf (33 páginas): 'Optimus production began in Fremont', 'Early Ramp', 'Installed capacity != current production rate'. Coere o briefing PAUTA-01. |
| PAUTA-01 | https://techcrunch.com/2026/10/21/tesla-stars-optimus-robot-production-in-california-as-profit-falls-43/ | PASS | Título ao vivo confirma produção na Califórnia e queda de 43% no lucro. |
| PAUTA-03 | https://time.com/7324233/figure-03-robot-humanoid-reveal/ | REVIEW | HTTP 406 persistente mesmo com cabeçalhos de navegador: bloqueio anti-bot do TIME. Conteúdo não pôde ser comparado por automação; exige leitura humana em navegador. |
| PAUTA-06 | https://www.1x.tech/discover/neo-home-robot | PASS | Página '1X NEO Home Robot'; termos primarily, expansion, plans, availability presentes. |
| PAUTA-05 | https://www.1x.tech/legal | PASS | Página 'Legal'; termos cancellation, deposit, refund, invitation presentes. |
| PAUTA-05 | https://www.1x.tech/order | PASS | Página 'Order NEO'; termos early access, standard, month, deposit presentes. |
| PAUTA-09 | https://www.1x.tech/privacy-policy | PASS | Página 'Privacy Policy | 1X'; é política geral do site, coerente com a ressalva do briefing PAUTA-09. |
| PAUTA-11 | https://www.figure.ai/news/helix-02 | PASS | Página 'Introducing Helix 02: Full-Body Autonomy'; termos Helix, control e January presentes. |
| PAUTA-12 | https://www.figure.ai/news/helix-2-5-zero-shot-30-home-generalization | PASS | Página 'Helix 2.5: Zero-Shot 30-Home Generalization'; termos homes, three, behaviors e September presentes. |
| PAUTA-03 | https://www.figure.ai/news/introducing-figure-03 | PASS | Página oficial 'Introducing Figure 03'; termos hardware, perception, redesign e data Outubro presentes. |
| PAUTA-08 | https://www.gov.br/anatel/pt-br/regulado/certificacao-de-produtos/importacao-para-uso-proprio | PASS | Página da Anatel 'Importação para Uso Próprio'; termos Specific e direct presentes. |
| PAUTA-07 | https://www.gov.br/receitafederal/pt-br/assuntos/aduana-e-comercio-exterior/manuais/despacho-de-importacao/topicos-1/conceitos-e-definicoes/tipos-de-declaracao-de-importacao/declaracao-simplificada-de-importacao-dsi-eletronica | PASS | Página da Receita Federal 'Declaração Simplificada de Importação - DSI Eletrônica'. |
| PAUTA-02 | https://www.lg.com/global/newsroom/news/home-appliance-solution/lg-electronics-presents-lg-cloid-home-robot-to-demonstrate-zero-labor-home-at-ces-2026/ | PASS | Comunicado oficial da LG confirma CLOiD, 'Zero Labor Home' e CES 2026. |
| PAUTA-04 | https://www.unitree.com/R1/ | PASS | Página oficial 'Unitree R1'; termos parameter e safety presentes. |
| PAUTA-10 | https://www.unitree.com/g1/ | PASS | Página oficial do G1; termos caution, direct e performance presentes. |

## Fontes fora dos briefings (10 URLs)

| URL | Classificação | Evidência |
|---|---|---|
| https://conexotech.com.br/category/gadgets/ | PASS | HTTP 200, título coerente. Publicação própria do ConexoTech — disponível, mas não é fonte externa nem está nos briefings. |
| https://conexotech.com.br/figure-03-review-documental-helix/ | PASS | HTTP 200, título coerente. Publicação própria do ConexoTech — disponível, mas não é fonte externa nem está nos briefings. |
| https://conexotech.com.br/lg-cloid-rodas-nota-documental/ | PASS | HTTP 200, título coerente. Publicação própria do ConexoTech — disponível, mas não é fonte externa nem está nos briefings. |
| https://conexotech.com.br/neo-home-robot-6001aae8ec40/ | PASS | HTTP 200, título coerente. Publicação própria do ConexoTech — disponível, mas não é fonte externa nem está nos briefings. |
| https://conexotech.com.br/optimus-producao-fremont-limites-2026/ | PASS | HTTP 200, título coerente. Publicação própria do ConexoTech — disponível, mas não é fonte externa nem está nos briefings. |
| https://conexotech.com.br/optimus-unitree-g1-comparativo-documental/ | PASS | HTTP 200, título coerente. Publicação própria do ConexoTech — disponível, mas não é fonte externa nem está nos briefings. |
| https://conexotech.com.br/unitree-r1-g1-importacao-brasil-guia/ | PASS | HTTP 200, título coerente. Publicação própria do ConexoTech — disponível, mas não é fonte externa nem está nos briefings. |
| https://drive.google.com/file/d/1aSHmwNGmGDKJrddngDYFoUC2tAx3_TKW/view?usp=drivesdk | BLOCKED | HTTP 401: exige autenticação. Fora dos 12 briefings; não usada como fonte do A/B. |
| https://github.com/rmsports33/-site-conexotech/pull/72 | BLOCKED | HTTP 404: PR não encontrado. Fora dos 12 briefings; não usada como fonte do A/B. |
| https://www.gov.br/receitafederal/pt-br/assuntos/aduana-e-comercio-exterior/manuais/despacho-de-importacao/topicos-1/procedimentos-preliminares/outros-controles-1/anatel | PASS | HTTP 200, página 'ANATEL — Receita Federal'. Fora dos briefings. |

## Exceções em detalhe

1. **TIME (PAUTA-03) — REVIEW.** HTTP 406 com User-Agent padrão e também com cabeçalhos completos de navegador Chrome. 
   Não é evidência de que o artigo foi removido; é bloqueio automático. A reportagem independente sobre limitações da demonstração 
   precisa de leitura humana em navegador antes de sustentar o briefing.
2. **Tesla IR PDF (PAUTA-01) — PASS após extração.** A verificação automática inicial não leu PDF; 
   foi feita extração com `pypdf` (33 páginas) e confirmado 'Optimus production began in Fremont' e 'Early Ramp'.
3. **Google Drive — BLOCKED.** HTTP 401 exige login; fora dos briefings.
4. **GitHub PR #72 — BLOCKED.** HTTP 404; fora dos briefings.

## Conclusão

- Das 15 fontes efetivamente usadas nos briefings: **14 PASS, 1 REVIEW, 0 BLOCKED**.
- A única ressalva é a fonte TIME do PAUTA-03 (REVIEW). As demais pautas seguem com fontes confirmadas.
- Nenhuma fonte foi alterada ou acrescentada aos briefings congelados.

## Bloqueios restantes para o A/B cego

1. Resolver a REVIEW do PAUTA-03 por leitura humana do artigo do TIME, ou manter o briefing com ressalva explícita.
2. Confirmar três avaliadores humanos independentes.
3. Definir quem produz as 24 variantes e quem apenas pontua (produtor não avalia).

Consulta realizada em: 2026-11-29T20:30:08.906703+00:00.
Dados brutos: `RELATORIO_VERIFICACAO_FONTES_20261129.json`.
Fim do relatório.
