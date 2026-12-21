# Política de mídia ConexoTech v1 — documento único reconciliado

Data: 21/12/2026. Decisões do proprietário incorporadas: 11/12/2026
(exceção de fabricante, links curtos de afiliado) e 21/12/2026 (Fase 0
da reconciliação de imagens: capa/licença bloqueiam publicação,
fabricante unificado, correção automática só no Markdown local sem
mudança de fato, preço válido por 7 dias para o pré-revisor, Amazon
não adotado).

Este é o documento canônico de mídia. Em conflito, ele prevalece sobre
`AUDITORIA_OPENCODE_NAVEGADOR_IMAGENS_20261125.md`,
`POSSIBILIDADES_IMAGEM_CAPA_20261208.md` e as seções superadas de
`IMAGENS_AFILIADO_REVIEW_20261208.md`, que ficam como histórico.
Regra nova de mídia entra aqui primeiro, como emenda datada, e só
depois no código.

## Princípio

Quem aprova imagem é humano: conferência de direitos/uso registrada
por humano identificado e aceite final do proprietário no Gate,
vinculado à versão exata do artigo. Nenhuma IA aprova, publica ou
grava `verified`. `PENDING_HUMAN_REVIEW` nunca é autorização.
Declaração de licença em metadado não é prova de direito; evidência é
página de origem + licença + autor + crédito + registro de quem
verificou e quando.

Rascunho privado pode existir incompleto e sem imagem. As exigências
abaixo são para **publicação**: `capa` e `licenca_imagem` são
bloqueadores de publicação, não apenas diagnóstico. No rascunho, viram
pendência explícita do relatório pré-Gate.

## Hierarquia de fontes

1. **Foto própria, arte/diagrama próprios ou banco licenciado**
   (fontes em `data/image-rights-registry.json`, chave `sources`;
   licenças aceitas na chave `licenses`, incluindo famílias CC BY e
   CC BY-SA 2.0/3.0/4.0, CC0 e Public Domain Mark).
2. **Imagem oficial do fabricante na página do produto**, pela exceção
   de uso editorial nominativo: legenda padrão
   `Imagem: <Fabricante>/Divulgação`, origem registrada, domínio
   oficial do fabricante registrado em `manufacturer_sources` no
   registry. Não é licença livre, não dispensa o Gate nem a assinatura
   do proprietário. Adicionar fabricante ao registro é decisão
   registrada, nunca inferência de agente.
3. **Imagem gerada por IA**, só depois de busca gratuita sem opção
   adequada: prompt derivado do texto do artigo, nunca foto de
   terceiro como referência, sem logos/prints falsos, proveniência
   completa (`generated_by`, `generated_at`, `prompt`,
   `image_is_illustrative=true`, `official_product_photo=false`),
   revisão visual 390/1440 e consentimento do proprietário por lote
   registrado (`owner_consent_ref`). Sem consentimento registrado,
   bloqueia o Gate.
4. **Imagem de programa de afiliado**, só como figura interna do
   review, nunca capa: imagem de API/canal oficial do programa, termos
   documentados no registry, disclosure visível, link curto real de
   programa/API ou evidência salva. Hoje só Shopee está registrada.
   **Amazon Program Content: não adotado** (decisão de 21/12/2026,
   registrada em `affiliate_not_adopted`); reabrir exige decisão do
   proprietário e implementação via API oficial.
5. **Nunca**: foto de vendedor/marketplace (Mercado Livre proibido),
   de concorrente, ou extraída de RSS sem origem conhecida. Nunca
   citar nome próprio de vendedor/loja em texto, legenda ou fonte
   visível.

Oferta/afiliado sempre em retângulo com imagem do produto ao lado do
link em botão retangular e disclosure visível; nunca link solto.

## Como cada tipo entra no pacote `conexo-intake/1`

- `own_art` / `own_diagram` → `rights_status: own_work`.
- `ai_generated` → `generated_declared`, com a proveniência do item 3.
- `stock_photo` → `candidate_unverified` (bloqueia o Gate) até um
  humano verificar na página e registrar `verified` com
  `verified_by: {name, role: owner|human_reviewer}`, `verified_at` e
  `license_evidence_url`.
- `manufacturer_photo` → `candidate_unverified`, ou
  `manufacturer_nominative` pela exceção do item 2 (crédito padrão
  exato, licença `Uso editorial nominativo (fabricante)`, verificador
  humano), ou `verified` quando houver permissão/licença documentada.
- `rejected` não consta do pacote. Slots não repetem.

`verified_by` em texto livre não é aceito: agente não verifica
direitos, e o relatório pré-Gate nunca preenche esse campo.

## Validadores (código, fonte única de regra)

- `mkt_flow_p0/image_protocol.py`: `validate_resource` (banco/IA),
  `validar_imagem_fabricante` (formato canônico) e
  `validate_manufacturer_image` (adaptador do formato legado) sobre a
  mesma regra de origem oficial + crédito padrão;
  `validate_affiliate_image` (figura interna).
- `mkt_flow_p0/intake_contract.py`: matriz kind × rights_status do
  pacote, espelhada em `schemas/conexo-intake-1.schema.json`.
- `mkt_flow_p0/revisor_qualidade_unico.py`: 13 checks com fingerprint,
  incluindo `capa` e `licenca_imagem` como bloqueadores de publicação
  (módulo; integração ao WordPress/Gate de produção ainda pendente).

Pré-revisor (fases seguintes) reutiliza esses módulos; regra não se
reimplementa em prompt de IA. Correção automática, quando existir, é
só no Markdown local, item mecânico ou trecho sem mudança de fato,
máximo 2 ciclos com registro; no WordPress o revisor nunca escreve —
correção aprovada volta pelo motor como nova versão. Preço para o
pré-revisor vale 7 dias; vencido vira bloqueador, não correção
automática.

## Histórico de emendas

- 11/12/2026 — exceção nominativa de fabricante e links curtos reais
  de afiliado (decisão do proprietário, registrada no `AGENTS.md`).
- 21/12/2026 — Fase 0: documento único; validador de fabricante
  genérico por domínio registrado (fim do hardcode Samsung monitores e
  do caminho que aceitava qualquer HTTPS); taxonomia do intake com
  `ai_generated`/`generated_declared` e `manufacturer_nominative`;
  `verified_by` com identidade e papel humano; famílias de licença CC
  e domínio público no registry; Amazon registrado como não adotado;
  capa/licença bloqueadores de publicação.
- 21/12/2026 (calibragem, decisão do proprietário) — excesso de rigor
  removido: foto oficial de divulgação do fabricante com crédito
  padrão entra sem verificador declarado e sem vínculo de SKU, como
  nos concorrentes; o registro interno (domínio oficial, autor,
  crédito, data) continua obrigatório e é a prova. Licença de banco
  fora do registry vira aviso para registro, não bloqueio. Loja pode
  ser nomeada nas referências como fonte consultada. Continuam
  proibidos: imagem de marketplace/vendedor/concorrente, pessoa
  reconhecível sem autorização, marca d'água de banco pago e
  sugestão de teste em mãos não realizado.
