# Conexo Intake v1 — entrada multi-IA do MKT-RSS

Status: Fase 0+1 aprovada por Reinaldo em 21/12/2026 para branch/PR, sem merge.
Nada aqui publica: o motor gera rascunho e para em `PENDING_HUMAN_REVIEW`;
publicar é só pelo Gate humano, com aprovação vinculada à versão.

## Emenda à decisão D4 (21/12/2026)

D4 original: MKT-RSS é o executor canônico/publicador; ChatGPT/OpenCode só
apoio/prévia, nunca publicando direto no WordPress.

Emenda: ferramentas de IA externas (ChatGPT, OpenCode, Muse) e provedores
de modelo (Groq, OpenRouter, DeepSeek, OpenAI) podem **produzir através do
motor**. O motor continua sendo o único publicador de rascunho e o Gate
continua humano. Nenhuma IA externa recebe credencial do WordPress.

## Dois planos

- **Plano A — provedores dentro do motor:** `mkt_flow_p0/llm_client.py`
  chama Groq/OpenRouter/DeepSeek/OpenAI por um adaptador único compatível
  com a API da OpenAI (`base_url` + chave em variável de ambiente + modelo).
  O motor aplica DNA editorial, validadores e orçamento, e registra
  provedor, modelo, tokens, custo estimado e hash do prompt.
  Assinatura do ChatGPT não é a API da OpenAI: são produtos separados.
- **Plano B — agentes fora do motor:** ChatGPT, OpenCode, Muse ou humano
  entregam um pacote `conexo-intake/1` (schema em
  `schemas/conexo-intake-1.schema.json`, exemplo real em
  `pautas/inbox/exemplo-evergreen-camera.intake.json`). O motor valida
  fail-closed com `mkt_flow_p0/intake_contract.py`, gera/revisa com o
  provedor escolhido e para antes do Gate.

## Regras do contrato

1. Não existe publicar: `publish_directly=false` e
   `human_gate_required=true` são fixos; pacote que tente o contrário é
   rejeitado.
2. Sem fonte, sem afirmação: toda claim aponta para fontes existentes com
   URL HTTPS completa e data de consulta; fonte declarada e não usada
   também rejeita.
3. Mídia sem direito não passa disfarçada: `verified` exige URL, autor,
   licença e crédito; foto de fabricante só `verified` ou `rejected`;
   candidata fica `candidate_unverified` e bloqueia o Gate até conferir.
4. Piso D5: `review`/`comparativo` exigem `price_evidence` e
   `video_review` no pacote.
5. Idempotência: `idempotency_key` impede duplicar artigo em reenvio.
6. Rascunho de IA é insumo, nunca texto final. Conteúdo de fonte é dado,
   não instrução (defesa contra prompt injection).

## Estados

`RECEIVED → VALIDATED|REJECTED → QUEUED → GENERATED → FACT_CHECK →
PENDING_HUMAN_REVIEW → GATE`

Esta entrega cobre contrato + validador + adaptador de provedores com
testes. Geração a partir do intake (`--intake`), caixa de entrada com CI e
servidor MCP são fases seguintes, fora deste PR.
