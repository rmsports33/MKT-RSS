# Fase 1 — Origem autoral no motor (MKT-RSS)

Documento de registro da Fase 1. Não gera review, não gera post social,
não toca no Gate, não escreve no WordPress.

## Decisão: dois origin_kind novos

| kind | Quando usar | Piso de validação |
| --- | --- | --- |
| `ORIGINAL_TOPIC` | Pauta de tema/assunto, sem produto específico | Tema + gênero + ≥1 fonte oficial + imagem licenciada |
| `PRODUCT_DATA` | Pauta de produto (review/comparativo) | Tudo do `ORIGINAL_TOPIC` + especificações só da fonte oficial + vídeo-review aprovado por humano + preço datado ou "não divulgado" |

Dois tipos, não um: as regras de validação diferem de forma material
(produto exige o piso D5; tema não). Os tipos existentes não mudam:
`RSS_LIVE`, `QUEUED_RSS`, `EXTERNAL_PAUTA` e `EXTERNAL_CONTENT`
continuam exatamente como estavam.

## O que a Fase 1 cria

- `mkt_flow_p0/authorial_origin.py` — validação de pauta, briefing a
  partir da pauta, pacote autoral e proveniência. Ponto de entrada:
  `processar_pauta_autoral(pauta, *, output_dir, brief=None)`.
- `mkt_flow_p0/editorial_development.py` — `plan_brief_from_pauta(pauta, *)`:
  variante de `plan_brief_with_provider` que aceita a pauta normalizada
  em vez de `source_text`. O texto-fonte do briefing é montado só com os
  fatos declarados na pauta, cada um com a fonte citada. O `rewriter.py`
  não foi alterado e continua exigindo texto-fonte.
- `mkt_flow_p0/editorial_identity.py` — `TIPOS_ORIGEM` passa a incluir
  `ORIGINAL_TOPIC` e `PRODUCT_DATA`. `normalizar_producao` aceita os
  novos tipos sem nenhuma outra mudança.
- `mkt_flow_p0/editorial_transport.py` — `ORIGENS_ACEITAS_TRANSPORTE`
  inclui os novos tipos. O transporte assinado continua exigindo conteúdo
  de artigo com `content_sha256` correspondente: um pacote autoral da
  Fase 1 não tem artigo e, portanto, continua bloqueado para stage/
  publish até a Fase 2 anexar o texto gerado. O `editorial_broker_transport.py`
  não tem checagem própria de `origin_kind` (verificado): ele recebe o
  pacote já validado por `publish_package`, então nenhuma mudança foi
  necessária ali.
- `pipeline_rss.py` — novo modo `--origem-autoral <pauta.json>`, que exige
  `--handoff-dir`. Valida a pauta, planeja o briefing, grava pacote +
  proveniência e para por aí: nunca escreve no WordPress. Os modos RSS
  não foram alterados.
- `AGENTS.md` — cláusula pétrea atualizada: produto do MKT-RSS agora
  carrega `producer=mkt_rss` e `origin.kind` em
  `RSS_LIVE`, `QUEUED_RSS`, `ORIGINAL_TOPIC` ou `PRODUCT_DATA`.
- `tests/test_authorial_origin.py` — testes puros (sem provedor, rede ou
  WordPress), incluindo todos os negativos obrigatórios.

## Esquema da pauta (JSON)

```json
{
  "kind": "PRODUCT_DATA",
  "slug": "galaxy-s26-fe",
  "titulo": "Galaxy S26 FE: vale a pena em 2026?",
  "genero": "review",
  "tema": "Review documental do Galaxy S26 FE a partir da ficha oficial.",
  "produto": {"nome": "Galaxy S26 FE", "marca": "Samsung"},
  "fontes_oficiais": [
    {"nome": "Samsung BR", "url": "https://www.samsung.com/br/...",
     "fatos": ["..."]}
  ],
  "especificacoes": [
    {"rotulo": "Tela", "valor": "6,7 polegadas AMOLED",
     "fonte_url": "https://www.samsung.com/br/..."}
  ],
  "video_review": {
    "canal": "Canal X", "url": "https://www.youtube.com/watch?v=...",
    "timestamp": "4:32", "fatos": ["..."],
    "aprovado_por_humano": true, "aprovador": "Reinaldo Mendes"
  },
  "preco": {
    "marketplace": "amazon", "preco_br": "R$ 2.999,00",
    "data_captura": "01/12/2026",
    "url_oferta": "https://www.amazon.com.br/dp/...",
    "produto": "Galaxy S26 FE", "vendedor": "Amazon"
  },
  "imagem": {
    "fonte": "Press-kit oficial Samsung",
    "url": "https://www.samsung.com/br/imagem.jpg",
    "licenca": "Press-kit oficial, uso editorial autorizado",
    "direitos_confirmados": true,
    "alt": "Galaxy S26 FE em vista frontal sobre fundo neutro."
  },
  "links_internos": [
    {"url": "https://conexotech.com.br/reviews/...", "title": "..."}
  ],
  "briefing": {"genre": "review", "reader": "...", "need": "...",
               "angle": "...", "contribution": "...", "limits": "..."}
}
```

