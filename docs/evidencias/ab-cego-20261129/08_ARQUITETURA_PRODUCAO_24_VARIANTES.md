# Arquitetura de produção das 24 variantes — A/B cego

Data: 29/11/2026

Documento de arquitetura. **Não executa geração, não chama provedor, não escreve em WordPress nem Turso, não publica e não abre a chave.**

## 1. Responsabilidades

| Função | Responsável | Estado | O que faz | O que não faz |
|---|---|---|---|---|
| Coordenação | OpenCode | Definido | Guarda protocolo e chave, registra hashes, monta pacotes cegos, consolida | Não produz texto, não pontua, não publica |
| Proprietário editorial / avaliador principal | Proprietário do ConexoTech | Definido | Pontua às cegas quando tiver disponibilidade; decide a avaliação editorial final | Não produz variantes; não pontua antes do fechamento das notas |
| Produtor das variantes | **A designar pelo proprietário** | Pendente | Executa geração dos 24 textos, registra modelo/parâmetros/hashes | Não vê a chave, não pontua, não publica |
| Avaliador auxiliar 1 | **A designar pelo proprietário** | Pendente | Pontua às cegas | Não produz, não conhece o grupo |
| Avaliador auxiliar 2 | **A designar pelo proprietário** | Pendente | Pontua às cegas | Não produz, não conhece o grupo |
| Revisor Único + ASVE + diagnóstico | Motor MKT-RSS | Sistema | Fornece o diagnóstico determinístico SEO/GEO/AEO ao braço B | Não é avaliador, não aprova, não publica |
| Gate V1 | Motor MKT-RSS | Fora do experimento | Nada | Não participa da nota nem da decisão |

Nenhum nome de produtor ou avaliador foi inventado. As três pessoas auxiliares e o produtor dependem de designação do proprietário.

**Regra de independência:** quem produz não pontua. O coordenador não pontua. O proprietário pontua, mas não produz.

## 2. Entradas comuns por pauta

1. Briefing congelado — `02_BRIEFINGS_CONGELADOS/PAUTA-XX.md` (inalterado).
2. Texto integral das fontes autorizadas do briefing — **ainda precisa ser capturado em modo somente leitura e autorizado**.
3. Parâmetros de geração — modelo, temperatura, `max_tokens`, janela de contexto, orçamento de tempo.
4. Bloco de DNA editorial — `06_DNA_EDITORIAL_CONEXOTECH.md`, hash `cc9236…`.
5. Contrato de qualidade — hash `6b55c87c…`.

As mesmas entradas servem para A e B. Qualquer entrada adicional em um braço transforma o par em CONFUNDIDO.

## 3. Fluxo proposto

### Etapa 1 — Preflight local, sem provedor

Validar briefings, fontes e parâmetros; calcular hashes; preencher insumos do `03_EXECUCAO_REGISTRO_TEMPLATE.csv`. Nenhum artigo é gerado. Nenhuma chamada externa.

### Etapa 2 — Geração dos 24 textos (bloqueada)

Somente após autorização expressa. Duas opções ainda em decisão:

- **Opção 1 — duas gerações por pauta,** com prompt e parâmetros idênticos. Mantém 24 textos independentes, mas introduz variação de amostragem entre A e B.
- **Opção 2 — um rascunho base por pauta,** replicado para A e B antes da revisão. Remove a variação de geração e isola melhor o efeito do diagnóstico, mas muda o desenho congelado.

O protocolo fala em "2 variantes por pauta" e o registro tem 24 códigos; a escolha entre as opções precisa de decisão do proprietário e registro antes da execução.

### Etapa 3 — Revisão com e sem diagnóstico (bloqueada)

- **A:** revisão sem diagnóstico SEO/GEO/AEO; registrar `diagnostico_disponivel = NAO`.
- **B:** revisão com `diagnosticar_seo_geo_aeo()` do Revisor Único, aplicado localmente ao mesmo texto, sem escrita remota; registrar `SIM`.

Pendência: o diagnóstico anexa evidência e não altera o veredito sozinho. Falta formalizar como ele influencia a revisão do braço B — e se essa influência pode mudar o texto final. Sem isso, o efeito do tratamento pode ser nulo.

### Etapa 4 — Selo cego

Aplicar os 24 códigos `ART-001`…`ART-024` já sorteados. A chave permanece em `05_CHAVE_AB_SEPARADA.md`, fora do pacote dos avaliadores. Cada pacote contém apenas texto completo, briefing comum e instruções de pontuação — sem grupo, sem `run_id`, sem notas do sistema e sem hashes que identifiquem o braço.

### Etapa 5 — Avaliação posterior (pendente)

Conforme `09_PROCEDIMENTO_AVALIACAO_POSTERIOR.md`.

### Etapa 6 — Consolidação

Somente após 72 notas fechadas: abrir a chave, rodar `scripts/consolidar.py`, comparar com os limiares do protocolo.

## 4. Mecanismo de engenharia reaproveitável

`scripts/prepare_mda_ab.py` demonstra o padrão desejado: mesmas entradas, hashes de fonte/brief/prompt/parâmetros, e uma asserção de que o texto de um braço é o outro com um único bloco acrescentado (`mda.replace(guidance, "") == control`). O manifesto também registra `provider_called = False`, `generated_articles_present = False` e `publication_authorized = False`.

**Não reutilizar o script como está:** ele implementa o experimento MDA e grava `only_delta = "mda_voice_guidance"`. Usá-lo trocaria o tratamento definido no protocolo. O padrão de verificação pode ser adotado; o delta precisa ser o diagnóstico SEO/GEO/AEO. Adaptação exige autorização.

Limite operacional conhecido: `prepare_batch` aceita no máximo 8 casos por lote. Para 12 pautas seriam necessários dois lotes, se esse mecanismo for adaptado.

## 5. Restrições vigentes

- Não gerar artigos sem autorização.
- Não abrir a chave antes das 72 notas.
- Não alterar briefings, protocolo ou contrato canônico.
- Não escrever em repositório, WordPress ou Turso.
- Não publicar, aprovar, fazer merge ou deploy.
- Nenhum resultado deste experimento autoriza publicação.

Fim do documento.
