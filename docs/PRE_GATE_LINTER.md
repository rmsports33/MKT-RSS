# Linter determinístico pré-Gate — Fase 1

> **Fonte:** `mkt_flow_p0/intake_linter.py` · **Teste:** `tests/test_intake_linter.py`
> Este documento é a intenção; o código é a autoridade. Se divergirem, vale o código.

Data: 21/12/2026. Status: implementado localmente, somente leitura.

Revisor aponta, nunca aprova. O linter roda sobre rascunho Markdown
local + pacote `conexo-intake/1`, reutiliza `validate_intake` e
`validate_generated` e devolve relatório `conexo-draft-review/1`
(JSON + resumo Markdown) com fingerprint da versão revisada.
`publication_authorized` é sempre `false`; o Gate humano decide.

## Uso

```bash
python -m mkt_flow_p0.intake_linter \
  --intake pautas/inbox/<pauta>.intake.json \
  --draft <rascunho.md> [--expected-score 7.9] [--out relatorio.json]
```

Exit code 1 quando há bloqueador; 0 quando só há avisos ou nada.

## Conferências

- Bloqueadores do pacote (`gate_blockers`) como BLOCKER.
- Referências `[cN]`/`[sN]` válidas e URLs só das fontes do pacote.
- Preço datado dentro da validade de 7 dias (decisão de 21/12/2026);
  vencido é bloqueador, nunca correção automática.
- Links internos no máximo 3 (D3), sem quota mínima.
- Review/comparativo: declaração de método documental obrigatória e
  atribuição "medido por [canal]".
- Nota declarada igual à calculada, quando `--expected-score` é dado.
- Estrutura mínima (título, seções) e placeholders como bloqueador.
- Mídia: capa presente, alt text e crédito registrados.

## Fora de escopo (fases seguintes)

Camada semântica/visão com IA (Fase 2), correções com diff (Fase 3),
leitura do rascunho no WordPress e ligação ao Gate de produção.
O Revisor Único (`revisor_qualidade_unico.py`, 13 checks) continua
sendo o parecer sobre snapshot WordPress; este linter cobre o
rascunho local anterior à criação do draft.
