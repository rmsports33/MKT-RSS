# Fase 2 — Review gerado pelo motor (10/12/2026)

Fonte da verdade: Contrato Review v1 (Fase 0, `conexo-os/docs/REVIEW_GENRE_CONTRACT_V1.md`,
commit e7a31b16) e as decisões D1–D5 adotadas por Reinaldo em 10/12/2026.
Trabalha na branch `fase1-origem-autoral`, sem merge, sem publicação, sem
escrever no WordPress e sem tocar no Gate. PENDING_HUMAN_REVIEW nunca
autoriza publicar.

## O que foi criado

| Arquivo | Papel |
|---|---|
| `mkt_flow_p0/review_contract.py` | Contrato estruturado do review: template (resumo, ficha oficial, critérios, prós/contras, preço datado, veredito em 1 frase, FAQ), validador de coerência e renderizador. Espelha `comparativo_contract.py` como modelo de estrutura. |
| `mkt_flow_p0/review_flow.py` | Fluxo: pauta autoral (Fase 1) → review → pacote com artigo + hash revalidado. Nunca escreve no WordPress. |
| `tests/test_review_contract.py` | 28 testes do contrato (positivos + negativos obrigatórios). |
| `tests/test_review_flow.py` | 20 testes do fluxo, do pacote com artigo e do bloqueio do transporte. |
| `scripts/gerar_golden_set_fase2.py` | Golden set do lote piloto de 4 produtos (issue #102). |
| `output/fase2_golden/` | Pautas, redações de demonstração, saídas e relatório do golden set. |

## Regras que o validador impõe (fail-closed)

- **Ficha só do fabricante:** cada especificação precisa de `fonte_url` entre
  as fontes oficiais declaradas na pauta; varejo/marketplace/agregador nunca
  é fonte de spec; ausência vira `— não informado` (tabela) ou `não divulgado
  pela fabricante` (texto) — nunca chute.
- **Preço só com evidência:** produto + valor + loja + data de captura; preço
  sem data bloqueia o artigo; sem preço, o texto diz `preço não divulgado` e
  nenhum valor monetário aparece.
- **Vídeo só aprovado por humano:** sem aprovação, o artigo não tem seção de
  vídeo e não é review (cai para ficha); medida de terceiro entra sempre como
  `medido por [canal]`; `assisti` nunca aparece.
- **Nota 0–10 coerente com o veredito:** fora de 0–10 rejeita; veredito forte
  (`vale a pena`, `recomendado`) exige evidência forte (ficha completa + vídeo
  aprovado + preço datado); veredito tem exatamente 1 frase.
- **Disclosure de afiliado** visível quando há link comercial.
- **Índice interno de prontidão (0–100):** mede completude para a revisão
  humana; nunca é critério de publicação e nunca aparece como nota (D2).

## Abaixo do piso (D5)

Sem vídeo-review aprovado por humano, a pauta de review é revalidada como
guia (que mantém todas as outras travas) e o fluxo devolve a ficha
renderizada — sem nota, sem veredito, sem seção de vídeo — com
`classificacao: "ficha"`. Abaixo do piso o artigo não se chama review.

## Pacote com artigo e transporte

`anexar_artigo_ao_pacote` anexa o texto gerado ao pacote autoral da Fase 1
sem alterar a proveniência da Fase 1 (`content_sha256` continua sendo o hash
de pauta+briefing): o hash do artigo vive em `origin.evidence.article_sha256`
e em `artigo.content_sha256`, e o `handoff_version_sha256` é recalculado.
`validar_pacote_com_artigo` revalida tudo, incluindo texto adulterado.

O transporte assinado (`editorial_transport.publish_package`) continua
bloqueando stage/publish para pacotes sem artigo — `bloqueio_transporte_por_conteudo`
espelha só essa checagem de conteúdo/hash, sem chamar o transporte e sem
autorizar nada. O envelope canônico e o Gate continuam sendo o único caminho
para stage/publish.

## Uso

```bash
python pipeline_rss.py --origem-autoral pauta.json --handoff-dir output/fase1  # Fase 1
python -m mkt_flow_p0.review_flow --pauta pauta.json --redacao redacao.json \
    --output-dir output/fase2 --origem-redacao manual_demo
```

A redação chega pronta em JSON (`lede`, `criterios`, `pros`, `contras`,
`nota`, `veredito`, `faq`, `disclosure?`, `ficha_ausente?`). A origem da
redação é registrada no pacote: `provedor` (texto de LLM) ou `manual_demo`
(demonstração declarada a partir dos fatos da pauta, sem fato novo).

## Golden set (lote piloto, issue #102)

`python scripts/gerar_golden_set_fase2.py` — relatório em
`output/fase2_golden/RELATORIO_GOLDEN_SET_FASE2.md`. Resultado em 10/12/2026:

| Produto | Resultado |
|---|---|
| Galaxy S26 FE | Pauta bloqueada: imagem sem direitos confirmados |
| Hisense QD6SF | Pauta bloqueada: imagem sem direitos confirmados |
| ViewFinity S7 32" 4K | Ficha gerada (abaixo do piso D5: sem vídeo aprovado); 10/10 especificações coincidem com o protótipo |
| Galaxy Tab S10 FE | Pauta bloqueada: imagem sem direitos confirmados |

**Nenhum review foi gerado** — nenhum dos 4 tem vídeo-review aprovado por
humano, e nenhum preço datado foi capturado nas páginas oficiais consultadas.
Isso é o resultado honesto do golden set, não uma falha do fluxo: os testes
provam o caminho de review com fixtures; o que falta é insumo humano
(aprovação de vídeo, direitos de imagem, captura de preço), não código.

## Tema WordPress (repo `-site-conexotech`, branch `fase2-review-campos`)

- Campo de data de captura no buybox: `_conexo_loja_{1,2,3}_data` (meta box
  + save com validação + exibição em `single-review.php`; preço sem data
  exibe `data de captura não informada`).
- Selo condicional: novo meta `_conexo_metodo` (`documental` padrão |
  `testado_em_maos`); reviews documentais exibem o selo `NÃO TESTADO EM
  MÃOS • FICHA OFICIAL`; o selo `DADOS CONFERIDOS • ESCOLHA DO EDITOR`
  só aparece para `testado_em_maos`. Núcleo do Gate não tocado (não está
  no repo).

## Pendente para a Fase 3

1. Aprovação humana de 1 vídeo-review por produto (Reinaldo).
2. Imagem com direitos confirmados para S26 FE, QD6SF e Tab S10 FE.
3. Captura datada de preço para os 4.
4. Redação por provedor (`origem_redacao=provedor`) em vez de `manual_demo`.
5. Posts sociais só a partir de artigo já publicado (Fase 3), sem fato novo.

## Homologação — Fase 4 (10/12/2026)

- **Status: HOMOLOGADO.** Testes: `tests/test_review_contract.py` (30) +
  `tests/test_review_flow.py` (18), todos passando (suíte dos 4 arquivos
  novos das Fases 1–3: 102 passed, 0 failed). Suíte completa da branch:
  80 failed / 1904 passed / 12 skipped, lista de falhas idêntica à do
  master — 0 regressões.
- E2E Fase 4 reproduziu o golden set: ViewFinity S7 sai como ficha
  (abaixo do piso D5, sem vídeo aprovado), pacote + hash válidos,
  transporte bloqueado sem artigo; nenhum dos 4 produtos do lote piloto
  virou review. Redação por provedor (`origem_redacao=provedor`) continua
  não homologada — o E2E usou `manual_demo`.
- Observação: a frase de método da ficha diz "cruzada com vídeo-review
  aprovado e preços datados" mesmo sem vídeo nem preço (a lede corrige);
  tornar a frase condicional às ausências (pendência registrada na
  homologação).
- Detalhes: `conexo-os/docs/HOMOLOGACAO_FASES_0_3.md` (commit `6c4791e8`,
  `main` do `conexo-os`). Nenhum merge foi executado; a decisão de merge
  fica com o Reinaldo.
