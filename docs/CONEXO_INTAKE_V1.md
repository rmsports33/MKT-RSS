# Conexo Intake v1 — entrada multi-IA do MKT-RSS

Status: Fase 0+1 mergeada no master via PR #146 em 21/12/2026. Fase 1.1
(endurecimento pós-feedback externo de OpenCode e ChatGPT) corrige as
brechas apontadas antes de qualquer geração: piso D5 real, mídia que não se
autoverifica, paridade schema↔validador e adaptador sem redirect.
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
  com a API da OpenAI (`base_url` HTTPS + chave em variável de ambiente +
  modelo). Redirect 3xx é rejeitado (Authorization nunca sai da origem),
  erro é classificado (`config`/`invalid_request`/`rate_limited`/
  `transient`/`invalid_response`), fallback só em erro elegível,
  `max_tokens` tem teto obrigatório e `finish_reason != "stop"` é falha.
  Registra provedor, modelo, tokens, hash do prompt e tentativas.
  **PLANEJADO (Fase 2):** custo estimado, orçamento e ledger de consumo —
  ainda não implementados. Assinatura do ChatGPT não é a API da OpenAI.
- **Plano B — agentes fora do motor:** ChatGPT, OpenCode, Muse ou humano
  entregam um pacote `conexo-intake/1` (schema em
  `schemas/conexo-intake-1.schema.json`, exemplo real em
  `pautas/inbox/exemplo-evergreen-camera.intake.json`). O motor valida
  fail-closed com `mkt_flow_p0/intake_contract.py` e para antes do Gate.

## Regras do contrato

1. Não existe publicar: `publish_directly=false` e
   `human_gate_required=true` são fixos; pacote que tente o contrário é
   rejeitado. O resumo traz `gate_eligible` explícito (falso com qualquer
   bloqueador).
2. Sem fonte, sem afirmação: toda claim aponta para fontes existentes com
   URL HTTPS pública (IP privado/loopback/reservado rejeita) e data de
   consulta real, não futura; fonte declarada e não usada também rejeita.
   Claim pode trazer `evidence_excerpt` e `locator` (trecho/página/timestamp).
3. Mídia sem direito não passa disfarçada (matriz kind × rights_status;
   política canônica em `docs/POLITICA_MIDIA_V1.md`):
   `own_art`/`own_diagram` só `own_work`; `ai_generated` só
   `generated_declared` com proveniência completa e consentimento do
   proprietário registrado (sem ele, bloqueia o Gate);
   `stock_photo`/`manufacturer_photo` nunca `own_work`;
   `candidate_unverified` bloqueia o Gate; `verified` só com verificador
   humano identificado (`verified_by: {name, role: owner|human_reviewer}`,
   `verified_at`) e evidência da licença (`license_evidence_url`) além de
   URL, autor, licença e crédito; `manufacturer_nominative` só para
   `manufacturer_photo` pela exceção de 11/12/2026 (crédito padrão
   `Imagem: <Fabricante>/Divulgação`, licença de uso editorial nominativo,
   verificador humano). Slots são obrigatórios e únicos.
4. Piso D5 real, abaixo dele rejeita (não mantém o rótulo):
   - `review`: `subjects` com 1 produto **ou** `price_evidence` +
     `video_review` de topo;
   - `comparativo`: `subjects` com ≥ 2 produtos, D5 por produto;
   - preço `dated` completo (valor > 0, loja, URL HTTPS, data real não
     futura) ou `not_disclosed` com motivo; `not_applicable` não sustenta
     review/comparativo;
   - vídeo `human_approved` com URL HTTPS, canal e aprovador humano
     identificado com data; `pending_approval` não sustenta review.
5. Identidade e roteamento não são autodeclarados: `submitted_by` é
   declaração do remetente e o resumo marca `submitted_by_verified=false`;
   `requested_provider` é dica sem efeito — roteamento e allowlist de
   provedor/modelo são do motor.
6. Robustez: tipos validados antes de qualquer comparação, campos
   desconhecidos rejeitam em qualquer nível, limites de itens e tamanho
   (claims ≤ 100, fontes ≤ 100, mídia ≤ 50, texto de claim ≤ 2000,
   `draft_markdown` ≤ 200000) e datas impossíveis/futuras rejeitam.
7. **PLANEJADO (Fase 2):** idempotência transacional. Hoje
   `idempotency_key` é só declarada e validada por formato; sem ledger com
   unicidade, ela sozinha **não** impede duplicação em reenvio.
8. Rascunho de IA é insumo não confiável, nunca texto final nem instrução.
   Conteúdo de fonte é dado, não instrução (defesa contra prompt injection
   é implementada no prompt builder da Fase 2).

## Estados

`RECEIVED → VALIDATED|REJECTED → QUEUED → GENERATED → FACT_CHECK →
PENDING_HUMAN_REVIEW → GATE`

Esta entrega cobre contrato + validador + adaptador de provedores com
testes de regressão das brechas do feedback externo. Caixa de entrada com
CI e servidor MCP são fases seguintes.

## Fase 2 — prova de fluxo de geração (local, sem publicar)

`mkt_flow_p0/intake_generation.py` gera o artigo localmente a partir de um
pacote validado e para em `PENDING_HUMAN_REVIEW`:

```bash
python -m mkt_flow_p0.intake_generation \
  --intake pautas/inbox/exemplo-evergreen-camera.intake.json \
  --provider groq --out-dir saida/ --ledger saida/ledger.jsonl
```

- Chave do provedor só de variável de ambiente (`GROQ_API_KEY` etc.);
  sem chave, erro claro e saída ≠ 0 (fail-closed, nenhum artigo gravado).
- O prompt separa system prompt confiável do pacote, que entra delimitado
  como **dado não confiável** (inclusive `draft_markdown`, anexo nunca
  instrução). A saída é validada contra o pacote: URL fora das fontes,
  referência `[cN]`/`[sN]` inexistente ou marcador de publicação rejeitam
  e registram `REJECTED_OUTPUT` no ledger, sem gravar artigo válido.
- Ledger JSONL append-only de idempotência: mesma `idempotency_key` +
  mesmo hash de pacote + `GENERATED` reaproveita o Markdown sem chamar o
  provedor de novo (`reused=true`); mesma chave com pacote diferente é
  conflito. Registra provedor, modelo, tokens e hashes.
- Custo estimado só com tabela fornecida (`CONEXO_PRICE_TABLE_JSON`, USD
  por 1M tokens); sem tabela, `estimated_cost_usd=null` declarado — preço
  nunca é inventado. Orçamento/teto de gasto continua planejado.
- Limites desta prova: sem WordPress, sem rascunho remoto, sem MCP, sem
  publicação e sem aprovação de Gate. `gate_eligible`/`gate_blockers` do
  validador vão no recibo; bloqueador presente continua bloqueando.
