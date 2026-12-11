# Oficial enriquecido + piloto 9960 — 11/12/2026

## Contexto

Correções manuais em scripts temporários (título, capa, afiliado, marca) geraram
texto bom, mas pacote montado à mão: checks em template, aceite pré-preenchido
e confirmação de direitos declarada além da evidência. O Gate do painel
barrou o que era barrável (imagem do fabricante sem licença documentada);
o resto só se distingue abrindo os scripts. Decisão: **oficializar os insumos
manuais bons e proibir a montagem manual de pacote**.

## Implementado nesta entrega

### Motor (`pipeline_rss.processar_item`)
- `editorial_feedback_inicial`: instrução editorial registrada para a 1ª
  tentativa (o loop oficial já reinjetava a crítica das rodadas seguintes).
- `rodadas_extras` (0–2, padrão 0): amplia o orçamento de revisão de forma
  explícita; tentativas e orçamento ficam em
  `qualidade_editorial.desenvolvimento` (com `genero_sugerido`,
  `fontes_complementares`, `max_tokens_reescrita`).
- `max_tokens_reescrita` (500–8000): tutoriais longos truncavam no teto
  padrão de 2500 tokens; agora é parâmetro auditável.
- Gênero: `sugerir_genero()` em `editorial_substance` — título/resumo com
  “como usar/passo a passo/tutorial” sugere `guia` quando a pauta não
  declara gênero. Briefing declarado continua prevalecendo.

### Pacote canônico (`pacote_canonico_rss`)
- `converter_revisao_substantiva()`: mapeia critérios da revisão assistida
  para os checks do núcleo de forma determinística e fail-closed
  (nota <3 vira PENDING; nunca fabrica PASS). Para `guia`, exige evidência
  localizada de **procedure** (ação, resultado esperado, falha/reversão) —
  foi esse check do núcleo que pegou a primeira montagem manual.
- `gerar_corpo_publicavel()`: roda o core offline + marca de proveniência
  só quando a revisão substantiva é PASS; direitos de imagem exigem
  confirmação explícita do operador.
- Parâmetros honestos novos: `corpo_publicavel`, `wordpress` (entra no
  payload **antes** do hash), `correcoes` declaradas e
  `claims_conferidas` (ateste explícito do operador, nunca automático).
  Sem eles, o pacote nasce `stage=research` com `human_acceptance=PENDING`.

### Testes
`tests/test_oficial_enriquecido.py` (7 testes, offline): sugestão de gênero,
validação de orçamento, conversão com/sem PASS inventado, corpo publicável
exigindo PASS, hash com wordpress e aceite pendente.

## Piloto 9960 (webcam) — resultado

Rodado por `tools/piloto_oficial_enriquecido_9960.py` + diagnóstico por
`tools/piloto_9960_diagnostico.py`, **sem escrita no WordPress**:

- Fluxo oficial com briefing `guia`, feedback de tutorial, 3 fontes
  complementares verificadas (DataReportal, DroidCam, Camo) via
  `contexto_complementar` oficial e `rodadas_extras=1`;
- **PASS na 1ª tentativa**: reader_need 3, editorial_angle 4,
  decision_support 4, voice 3, source_limits 3, brazil_context 4;
- ~1103 palavras (manual: ~947), checklist completo nos dois
  (Vincular ao Windows + QR, Iriun, DroidCam, Camo, Brasil 217 mi,
  permissões, limite 720p);
- Diagnóstico do núcleo após insumos honestos: **errors=[]**; restam
  apenas os bloqueios que são do proprietário por desenho —
  `revisão humana separada pendente` e `aceite humano da versão pendente`.

O WordPress mantém a versão manual do 9960 (já painel-aprovável). O piloto
fica em `output/piloto_9960/` (handoff/pacote/diagnóstico) para decisão:
revisar o texto do piloto como revisão separada e só então montar o pacote
de staging canônico — nunca por script montando checks/aceite.

## Troca aplicada (11/12/2026, a pedido do proprietário)

`tools/trocar_9960_canonico.py` reconstruiu o pacote do handoff salvo com
revisão separada declarada do operador, diagnóstico do núcleo limpo além do
aceite humano e escrita `intent=stage` pelo transporte canônico. O rascunho
9960 agora carrega a versão canônica do piloto (~1100 palavras, título e
excerpt gerados pelo motor, mesma capa documentada), com
`human_acceptance=PENDING`: publicação continua dependendo da assinatura do
proprietário no painel. Para viabilizar a escrita, o builder ganhou:
promoção automática de stage só com insumos completos, `excerpt`/`slug`
derivados do SEO do handoff, `article_id` explícito para vincular a post
existente e `version_sha256` do handoff no payload (como o transporte espera).

## Repos avaliados (adotar partes, não trocar o motor)

- **Yaogui415/newsflow-oss** (MIT): referência de desenho — claim cards,
  organização de evidências, cadeia de aprovação, monitoramento
  pós-publicação. Protótipo, não produção: copiar conceitos, não o sistema.
- **promptfoo/promptfoo**: harness de avaliação com conjunto dourado (~10
  pautas) antes de promover mudanças de prompt/gênero. Próximo passo.
- **langfuse/langfuse**: observabilidade (custo/latência/qualidade por
  chamada). Avaliar self-host leve; não é pré-requisito do piloto.
- **vibrantlabsai/ragas**: ideias de métricas de groundedness
  (a frase está na fonte?) para a checklist de completude/fidelidade.
- **adbar/trafilatura**: benchmarkado na página do Tecnoblog — 807 vs 808
  palavras do extrator atual. **Não adotar agora** (sem ganho medido).
- **searxng/searxng**: metasearch self-hosted para descoberta de fontes
  oficiais complementares; adoção futura, uso interno apenas.
- **langchain-ai/langgraph**: só o conceito de checkpoint/pausa humana;
  trocar o orquestrador agora é custo sem benefício provado.
- **contentauth/c2pa-rs**: proveniência criptográfica de mídia como
  evolução futura do check documental de imagem do Gate.
- **langgenius/dify, microsoft/autogen, crewAIInc/crewAI**: plataformas
  pesadas para este tamanho de operação — não adotar.

## Regras anti-perfeccionismo (valem daqui em diante)

1. Pacote só nasce do canônico; script nenhum declara PASS, aceite ou
   direitos sem insumo humano explícito e registrado.
2. Orçamento por artigo: tentativas e tokens declarados; persistir só com
   justificativa nova (mudança de insumo), nunca repetição idêntica.
3. Passou nos gates + assinatura no painel = publica. Defeito pós-publicação
   entra no backlog semanal e no conjunto dourado, não em loop infinito.
4. Toda correção recorrente vira operação tipada do motor com reavaliação —
   proibido remarcar corpo editado reaproveitando PASS antigo.
