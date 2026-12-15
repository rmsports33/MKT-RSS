# Rota 1 — rascunho de comparativo via MCP (15/12/2026)

## Decisão do proprietário

Autorizada em 15/12/2026: criar **rascunho** do CPT comparativo pela ferramenta
`create_comparativo` que o site já expõe, com flag explícita e **sem
publicação**. A rota assinada do Gate para o CPT comparativo continua pendente
nos outros repositórios.

## Como funciona

- `wp_publisher.rascunho_mcp_ativo()` exige `COMPARATIVO_RASCUNHO_MCP_ENABLED`
  em `{1, true, yes, on}`.
- `wp_publisher.publicar_comparativo` valida o contrato (estrutura + gate de
  valor por produto), recusa documento HTML completo, exige a flag e chama
  `create_comparativo` via `executar_ferramenta_mcp(..., permitir_escrita=True)`.
- A escrita MCP é limitada a essa ferramenta; todas as outras continuam
  somente leitura.
- O servidor precisa devolver `post_id` e `status=draft`. Qualquer outro
  status é erro explícito, com o `post_id` junto para inspeção.
- Readback REST: `GET /wp-json/wp/v2/comparativo/{id}?context=edit` confirma
  existência, tipo e status. Os metas do CPT não são expostos pelo REST; a
  prova deles é a resposta do MCP.
- `comparativo_flow` mantém dry-run por padrão e usa a mesma flag.

## Limites

- Nunca publica: o servidor fixa `post_status = draft`.
- Coleta automática de preço: somente Shopee (Amazon e Mercado Livre sem
  acesso do proprietário).
- A publicação assinada do comparativo continua fora deste repositório.

## Evidência

**181 testes** focados aprovados (contrato, fluxo, publicador e redator).
