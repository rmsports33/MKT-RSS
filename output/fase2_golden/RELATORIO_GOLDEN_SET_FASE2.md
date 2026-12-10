# Golden set Fase 2 — lote piloto (4 produtos, issue #102)

**Data de execução:** 10/12/2026 · **Origem da redação:** manual_demo (escrita pelo executor a partir dos fatos da pauta; nenhum provedor de LLM foi chamado; nenhum fato novo foi criado).
**Nenhum texto foi publicado e nenhum rascunho foi criado no WordPress.** Todos os resultados têm review_status=PENDING_HUMAN_REVIEW.

## Resultado por produto

| Produto | Ação | Classificação | Motivo |
|---|---|---|---|
| Galaxy S26 FE | bloqueado | — | pauta invalida: imagem sem direitos confirmados |
| Hisense QD6SF | bloqueado | — | pauta invalida: imagem sem direitos confirmados |
| ViewFinity S7 32" 4K | abaixo_do_piso | ficha | abaixo do piso D5: sem video-review aprovado por humano |
| Galaxy Tab S10 FE | bloqueado | — | pauta invalida: imagem sem direitos confirmados |

## O que é real e o que é demonstração

- **Real:** especificações lidas das páginas oficiais dos fabricantes em 10/12/2026 (URLs em cada pauta); validação do fluxo; hashes.
- **Real:** a ausência de preço datado — nenhuma das 4 páginas oficiais consultadas exibia preço capturável; todos saem com “preço não divulgado”.
- **Real:** a ausência de vídeo-review aprovado por humano para os 4 — nenhum review foi gerado; o ViewFinity saiu como ficha.
- **Real:** a imagem só do ViewFinity tem direitos documentados (mockup genérico licenciado, manifesto em output/issue102_artefato/image_manifest_pendente.json).
- **Demonstração:** as ledes foram escritas pelo executor a partir dos fatos da pauta (origem_redacao=manual_demo), sem provedor de LLM.

## Comparação com o protótipo ViewFinity

- Fonte do protótipo: `output/issue102_artefato/artigo.md`.
- Especificações coincidentes: 10/10 (todas).
- Protótipo tem frase de método: False (a ficha Fase 2 tem: True).
- Protótipo tem preço datado: False (a ficha Fase 2 tem: False).
- Protótipo cita vídeo-review: False.

Leitura: a ficha Fase 2 carrega as mesmas especificações do protótipo, a partir da mesma fonte oficial, mas dentro do contrato: frase de método no topo, preço declarado como não divulgado e classificação honesta como ficha (abaixo do piso D5). O protótipo, gerado antes do contrato, não passaria no validador da Fase 2 como review — e é por isso que ele continua como protótipo, não como artigo.

## Pendente para a Fase 3

1. **Aprovação humana de 1 vídeo-review por produto** (Reinaldo): sem ela, nenhum dos 4 vira review.
2. **Imagem com direitos confirmados** para S26 FE, QD6SF e Tab S10 FE (o caminho zero-custo é o mockup genérico licenciado, no padrão do ViewFinity, com laudo visual).
3. **Captura datada de preço** (coletor homologado ou captura manual datada na loja oficial) para os 4.
4. **Redação por provedor** (origem_redacao=provedor) em vez de manual_demo, quando o provedor estiver disponível.

## Arquivos

- `pautas/{slug}-pauta.json` — pauta estruturada de cada produto.
- `redacao/{slug}-redacao.json` — redação de demonstração.
- `saidas/{slug}/` — resultado do fluxo (ficha ou bloqueio registrado).