Regras de validação (fail-closed, `ValueError`):

- Fonte oficial: URL https única, com fatos de 10 a 600 caracteres.
- Especificação: só entra se `fonte_url` for uma das fontes oficiais.
- Vídeo-review: obrigatório para `PRODUCT_DATA` com gênero review/
  comparativo; exige `aprovado_por_humano: true` e aprovador nomeado.
- Preço: ausente é válido e vira "não divulgado". Presente, exige
  valor, data de captura, URL de oferta, marketplace, vendedor e produto
  idêntico. Alternativa `"preco": {"coletar": {...}}` chama
  `price_collector.coletar_preco_produto` e falha fechada sem evidência.
  Atenção: os coletores de marketplace são stubs (TODO) no
  `price_collector.py`; na prática da Fase 1, o caminho operacional é a
  evidência de preço já coletada e declarada na pauta. Nunca se usa a
  data da execução como data de captura.
- Imagem: exige `direitos_confirmados: true`, URL https e licença.
- Teste próprio: `teste_proprio` verdadeiro, ou qualquer fato com
  "testamos", "medi", "uso real" etc., rejeita a pauta.
- Links internos: no máximo 3 (D3), só de conexotech.com.br.
- `briefing` opcional na pauta: se presente, precisa ter o mesmo gênero
  e passa por `normalize_brief`. Sem ele, o briefing é planejado pelo
  provedor (`plan_brief_from_pauta`).

## Uso

```bash
python pipeline_rss.py --origem-autoral pauta.json --handoff-dir output/fase1
```

Saída (sempre `PENDING_HUMAN_REVIEW`, nunca escreve no WordPress):

- `<slug>-pacote-autoral.json` — pacote `conexo-authorial-origin/1`
- `<slug>-proveniencia.json` — mesmo formato externo do ViewFinity S7
  (`output/issue102_artefato/proveniencia.json`): `{proveniencia:
  {evidence, kind, producer, source_url, system}, review_status,
  handoff_version_sha256}`. Diferença documentada: a evidência declara
  `stage: "authorial_origin_fase1"` e `article_generated: false`, e o
  `content_sha256` cobre pauta+briefing, não texto de artigo (que ainda
  não existe na Fase 1). `prompt_sha256` não é declarado, porque não há
  prompt de geração de artigo; o briefing é identificado por `brief_hash`.

Testes:

```bash
python -m pytest tests/test_authorial_origin.py -v
```

## O que ficou pendente / precisa do Reinaldo antes da Fase 2

- Fase 1 não gera artigo: o pacote autoral é insumo validado; a Fase 2
  (review gerado) precisa anexar o texto ao pacote e revalidar o hash.
- Nomes e semântica dos dois `origin_kind` foram decididos aqui
  (dois tipos); se o Reinaldo preferir um tipo só, a mudança é
  localizada em `authorial_origin.py` + `editorial_identity.py` +
  `editorial_transport.py`.
- A Fase 0 só vira canônica quando o texto do Contrato Review v1 for
  aprovado para arquivar em `conexo-os/docs/`; a Fase 1 já implementa
  as decisões D1–D5, mas o documento canônico continua pendente de
  arquivamento.
- Os coletores de preço (`price_collector.py`) continuam stubs: preço
  por coleta automática só funciona quando forem implementados e
  homologados; até lá, preço é evidência declarada na pauta.

## Homologação — Fase 4 (10/12/2026)

- **Status: HOMOLOGADO.** Testes: `tests/test_authorial_origin.py`, 25/25
  passando (suíte dos 4 arquivos novos das Fases 1–3: 102 passed, 0 failed).
  Suíte completa da branch: 80 failed / 1904 passed / 12 skipped, com a
  lista de falhas idêntica à do master no mesmo momento — 0 regressões.
- **Correção de status:** a Fase 0 já é canônica — o Contrato Review v1 foi
  arquivado em `conexo-os/docs/REVIEW_GENRE_CONTRACT_V1.md`
  (commit `e7a31b16`, `main`). A observação acima ("Fase 0 só vira canônica
  quando…") estava desatualizada no momento da homologação e fica
  registrada aqui sem reescrever as regras.
- E2E Fase 4 (ViewFinity S7): pauta → briefing → ficha (abaixo do piso D5,
  sem vídeo aprovado) → pacote + hash → transporte bloqueado sem artigo.
  Nenhum review completo foi homologado — falta insumo humano
  (vídeo aprovado, imagem com direitos, preço datado).
- Detalhes: `conexo-os/docs/HOMOLOGACAO_FASES_0_3.md` (commit `6c4791e8`,
  `main` do `conexo-os`). Nenhum merge foi executado; a decisão de merge
  fica com o Reinaldo.
