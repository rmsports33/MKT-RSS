# Demanda e Top 10 por segmento — método operacional

**Data:** 15/12/2026 · **Status:** implementado e testado; dados reais parciais.

## O que já está no projeto

- **Search Console por exportação e por API OAuth** (`search_console.py`, `search_console_oauth.py`), somente leitura, token fora do repositório.
- **Autocomplete** como sugestão de consulta e enriquecimento de prompt; nunca como volume.
- **Google Trends** por `research_signals.trends()` + normalização de 7 dias; provedor falho ou limitado vira indisponível explícito.
- **Evidência e histórico de demanda** com hashes, expiração e comparação somente entre mesma fonte e mesma consulta.
- **Radar por produto** (`product_radar.py`) e fila com heurística lexical separada de demanda medida.
- **Catálogo editorial** (`catalogo-produtos.json`) agora com `segmento` em todos os 38 produtos.

## Universo atual do catálogo

| Segmento | Produtos |
|---|---:|
| smartphones | 24 |
| notebooks | 2 |
| tvs | 4 |
| tablets | 1 |
| monitores | 1 |
| audio | 2 |
| wearables | 1 |
| consoles | 1 |
| drones | 1 |
| acessorios | 1 |
| **Total** | **38** |

Vinte produtos foram acrescidos a partir de páginas oficiais brasileiras localizadas em 15/12/2026 (linhas Samsung Galaxy S26/Z, Apple iPhone Air/17e/18 Pro/Duo, Xiaomi 17T/Redmi Note 17/POCO F9, LG OLED evo C6, TCL C7K e Sony WH-1000XM6). Ao todo, 27 produtos têm `fonte_oficial_url` registrada.

Este é o universo editorial atual, não o censo anual completo dos fabricantes. Novos produtos devem entrar pelo catálogo antes de poderem ser ranqueados.

Sete produtos já têm `fonte_oficial_url` registrada a partir das curadorias versionadas; cinco estão com disponibilidade brasileira marcada como `confirmada`. Os demais permanecem sem fonte oficial registrada ou com situação `nao_confirmada`, `revisar_ciclo` ou `revisar_sku` - nenhum campo foi inferido de varejo.

Na expansão de 15/12/2026, 27 dos 38 produtos têm fonte oficial registrada a partir das curadorias versionadas e das páginas oficiais brasileiras localizadas na data.

## Verificação OAuth (15/12/2026)

- Propriedades retornadas: `https://conexotech.com.br/` como proprietária e o domínio como usuário não verificado.
- Últimos 28 dias consultados: 16/11 a 13/12/2026, 189 linhas e 23 páginas.
- Maiores páginas por impressões: guia HDMI ARC (119), Galaxy S26 Ultra (73), TCL 50P7L (67) e comparativo A54 vs Redmi Note 13 (52).
- Nas consultas ligadas diretamente aos aliases do catálogo, ainda não houve exposição suficiente para ranquear produtos novos. O Search Console serve prioritariamente para atualizar cobertura existente e medir resultado posterior.

## Comando único

```powershell
python research.py top10 --catalogo mkt-flow-escrita/pautas/catalogo-produtos.json --search-console-site "https://conexotech.com.br/" --search-console-dias 28
```

Com Trends:

```powershell
python research.py top10 --segmento smartphones --search-console-site "https://conexotech.com.br/" --search-console-dias 28 --trends
```

Preços datados opcionais:

```json
{"produto-id": {"preco": 1999.90, "data_captura": "2026-12-15", "fonte": "loja oficial"}}
```

```powershell
python research.py top10 --precos precos.json
```

## Método de ranking

1. Agrupar pelo `segmento` do catálogo.
2. Search Console: impressões/cliques de consultas que correspondem ao alias exato do produto.
3. Trends: lotes de até 5 termos por segmento. Para mais de cinco produtos, o primeiro produto atua como âncora repetida em todos os lotes; as médias são convertidas em razão sobre a âncora antes de qualquer comparação entre lotes.
4. Autocomplete não entra no score.
5. Faixa de preço: derivada somente de preços com valor, fonte e data; ausentes ficam em `sem_preco_datado`.
6. Componentes mantidos separados: `trends_percentil`, `search_console_proprio` e `nota_editorial_preliminar`.
7. Produto já coberto recebe `atualizar_ou_usar_em_comparativo`; produto sem cobertura recebe `review_individual_candidato`.
8. Comparativos são sugeridos apenas entre produtos do mesmo segmento e mesma faixa relativa; havendo somente faixas adjacentes, o par de preços mais próximos pode ser sugerido explicitamente como adjacente.

## Limites honestos

- Top 10 significa “até dez”, nunca forçar dez quando o segmento tem menos produtos.
- O score é orientação editorial, não volume de busca nem probabilidade.
- Médias do Trends de lotes diferentes só são comparáveis pela âncora; sem âncora válida, a comparação é apenas intra-lote.
- Falha ou `429` do provedor gera `INDISPONIVEL` e não deve ser repetida em massa.
- Search Console mede somente o próprio site e não descobre produtos ainda não cobertos.
- Nenhum resultado autoriza pauta automática, escrita no WordPress ou publicação.

## Primeira execução real

- Relatório somente Search Console: `output/top10/top10-todos-sc-20261215.json` (v1), `output/top10/top10-todos-sc-20261215-v2.json` (com fonte oficial e disponibilidade por produto) e `output/top10/top10-todos-sc-precos-20261215.json` (com os cinco preços oficiais datados da Apple).
- Relatório smartphones com Trends: `output/top10/top10-smartphones-sc-trends-20261215.json` e a repetição ancorada `output/top10/top10-smartphones-sc-trends-20261215-v2.json`.
- Preços datados usados: `output/top10/precos-datados-20261215.json` (Apple Brasil, lidos em 15/12/2026).
- Na execução com Trends ancorado, o provedor respondeu `RateLimitError` nos dois lotes; o relatório manteve os sinais como ausentes e preservou apenas o componente editorial preliminar. Não houve nova tentativa em massa.

## Próximo passo operacional

Expandir o universo anual por fabricante com URL oficial, ano, variante e situação no Brasil. Depois, repetir a coleta do Search Console e uma única rodada de Trends por segmento quando o provedor estiver disponível. Promover candidatos somente com revisão humana.
