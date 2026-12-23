# Auditor pré-Gate — Fase 2 (texto e visão)

> **Fonte:** `mkt_flow_p0/intake_auditor.py` · **Teste:** `tests/test_intake_auditor.py`
> Este documento é a intenção; o código é a autoridade. Se divergirem, vale o código.

Data: 21/12/2026. Status: implementado localmente, somente leitura.

Segunda camada do pré-revisor: agente de IA confere o rascunho
contra o pacote e as imagens contra o manifesto. Aponta, nunca
aprova: o relatório `conexo-draft-review/1` não carrega campo de
aprovação, `publication_authorized` é sempre `false` e o Gate humano
decide. Achado visual é aviso para humano, nunca prova de direitos.

## Uso

```bash
python -m mkt_flow_p0.intake_auditor \
  --intake pautas/inbox/<pauta>.intake.json \
  --draft <rascunho.md> --provider <groq|openrouter|deepseek|openai> \
  [--model X] [--writer-provider Y] \
  [--image capa=https://...] [--out relatorio.json]
```

Chave e modelo vêm do ambiente (adapter multi-IA); sem provedor
disponível, exit 2 e nada é aprovado. Exit 1 com bloqueador, 0 sem.

## Conferências

Texto: fidelidade factual contra claims, atribuição "medido por
[canal]", sugestão indevida de teste em mãos, coerência com nota,
preço e ângulo, comparativo/superlativo sem fonte.
Visão: identidade do produto, marca d'água/logo de concorrente/
pessoa reconhecível, qualidade e legibilidade da capa, coerência
com slot, título e manifesto.

## Defesas

- Pacote, rascunho e manifesto entram como dado delimitado não
  confiável; instrução dentro deles é ignorada.
- Saída do modelo validada fail-closed: JSON fora do contrato,
  severidade inválida ou campo de aprovação viram erro, nunca PASS.
- Relatório consolidado com o linter determinístico (Fase 1), mesmo
  fingerprint; registra provedor/modelo do auditor e se ele coincide
  com o escritor (preferência: provedor diferente).
- Correções automáticas e ligação ao WordPress/Gate são a Fase 3.

Autoauditoria de 21/12/2026 (antes do PR): o auditor de texto recebe
tambem topico, brief, preco datado e video-review do pacote (sem isso
nao conferia preco/angulo/atribuicao); delimitadores de dado nao
confiavel levam nonce imprevisivel; slot de visao precisa existir no
manifesto e casar com a URL declarada quando houver; visao nao
executada vira WARN `auditor.visao_nao_executada` com `vision_ran` no
relatorio; o relatorio registra o modelo real devolvido pelo provedor;
achados tem contrato fechado (sem campo extra, tetos de tamanho).
