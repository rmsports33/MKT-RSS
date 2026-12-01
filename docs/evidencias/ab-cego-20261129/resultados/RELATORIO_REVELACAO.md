# Relatório de Revelação — Teste A/B Cego 2026-11-29

Revelação autorizada pelo proprietário em 30/11/2026. Cruzamento entre `mapa_custodia.json` e `notas_juiz1.json`.

## Cruzamento código × produtor × nota

| Código | Produtor | Nota global |
|---|---|---:|
| AB2-001 | A | 9.0 |
| AB2-002 | B | 8.0 |
| AB2-003 | A | 5.0 |
| AB2-004 | B | 4.0 |
| AB2-005 | A | 8.0 |
| AB2-006 | B | 8.0 |
| AB2-007 | A | 7.0 |
| AB2-008 | B | 8.0 |
| AB2-009 | A | 5.0 |
| AB2-010 | B | 4.0 |
| AB2-011 | A | 4.7 |
| AB2-012 | B | 5.0 |
| AB2-013 | A | 8.0 |
| AB2-014 | B | 5.0 |
| AB2-015 | A | 9.0 |
| AB2-016 | B | 4.0 |

## Estatísticas por produtor

| Produtor | n | Média | Mediana | Mínimo | Máximo | Desvio-padrão |
|---|---:|---:|---:|---:|---:|---:|
| A | 8 | 6.9625 | 7.5 | 4.7 | 9.0 | 1.8236 |
| B | 8 | 5.7500 | 5.0 | 4.0 | 8.0 | 1.9086 |

Diferença entre as médias (A − B): **+1.2125**.

## Testes de significância

- Mann-Whitney U: U_A = 45, U_B = 19, U = 19; p bilateral = **0,1777** (exato por enumeração ≈ 0,1804).
- t-test de Student (variâncias iguais): t = 1,2992; gl = 14; p bilateral = **0,2149**.

Nenhum dos dois testes alcança significância estatística convencional (p < 0,05). A diferença observada é direcional, mas não conclusiva.

## Desempenho

O **Produtor A** teve a maior média (6,9625 contra 5,7500), maior mediana (7,5 contra 5,0) e maior nota máxima (9,0 contra 8,0). O Produtor B teve a nota mínima mais baixa (4,0).

**Ressalva obrigatória:** o vencedor foi o **Produtor A**, que compartilha família de modelo com o juiz (`openai/gpt-oss-120b` e `openai/gpt-oss-20b`, ambos OpenAI). Portanto o resultado é **inconclusivo** quanto à superioridade real de A — pode haver favoritismo de família. Se o vencedor tivesse sido o Produtor B (Qwen), o resultado seria mais confiável.

Este relatório não autoriza publicação, merge ou deploy.
