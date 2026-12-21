# Relatório — Pacotes-piloto `conexo-intake/1` (ConexoTech)

- **Data da consolidação:** 21/12/2026 (submissão dos pacotes: `2026-12-21T12:25:00-03:00`)
- **Branch:** `feat/pautas-piloto-opencode`, criada a partir de `origin/master` (`e2b625f`)
- **Escopo:** somente `pautas/inbox/hisense-qd6sf.intake.json`, `pautas/inbox/galaxy-tab-s10-fe.intake.json` e este relatório. Nada de `mkt_flow_p0/`, `schemas/` ou `docs/` foi alterado.
- **Limites:** sem merge, sem publicação, sem rascunho no WordPress, sem teste em mãos, sem `human_approved`/`verified` fabricados. Aprovação de vídeo, direitos de mídia, revalidação de preço e revisão editorial são decisões humanas pendentes.
- **Entrega:** 2 pacotes reais + relatório; PR aberto sem merge (link na seção 8, atualizado após a abertura).

## 1. Resumo executivo

| Produto | Arquivo | `genre` | `origin_kind` | `video_review.status` | Preço datado (`price_evidence`) | Claims / fontes | Validação no master (`e2b625f`) | Diagnóstico Fase 1.1 (prévia, não integrada) |
|---|---|---|---|---|---|---|---|---|
| Hisense QD6SF 50" (`50QD6SF`) | `pautas/inbox/hisense-qd6sf.intake.json` | `evergreen_guia` (rebaixado de review) | `PRODUCT_DATA` | `not_applicable` | `dated` — R$ 2.148,00, Amazon.com.br, `2026-12-21` | 11 claims / 6 fontes | Estrutura OK; 5 bloqueadores do Gate | Aceito como guia; `gate_eligible=false`; 5 bloqueadores |
| Galaxy Tab S10 FE Wi-Fi 128 GB (`SM-X520NZADZTO`) | `pautas/inbox/galaxy-tab-s10-fe.intake.json` | `review` | `PRODUCT_DATA` | `pending_approval` (EscolhaSegura, `StMwyxvuaA4`) | `dated` — R$ 4.415,08, Samsung Brasil, `2026-12-21` | 12 claims / 2 fontes | Estrutura OK; 6 bloqueadores do Gate | **Rejeitado** por vídeo `pending_approval` (piso D5 exige `human_approved`); decisão humana |

**Por que o Hisense sai como guia/ficha:** não foi localizado vídeo-review brasileiro do SKU exato `50QD6SF` vendido no Brasil com medições instrumentais próprias. Em vez de usar um vídeo de 43" ou de outro modelo como se fosse o de 50", o bloqueador foi declarado e o pacote foi rebaixado para `evergreen_guia` (`video_review.status="not_applicable"`).

**Por que o Galaxy Tab S10 FE sai como review pendente:** há ficha oficial brasileira e um vídeo-review brasileiro com medições reais (EscolhaSegura), mas ele está `pending_approval` — somente humano aprova, e o vídeo não exibe o código `SM-X520NZADZTO` em tela. Sem aprovação humana, o pacote não pode ser tratado como review aprovado (e a Fase 1.1 o rejeita, como esperado).

**Nota sobre `evidence_excerpt` e `locator`:** o schema atual `conexo-intake/1` usa `additionalProperties: false` em `claims` e não aceita esses campos. Para não adulterar o contrato, os pacotes seguem apenas os campos do schema e todas as evidências textuais/localizadores ficam nas matrizes das seções 3.3 e 4.3 deste relatório.

## 2. Fontes utilizadas e conferência de URLs

Todas as URLs dos pacotes e os vídeos candidatos foram abertos com `curl` (HTTPS, agente de navegador, `2026-12-21`, entre 12:18 e 12:23 -03:00) e retornaram **HTTP 200**. As páginas oficiais e os vídeos citados nas matrizes foram lidos/transcritos na coleta de `2026-12-21`.

| ID | Produto | Publicador | Título | URL | HTTP | `accessed_at` |
|---|---|---|---|---|---|---|
| s1 (Hisense) | Hisense QD6SF | Hisense Brasil | QD6SF - Hisense (Smart TV Hi-QLED 4K) | https://www.hisense.com.br/tv/qd6sf/ | 200 | 2026-12-21 |
| s2 (Hisense) | Hisense QD6SF | Amazon.com.br | Hisense Smart TV 4K 50" Polegadas 50QD6SF Hi-QLED 4K, Dolby Atmos, Upscaler, Fire TV, Modo Game Plus e Modo AI Sports | https://www.amazon.com.br/Hisense-Polegadas-50QD6SF-Hi-QLED-Upscaler/dp/B0HMX7CTSY | 200 | 2026-12-21 |
| s3 (Hisense) | Hisense QD6SF | Mundo Conectado (YouTube) | Hisense QD6SF: testei a PRIMEIRA TV com Fire TV do Brasil! Vale a pena? | https://www.youtube.com/watch?v=t9zTP4rbck4 | 200 | 2026-12-21 |
| s4 (Hisense) | Hisense QD6SF | Aprendemos Juntos (YouTube) | A PRIMEIRA TV com FIRE TV OS da AMAZON no BRASIL! HISENSE QD6SF | https://www.youtube.com/watch?v=FOsupe_I6I0 | 200 | 2026-12-21 |
| s5 (Hisense) | Hisense QD6SF | Tech Diny (YouTube) | Hisense QD6SF: A melhor TV barata para jogar no seu console? | https://www.youtube.com/watch?v=b4ELLWn_7LE | 200 | 2026-12-21 |
| s6 (Hisense) | Hisense QD6SF | Tech Diny (YouTube) | Hisense QD6SF: será que essa TV barata entrega tudo o que promete? | https://www.youtube.com/watch?v=uBB9qlfB88M | 200 | 2026-12-21 |
| s1 (Samsung) | Galaxy Tab S10 FE | Samsung Brasil | Galaxy Tab S10 FE (WiFi) 128 GB — Samsung Brasil (SM-X520NZADZTO) | https://www.samsung.com/br/tablets/galaxy-tab-s/galaxy-tab-s10-fe-gray-128gb-sm-x520nzadzto/ | 200 | 2026-12-21 |
| s2 (Samsung) | Galaxy Tab S10 FE | EscolhaSegura (YouTube) | GALAXY TAB S10 FE - 30 DIAS DEPOIS! // o MAIS PROCURADO da SAMSUNG vale a PENA!? OPINIÃO SINCERA! | https://www.youtube.com/watch?v=StMwyxvuaA4 | 200 | 2026-12-21 |

Cópias locais de trabalho (HTML baixado e transcrições `.vtt`) foram usadas apenas para extração e conferência; não integram o repositório.

## 3. Produto 1 — Hisense QD6SF (`50QD6SF`)

### 3.1 Decisão de gênero e vídeo-review

- **Decisão:** `genre="evergreen_guia"`, `video_review.status="not_applicable"`, com bloqueador explícito em `gate_requirements.pending_items`: não há vídeo-review brasileiro do SKU exato `50QD6SF` com medições instrumentais próprias. O pacote não se chama review.
- **Regra aplicada:** não substituir por outro SKU (a versão de 43" ficou de fora) nem transformar relato qualitativo em "vídeo-review aprovado". Nenhum vídeo foi marcado como aprovado.

| Vídeo | Canal | Publicação | Visualizações na coleta | Unidade / SKU | O que mede ou relata | Timestamps | Uso no pacote |
|---|---|---|---|---|---|---|---|
| `t9zTP4rbck4` | Mundo Conectado | 21/11/2026 | 115.727 | 50" (descrição cita QD6 / QD6NF) | Teste visual de uniformidade/blooming e vazamento nas bordas; descreve Direct LED sem zonas de iluminação e painel de 60 Hz; cita 300 nits e contraste 5.000:1 como anunciados; **sem medição instrumental própria** | 00:01:06–00:01:13; 00:03:38–00:03:42; 00:09:20–00:09:45; 00:14:39–00:15:01 | Citado como relato independente (c5, c6); não é vídeo-review aprovado |
| `FOsupe_I6I0` | Aprendemos Juntos | 09/11/2026 | 56.873 | 50" | Diz que a TV é QLED e não mini LED; cita preços históricos com cupom (50": R$ 2.399 → R$ 2.199); sem medição | 00:00:41–00:00:45; 00:02:14–00:02:33 | Citado só pela afirmação QLED (c7); preços históricos não usados |
| `uBB9qlfB88M` | Tech Diny | 14/12/2026 | 4.238 | 50" | Review de interface/imagem; comenta "só uns 300 nits"; relata ter pego a de 50" por R$ 1.800; sem medição instrumental | 00:05:23–00:05:26; 00:07:44–00:07:52 | Citado como relato (c9); R$ 1.800 é anedótico e não foi usado como preço datado |
| `QDVNQnT6CG8` | Tech Diny | 10/12/2026 | 2.434 | 50" | Unboxing/primeiras impressões; diz ter pago R$ 1.800; sem medição | 00:25:22–00:25:26 | Não usado; citado apenas neste relatório |
| `b4ELLWn_7LE` | Tech Diny | 16/12/2026 | 1.197 | 50" | Jogos no Xbox; afirma que não é mini LED e não tem local dimming (LCD simples); comenta input lag qualitativamente; sem medição instrumental | 00:02:37–00:02:43; 00:04:58–00:05:01 | Citado como relato (c8) |
| `U7Shi4buXSg` | UNBOXING NA LATA | 26/11/2026 | 5.553 | 50QD6SF (título) | Unboxing; não foi identificada medição instrumental própria | — | Não usado |
| `bIExvlJEh4k` | SCREEN&SOUND (Tela&Som) | 12/11/2026 | 1.473 | **43QD6SF (43")** | Cita 300 nits e input lag de ~16 ms atribuídos à fabricante | 00:02:06–00:02:28; 00:03:00–00:03:03 | **Descartado:** SKU de 43"; não substitui o de 50" |

### 3.2 Preço datado (Hisense)

- **Valor:** R$ 2.148,00
- **Loja:** Amazon.com.br (oferta `B0HMX7CTSY`, "Enviado / Vendido Amazon.com.br", "Em estoque")
- **URL:** https://www.amazon.com.br/Hisense-Polegadas-50QD6SF-Hi-QLED-Upscaler/dp/B0HMX7CTSY
- **Data da consulta:** 21/12/2026
- **Condição:** em até 10x de R$ 214,80 sem juros (total parcelado R$ 2.148,00); abas de pagamento "Cartão de Crédito", "NuPay Crédito" e "Pix"; rodapé lista cartões de crédito (Visa, Mastercard, Elo, Amex), Pix, Nupay, pontos Livelo e parcelamento sem cartão. A busca por "no Pix" no HTML retornou **0 ocorrências**: não foi identificado desconto específico de Pix, só a disponibilidade do meio de pagamento.
- **Não usados como preço:** R$ 1.800 (relato de compra dos vídeos da Tech Diny), R$ 2.399 → R$ 2.199 com cupom (vídeo de 09/11/2026) e comentário de cliente na Amazon citando R$ 1.580 com cupom. A página oficial da Hisense não publica preço; o drawer "Onde comprar" retornou `retailers: []`.

### 3.3 Matriz de evidências por claim (Hisense)

| Claim | `evidence_type` | Fonte(s) | `evidence_excerpt` | `locator` | Ressalva (`caveat`) |
|---|---|---|---|---|---|
| c1 | `official_spec` | s1 | "A primeira TV do Brasil com Sistema Fire TV embutido"; "QD6SF | Smart TV Hi-QLED 4K"; "Hi-QLED Color: Mais de um bilhão de cores"; "AI 4K Upscaler"; tamanhos 43", 50", 55" e 65"; "Dolby Atmos" | Página oficial https://www.hisense.com.br/tv/qd6sf/ — hero/visão geral, seletor de tamanhos e seção de recursos (consulta 21/12/2026) | Página sem preço; drawer "Onde comprar" com `retailers: []`; campos de variante vazios em 50/55/65 |
| c2 | `official_spec` | s1 | "Sistema Operacional: Fire TV"; "Resolução: 4K 3840×2160"; "Taxa de Movimento: 60Hz"; "Luz de Fundo: DLED"; "Potências: 2*8W"; "HDMI: 3x HDMI 2.0"; "USB: USB2.0*2"; "HDMI eARC: Sim"; "Alexa: Sim"; "Wi-Fi: Sim"; "Bluetooth: Sim"; "Dimensões sem suporte: 1119×650×80 mm"; "Peso do Produto (Sem Suporte): 8,7 kg"; "Consumo de Energia: 120W"; "Consumo em Standby: ≤0.5W"; "Garantia: 12 meses" | Página oficial, accordions "Informações Gerais", "Vídeo", "Áudio", "Recursos Smart", "Dimensões e Peso", "Consumo", "Portas" e "Funcionalidades"; valores `data-variant-50` para tela, dimensões, peso, consumo, alto-falantes e HDMI; `data-default` para os demais | Vários campos da variante de 50" vêm vazios e herdam o valor padrão da página; dimensão e peso são preenchidos especificamente para 50" |
| c3 | `official_spec` | s1 | "Este produto não oferece suporte a conteúdo HEVC (H.265) e a Dolby Vision. Como resultado, a experiência do usuário ao assistir a alguns títulos das principais plataformas de streaming pode ser afetada." | Página oficial, rodapé `<section class="legal-notice" aria-label="Informações legais">` | Alguns vídeos de terceiros mostram Dolby Vision ativado; divergência a esclarecer com a Hisense |
| c4 | `official_spec` | s1 | `data-default` do modelo: "Hisense QD6SF Hi-QLED 4K + MiniLED com AI Dimming"; `data-variant-55` e `data-variant-65`: "Hisense QD68SG Hi-QLED 4K 55"" e "Hisense QD68SG Hi-QLED 4K 65""; "Tipo de Tela: MiniLED com AI Dimming Hi-QLED" (43") contra `data-variant-50/55/65=""`; marketing: "Modo game Plus: Experiência fluída para jogos com 120Hz VRR" e "tela de 60Hz nativos e 120Hz VRR"; tabela: "Taxa de Movimento: 60Hz" e "Luz de Fundo: DLED" | HTML oficial, bloco `.tech-specs` (atributos `data-default` e `data-variant-43/50/55/65`) e seção "modo game plus" | Divergência interna à própria página; não há confirmação de MiniLED nem de 120 Hz nativos para o `50QD6SF` |
| c5 | `independent_review` | s3 | "Não tem aqui zonas de iluminação, os LEDs são comuns, mas pelo que eu pesquisei são direct LEDs a parte traseira toda da TV."; "três HDMIs 2.0, painel de 60 Hz."; "é Direct LED, não é Mini LED, não tem zonas de iluminação, é uma TV mais básica."; "a gente foi fazer teste de blooming e sim, tem blooming e também notei um pouco de vazamento de luz nas bordas, apesar que em conteúdo real eu não notei." | YouTube `t9zTP4rbck4`, 00:01:06–00:01:13, 00:03:38–00:03:42, 00:14:39–00:15:01 (transcrição automática pt; vídeo de 21/11/2026, 115.727 visualizações na coleta) | Relato qualitativo, sem instrumento; descrição do canal cita QD6 (QD6NF); não é vídeo-review aprovado |
| c6 | `independent_review` | s3 | "é uma TV que entrega contraste entre anunciado típico de 5.000 para 1... brilho típico de 300 nits. Então ela não passa de 300 nits" | YouTube `t9zTP4rbck4`, 00:09:20–00:09:45 | Valores citados como anunciados, não medidos pelo canal nem confirmados na ficha oficial |
| c7 | `independent_review` | s4 | "fala-se que a TV é mini LED e não, ela é uma TV QLED." | YouTube `FOsupe_I6I0`, 00:00:41–00:00:45 (vídeo de 09/11/2026, 56.873 visualizações na coleta) | Opinião de canal de ofertas, sem medição; preços promocionais citados no vídeo são históricos e não foram usados |
| c8 | `independent_review` | s5 | "criar expectativa de tipo, ah, ela tem local dimming, ela é mini LED. Não, ela é uma TV LCD simples"; "Não vai ter aquele input lag terrível. Ela vai muito bem nesse quesito." | YouTube `b4ELLWn_7LE`, 00:02:37–00:02:43 e 00:04:58–00:05:01 (vídeo de 16/12/2026, 1.197 visualizações na coleta) | Relato qualitativo de uso em jogos no Xbox; não substitui medição de input lag |
| c9 | `independent_review` | s6 | "Tudo bem que aqui a gente tem só um 300 nits ali mais ou menos de brilho" | YouTube `uBB9qlfB88M`, 00:05:23–00:05:26 (vídeo de 14/12/2026, 4.238 visualizações na coleta) | Comentário qualitativo; 300 nits não é confirmado na ficha oficial nem é medição de laboratório |
| c10 | `editorial_synthesis` | s2 | Título: "Hisense Smart TV 4K 50" Polegadas 50QD6SF Hi-QLED 4K, Dolby Atmos, Upscaler, Fire TV, Modo Game Plus e Modo AI Sports"; "R$ 2.148,00"; "Em até 10x de R$ 214,80 sem juros (total parcelado R$ 2.148,00)"; "Em estoque"; "Enviado / Vendido Amazon.com.br"; "Formas de pagamento aceitas: cartões de crédito (Visa, Mastercard, Elo e Amex), Pix, Nupay, pontos Livelo e parcelamento sem cartão."; abas "Cartão de Crédito", "NuPay Crédito", "Pix" | Amazon.com.br, URL canônica `https://www.amazon.com.br/Hisense-Polegadas-50QD6SF-Hi-QLED-Upscaler/dp/B0HMX7CTSY` — bloco de compra (preço, parcelas, estoque, vendedor) e rodapé de formas de pagamento; consulta 21/12/2026; busca "no Pix" = 0 ocorrências | Preço, estoque e condições mudam; revalidar antes do Gate; nenhum desconto específico de Pix ou cupom identificado na oferta |
| c11 | `editorial_synthesis` | s1, s2, s3, s4, s5, s6 | Sem trecho único: síntese que combina a ficha oficial (DLED/60 Hz, aviso legal), a oferta datada (R$ 2.148,00) e os relatos de terceiros (Direct LED, 300 nits citados, QLED sem MiniLED) | Claims c1–c10 deste relatório | Síntese editorial; não é recomendação de compra nem teste em mãos |

### 3.4 Inconsistências e limites documentais (Hisense)

1. **MiniLED x DLED:** o nome padrão e um seletor de 43" exibem "MiniLED com AI Dimming Hi-QLED", mas a tabela técnica informa `Luz de Fundo: DLED`; em 50/55/65 os campos de tipo de tela e resolução vêm vazios; em 55/65 o nome exibido é `QD68SG`. Não é seguro afirmar MiniLED para o `50QD6SF`.
2. **120 Hz x 60 Hz:** o marketing cita "120Hz VRR" (no texto do Game Mode, "tela de 60Hz nativos e 120Hz VRR"), enquanto a tabela traz `Taxa de Movimento: 60Hz`. O guia deve tratar 60 Hz como o dado da ficha e 120 Hz VRR como alegação de marketing não confirmada para a variante de 50".
3. **HEVC/Dolby Vision:** o aviso legal oficial diz que o produto **não** oferece suporte a HEVC (H.265) nem a Dolby Vision, mas vídeos de terceiros mostram Dolby Vision ativado (Mundo Conectado em 00:09:28–00:09:33; Tech Diny `b4ELLWn_7LE` em 00:04:37–00:04:39). O texto não pode prometer Dolby Vision; a divergência precisa ser esclarecida pelo fabricante.
4. **Preço:** a página oficial não publica preço nem lojistas; o único preço verificável é a oferta Amazon.com.br de 21/12/2026. Os valores citados em vídeos e avaliações de clientes são históricos/anedóticos e não foram usados.

### 3.5 Bloqueadores do Gate e decisão humana (Hisense)

Bloqueadores registrados no pacote (`gate_requirements.pending_items`): ausência de vídeo-review do SKU exato (por isso guia/ficha); revalidação da oferta Amazon; esclarecimento das divergências oficiais (MiniLED/DLED, 120 Hz/60 Hz, variantes QD68SG, HEVC/Dolby Vision); produção de arte final própria e licença verificada se houver foto real; revisão humana de texto, fontes, preço e divulgação de afiliado.

**Decisão exclusiva do humano:** (a) aceitar o formato guia/ficha ou localizar/aprovar um vídeo-review brasileiro do `50QD6SF` (o que exigiria reavaliar o gênero); (b) revalidar preço/estoque da oferta Amazon; (c) confirmar as divergências com a Hisense; (d) aprovar arte final e revisão editorial. Nada disso foi aprovado por este agente.

## 4. Produto 2 — Galaxy Tab S10 FE (`SM-X520NZADZTO`, Wi-Fi, 128 GB, Cinza)

### 4.1 Vídeo-review candidato e o que mede

- **Candidato no pacote:** canal **EscolhaSegura**, vídeo `StMwyxvuaA4` — https://www.youtube.com/watch?v=StMwyxvuaA4 — publicado em 26/06/2025, 100.081 visualizações na coleta de 21/12/2026, duração 704 s. Título: "GALAXY TAB S10 FE - 30 DIAS DEPOIS! // o MAIS PROCURADO da SAMSUNG vale a PENA!? OPINIÃO SINCERA!".
- **Status:** `pending_approval` no pacote. **Nenhum humano aprovou o vídeo nem a correspondência com o SKU.** O pacote se declara `review` porque apresentou ficha oficial + vídeo com medições, mas depende de aprovação humana; não há `human_approved` forjado.
- **Correspondência de SKU:** o vídeo mostra uma unidade **azul**, afirma que é **"apenas Wi-Fi"** (00:03:04–00:03:06) e tem **8 GB de RAM** (00:05:21–00:05:26). A página oficial verificada é a versão **Cinza**, Wi-Fi, 8 GB/128 GB (`SM-X520NZADZTO`). O código `SM-X520NZADZTO` **não aparece em tela** no trecho analisado; a correspondência precisa ser confirmada por humano.

| O que foi medido / afirmado no vídeo | Trecho/timestamp | Natureza |
|---|---|---|
| Unidade é "apenas Wi-Fi"; também existe opção 5G cerca de R$ 400 mais cara à época | 00:03:04–00:03:12 | Declaração do canal |
| 8 GB de RAM desde o modelo mais básico | 00:05:21–00:05:26 | Declaração do canal |
| Painel com os mesmos 90 Hz do S9 FE | 00:03:50–00:03:54 | Declaração do canal |
| Brilho de até 800 nits; ressalva de que não faz milagre sob sol direto | 00:04:00–00:04:08 | Declaração do canal (sem instrumento no trecho) |
| **AnTuTu: 820.000 pontos** | 00:04:47–00:04:49 | Medição do canal (benchmark sintético) |
| **3DMark Wildlife: 4.801 pontos**, cerca de 73% acima do Exynos 1380 do S9 FE; ressalva de que são testes sintéticos | 00:04:52–00:05:01 | Medição do canal (benchmark sintético) |
| **Autonomia:** gravação de vídeo 4K a 30 fps consumiu em média mais de 20% por hora; YouTube quase 16% por hora; abas do Chrome 6% por hora | 00:09:27–00:09:40 | Teste do canal (condições não detalhadas) |
| **Recarga:** carregador de 15 W leva cerca de 3 h de 0 a 100%; canal afirma que o aparelho aceita até 45 W e recomenda carregador mais potente | 00:10:35–00:10:50 | Teste/declaração do canal; 45 W não está na tabela oficial |

**Vídeos candidatos descartados / não usados (Samsung):**

| Vídeo | Canal | Publicação | Visualizações | Por que não é o candidato do pacote |
|---|---|---|---|---|
| `fHdda6nBduw` | Luan Pires | 22/08/2025 | 67.509 | Unidade **5G** declarada pelo apresentador ("essa versão minha 5G", 00:04:13–00:04:16); cita ~900.000 no AnTuTu (00:02:41–00:02:44) e carregador de 15 W (00:15:51–00:16:03), mas é o SKU 5G, não o Wi-Fi `SM-X520NZADZTO`; descartado para não trocar de variante |
| `EvblD3v3wTY` | Canaltech | 15/05/2025 | 558.739 | Conteúdo patrocinado (`#Ad`), primeiro contato; não usado como vídeo-review com medições próprias do SKU Wi-Fi |
| `xRroAQjTGho` | Lipe Mal Estar | 22/08/2025 | 153.204 | Relato de 3 meses de uso sem benchmark próprio; não selecionado |
| `0kNhe6BQUxI` / `XljeLe2KEuk` | Matheus Kise | 24/07/2025 / 01/07/2025 | 150.043 / 45.335 | Conteúdo de orientação/opinião; sem medição instrumental do SKU exato usada como base |
| `N1hKRzlXXIo` | Márleo Piber | 28/10/2026 | 52.889 | Etiqueta exibida "SMX 528 GB", que não corresponde ao `SM-X520` Wi-Fi; variante incerta/5G; descartado |
| `wHFy0psEheM` | Márleo Piber | 12/11/2025 | 61.893 | Comparativo FE x FE+; não é review do SKU exato com medições próprias |
| `9KEfnnJmRgM` | bgeeks | 29/04/2025 | 90.933 | Conteúdo patrocinado; não selecionado |
| `61qF5auSrf4` | Top Escolha | 10/12/2026 | 22.522 | Relato de 1 mês de uso; sem medição instrumental do SKU exato usada como base |
| `MnJ0GIyllzo` / `bw0imTSgWzo` | AnalisaTech | 10/12/2025 / 01/10/2026 | 1.980 / 887 | Canais de menor audiência; sem medição do SKU exato usada como base |

> Critério de maior audiência (AGENTS.md): só se aplica entre vídeos-review já aprovados por humano. Como não há nenhum aprovado, o candidato apresentado é o EscolhaSegura (maior audiência entre os vídeos com medições próprias da variante Wi-Fi), ainda sujeito a aprovação humana.

### 4.2 Preço datado (Galaxy Tab S10 FE)

- **Valor:** R$ 4.415,08
- **Loja:** Samsung Brasil (loja oficial online)
- **URL:** https://www.samsung.com/br/tablets/galaxy-tab-s/galaxy-tab-s10-fe-gray-128gb-sm-x520nzadzto/
- **Data da consulta:** 21/12/2026
- **Evidência no HTML oficial:** `globalShopInfo` com `"taxPrice":"4799"`, `"taxPriceDisplay":"R$4.799,00"`, `"price":"4415.08"`, `"priceDisplay":"R$4.415,08"`, `"savePriceInfo":"R$383,92 off / (-8%)"` e `"monthlyPriceInfo":{"paymentMode":"creditCardPaymentGroup","leasingUpfront":"0","leasingMonthly":"266.61","leasingMonths":"18"}`; JSON-LD `Offer` com `"priceCurrency":"BRL"` e `"price":"4415.08"`.
- **Condição:** o HTML capturado **não explicita** qual forma de pagamento gera o valor de R$ 4.415,08 (não há "à vista", "boleto" ou Pix associado ao preço no trecho). O parcelamento exibido é de até 18x de R$ 266,61 no grupo de cartão de crédito; a soma das 18 parcelas é R$ 4.798,98 (cálculo aritmético). A condição do desconto de 8% precisa ser confirmada na finalização e revalidada antes do Gate.

### 4.3 Matriz de evidências por claim (Galaxy Tab S10 FE)

| Claim | `evidence_type` | Fonte(s) | `evidence_excerpt` | `locator` | Ressalva (`caveat`) |
|---|---|---|---|---|---|
| c1 | `official_spec` | s1 | "Confira o display de alta resolução, detalhes nítidos e imagens fluídas com taxa de atualização de 90Hz. Com o Vision Booster, as imagens continuam brilhantes mesmo ao ar livre com até 800 nits no modo de alto brilho."; "*O Galaxy Tab S10 FE e Tab S10 FE+ têm brilho máximo de 600 nits e externo de 800 nits no Modo Alto Brilho."; specs: "Tamanho (Tela Principal): 10.9" (277.0mm)"; "Resolução (Tela Principal): 2304 x 1440 (WUXGA+)"; "Tecnologia (Tela Principal): TFT" | Página oficial Samsung `SM-X520NZADZTO`, seção "Brilho aprimorado de até 800 nits", nota de rodapé e tabela de especificações (itens 02, 07–11) | 800 nits no Modo Alto Brilho; a nota oficial indica brilho máximo de 600 nits |
| c2 | `official_spec` | s1 | "Processador Exynos 1580"; "Octa Core" (2.9GHz, 2.6GHz, 1.9GHz); "Memória_(GB): 8 GB"; "Armazenamento (GB): 128 GB*"; "Armazenamento Disponível (GB): 106.2"; "MicroSD (até 2 TB)"; "Wi-Fi: 802.11a/b/g/n/ac/ax 2.4GHz+5GHz, HE80, MIMO, 1024-QAM"; "Bluetooth v5.3"; "NFC: Não" | Seção de recursos "Mais produtividade e potência" e tabela de especificações (itens 01, 05–06, 18–21, 26, 28–29) | — |
| c3 | `official_spec` | s1 | "Câmera Traseira - Resolução: 13.0 MP"; "Câmeras Traseiras - Foco Automático: Sim"; "Câmera Frontal - Resolução: 12.0 MP"; "Resolução de Gravação de Vídeos: UHD 4K (3840 x 2160) @30fps"; "Dimensões (AxLxP, mm): 165.8 x 254.3 x 6.0"; "Peso (g): 497"; "Reprodução de Vídeos (Horas, Wireless): até 20"; "Capacidade da Bateria (mAh, Typical): 8000"; "*O Galaxy Tab S10 FE, Tab S10 FE+ e a S Pen têm classificação IP68 conforme a norma IEC 60529. Testado para submersão em até 1,5m de água doce por até 30 min. Não recomendado para praia ou piscina. A resistência à água e poeira não é permanente e pode diminuir com o tempo." | Tabela de especificações (itens 13–17, 36–40) e nota de rodapé IP68 | Resistência à água/poeira não é permanente e pode diminuir com o tempo |
| c4 | `official_spec` | s1 | "Capa protetora e S Pen inclusas"; "Período de Atualizações de Segurança (válido até): 30 de Abril de 2032" | Seção de recursos "Capa protetora e S Pen inclusas" e tabela de especificações (item 47) | A página não informa na tabela a versão do Android nem a potência de carregamento |
| c5 | `editorial_synthesis` | s1 | Alt text de imagem comparativa: "Bateria: Tab S10 FE 8.000 mAh/45 W, Tab S10 FE+, Tab S10+ 10.090 mAh/45 W, Tab S10 Ultra 11.200 mAh/45 W."; a lista de 47 especificações não traz linha de potência de carregamento | Atributo `alt` de imagem comparativa no HTML oficial (4 ocorrências do trecho; 12 ocorrências de "45 W" no HTML) contra a tabela de 47 especificações | É alt text comparativo entre modelos, não especificação de tabela |
| c6 | `independent_review` | s2 | "Vale mencionar que a versão que temos é apenas Wi-Fi, mas ele também chegou no mercado com a opção 5G. Você paga R$ 400 a mais no momento que eu gravo esse vídeo."; "Bom, uma novidade desse ano foram os 8 GB de RAM, desde o modelo mais básico do Tab S10 FE"; "Dependendo da sua escolha entre as versões cinza, prata ou azul, que é o que temos aqui" | YouTube `StMwyxvuaA4`, 00:03:04–00:03:12; 00:05:21–00:05:26; 00:01:31–00:01:35 (vídeo de 26/06/2025, 100.081 visualizações na coleta) | Unidade azul; o código `SM-X520NZADZTO` não aparece em tela; a correspondência com o SKU oficial depende de aprovação humana |
| c7 | `lab_test` | s2 | "No Antutu ele atingiu 820.000 pontos e no Wildlife do 3D Mark, ele atingiu 4.801 pontos. tá em volta de 73% maior do que o 1380. Mas esses são os testes sintéticos, né? Na vida real pode mudar um pouquinho." | YouTube `StMwyxvuaA4`, 00:04:47–00:04:49 (AnTuTu); 00:04:52–00:04:56 (3DMark Wildlife); 00:04:56–00:05:01 (ressalva de testes sintéticos) | Medição única de canal de terceiros; sem metodologia detalhada de versão dos apps ou temperatura; benchmark sintético não equivale a uso real |
| c8 | `independent_review` | s2 | "Os mesmos 90 Hz de taxa de atualização também estão presentes"; "a única diferença é que ela é mais brilhante, atingindo até 800 nits, o que é bem-vindo, mas não faz milagre em vocais abertos sobre a luz do sol." | YouTube `StMwyxvuaA4`, 00:03:50–00:03:54 e 00:04:00–00:04:08 | O trecho não mostra medição de brilho com instrumento; 800 nits coincide com a especificação oficial no Modo Alto Brilho |
| c9 | `lab_test` | s2 | "A única atividade que consumiu mais de 20% em média foi gravar um vídeo em 4K a 30 quadros por segundo... No YouTube o gasto foi de quase 16% e navegando entre abas do Chrome apenas 6% por hora." | YouTube `StMwyxvuaA4`, 00:09:27–00:09:40 | Condições do teste do canal não detalhadas (brilho, rede, volume); não é teste padronizado de laboratório |
| c10 | `lab_test` | s2 | "o carregador de 15 W, que demora dolorosas 3 horas para carregar o tablet de 0 a 100%... adquira um carregador mais potente à parte, já que o aparelho aceita até 45 W." | YouTube `StMwyxvuaA4`, 00:10:35–00:10:42 e 00:10:44–00:10:50 | O teste não informa temperatura inicial nem método; a potência de 45 W é afirmação do canal e não consta da tabela de especificações oficial |
| c11 | `editorial_synthesis` | s1 | `globalShopInfo`: `"taxPrice":"4799"`, `"taxPriceDisplay":"R$4.799,00"`, `"price":"4415.08"`, `"priceDisplay":"R$4.415,08"`, `"savePriceInfo":"R$383,92 off / (-8%)"`, `"monthlyPriceInfo":{"paymentMode":"creditCardPaymentGroup","leasingUpfront":"0","leasingMonthly":"266.61","leasingMonths":"18"}`; JSON-LD: `"priceCurrency":"BRL"`, `"price":"4415.08"` | HTML oficial `SM-X520NZADZTO`, script `globalShopInfo` no cabeçalho de compra e JSON-LD `Offer`; consulta 21/12/2026 | O HTML não explicita a condição de pagamento (Pix, boleto ou cartão à vista) do valor de R$ 4.415,08; 18 x R$ 266,61 = R$ 4.798,98; revalidar preço e condição antes do Gate |
| c12 | `editorial_synthesis` | s1, s2 | Sem trecho único: síntese que combina a ficha oficial e as medições do canal EscolhaSegura | Claims c1–c11 deste relatório | Vídeo pendente de aprovação; síntese editorial, não teste em mãos nem review aprovado |

### 4.4 Inconsistências e limites documentais (Samsung)

1. **Carregamento de 45 W:** aparece apenas no alt text de uma imagem comparativa (`Bateria: Tab S10 FE 8.000 mAh/45 W`) e no vídeo do EscolhaSegura (00:10:44–00:10:50); **não** está na tabela de especificações. Não tratar como spec consolidada até confirmação.
2. **Brilho:** a página fala em "até 800 nits no modo de alto brilho", mas a nota de rodapé diz "brilho máximo de 600 nits e externo de 800 nits no Modo Alto Brilho". O texto deve dizer "até 800 nits no Modo Alto Brilho", sem apresentar 800 nits como brilho típico.
3. **Versão do Android:** a tabela traz apenas "Sistema Operacional: Android", sem número de versão; não afirmar Android 15.
4. **Preço e condição:** R$ 4.415,08 contra preço de tabela R$ 4.799,00 (desconto de R$ 383,92 / 8%) e parcelamento em 18x de R$ 266,61 no cartão; a condição que gera o desconto de 8% não está explícita no HTML capturado.
5. **Correspondência de SKU:** o vídeo usa unidade azul, Wi-Fi, 8 GB; a página oficial é Cinza, `SM-X520NZADZTO`; o código não aparece em tela no vídeo. A aprovação humana do vídeo deve incluir essa confirmação.

### 4.5 Bloqueadores do Gate e decisão humana (Galaxy Tab S10 FE)

Bloqueadores registrados no pacote (`gate_requirements.pending_items`): vídeo-review `pending_approval` (somente humano aprova ou rejeita); confirmação da correspondência de SKU (unidade azul Wi-Fi 8 GB x `SM-X520NZADZTO` Cinza 128 GB); revalidação do preço de R$ 4.415,08 e da condição do desconto de 8%; confirmação da potência de 45 W; produção de arte final própria e licença verificada se houver foto real; revisão humana de texto, fontes, preço e disclosure de afiliado.

**Decisão exclusiva do humano:** (a) aprovar ou rejeitar o vídeo do EscolhaSegura e a correspondência com o `SM-X520NZADZTO`; se não aprovar, o pacote deve ser rebaixado para ficha/guia (não manter o rótulo `review`); (b) revalidar preço e condição de pagamento; (c) confirmar 45 W com a Samsung; (d) aprovar arte final e revisão editorial. Nenhuma aprovação foi fabricada.

## 5. Validação

### 5.1 Validador e schema atuais do master (`e2b625f`)

Comandos executados nos dois pacotes: `jsonschema` Draft 2020-12 com `FormatChecker` sobre `schemas/conexo-intake-1.schema.json`, e `mkt_flow_p0.intake_contract.validate_intake`. Saída literal:

```text
FILE: hisense-qd6sf.intake.json bytes 13907 BOM False
JSONSCHEMA errors: 0
VALIDATE_INTAKE OK:
{
  "schema": "conexo-intake/1",
  "idempotency_key": "hisense-qd6sf-guia-2026-12-21-v1",
  "origin_kind": "PRODUCT_DATA",
  "genre": "evergreen_guia",
  "submitted_by": "opencode",
  "claims": 11,
  "sources": 6,
  "media": 2,
  "gate_blockers": [
    "Vídeo-review: não foi localizado vídeo-review brasileiro do SKU exato 50QD6SF com medições instrumentais próprias; por isso o pacote sai como guia/ficha (evergreen_guia), com video_review.status=not_applicable. Se o Gate exigir review, um humano precisa localizar e aprovar vídeo-review do 50QD6SF vendido no Brasil ou manter o formato guia.",
    "Revalidar antes do Gate a oferta Amazon.com.br (ASIN B0HMX7CTSY, https://www.amazon.com.br/Hisense-Polegadas-50QD6SF-Hi-QLED-Upscaler/dp/B0HMX7CTSY): R$ 2.148,00, até 10x de R$ 214,80 sem juros, em estoque, Enviado/Vendido Amazon.com.br, Pix/cartão/NuPay, sem desconto Pix identificado na coleta de 21/12/2026.",
    "Esclarecer com a Hisense (ou manual/embalagem do 50QD6SF) as divergências oficiais: marketing de MiniLED com AI Dimming e 120Hz VRR versus tabela com DLED e 60Hz; campos vazios nas variantes 50/55/65 e nome QD68SG em 55/65; e o aviso legal de não suporte a HEVC (H.265) e Dolby Vision, que vídeos de terceiros contradizem.",
    "Produzir a arte final própria (capa e diagrama). Se o Gate exigir fotos reais, selecionar imagem com licença verificada (banco de imagens com página de licença conferida ou acervo próprio); nenhuma foto de fabricante, de banco de imagens ou de marketplace entrou como verified neste pacote.",
    "Revisão humana independente de texto, fontes, preço, divulgação de afiliado e conformidade antes de qualquer rascunho no WordPress; human_gate_required=true e publish_directly=false."
  ],
  "review_status": "PENDING_HUMAN_REVIEW"
}
pending_items lengths: [341, 310, 322, 290, 182]
claim lengths max: 427 claims 11 sources 6
unused sources: []
```

```text
FILE: galaxy-tab-s10-fe.intake.json bytes 14219 BOM False
JSONSCHEMA errors: 0
VALIDATE_INTAKE OK:
{
  "schema": "conexo-intake/1",
  "idempotency_key": "galaxy-tab-s10-fe-review-2026-12-21-v1",
  "origin_kind": "PRODUCT_DATA",
  "genre": "review",
  "submitted_by": "opencode",
  "claims": 12,
  "sources": 2,
  "media": 2,
  "gate_blockers": [
    "Vídeo-review candidato em status pending_approval: somente um humano pode aprovar ou rejeitar o vídeo do canal EscolhaSegura, https://www.youtube.com/watch?v=StMwyxvuaA4 (publicado em 26/06/2025; 100.081 visualizações na coleta de 21/12/2026), que mede AnTuTu 820.000 (00:04:47-00:04:49), 3DMark Wildlife 4.801 (00:04:52-00:04:56), autonomia (00:09:27-00:09:40) e recarga de 15 W em cerca de 3 h (00:10:35-00:10:42). Sem aprovação humana, o pacote não pode ser tratado como review.",
    "Confirmar a correspondência de SKU: a unidade do vídeo do EscolhaSegura é azul, 'apenas Wi-Fi' e com 8 GB de RAM (00:01:31-00:01:35, 00:03:04-00:03:06, 00:05:21-00:05:26), mas o código SM-X520NZADZTO não aparece em tela; a página oficial consultada é a versão Cinza, Wi-Fi, 8 GB/128 GB.",
    "Revalidar o preço oficial de R$ 4.415,08 (Samsung Brasil, 21/12/2026; preço de tabela R$ 4.799,00; desconto de R$ 383,92 / 8%; até 18x de R$ 266,61 no cartão) e confirmar na finalização qual condição de pagamento gera o desconto, pois o HTML não explicita Pix, boleto ou cartão à vista.",
    "Confirmar com a Samsung se a potência máxima de carregamento é 45 W: o valor aparece no vídeo do EscolhaSegura (00:10:44-00:10:50) e apenas em alt text de imagem comparativa na página oficial, não na tabela de especificações.",
    "Produzir a arte final própria (capa e diagrama). Se o Gate exigir fotos reais, selecionar imagem com licença verificada e conferir a página de licença; nenhuma foto de banco de imagens, de fabricante ou de marketplace entrou como verified neste pacote.",
    "Revisão humana independente do texto, fontes, preço datado, disclosure de afiliado e correspondência de SKU antes de qualquer rascunho no WordPress; human_gate_required=true e publish_directly=false."
  ],
  "review_status": "PENDING_HUMAN_REVIEW"
}
pending_items lengths: [481, 286, 286, 225, 252, 199]
claim lengths max: 458 claims 12 sources 2
unused sources: []
```

**Leitura do resultado:** o master aceita estruturalmente os dois pacotes, sem erros de schema/validador, e devolve `PENDING_HUMAN_REVIEW` com os bloqueadores do Gate (todos os `pending_items` viram `gate_blockers`). Isso não é aprovação editorial nem autorização de publicação.

### 5.2 Diagnóstico na prévia da Fase 1.1 (branch não integrada; somente leitura)

Para conferir a expectativa registrada antes da entrega, os mesmos JSONs foram testados contra os arquivos da branch `feat/multi-ia-fase11-endurecimento` (commit `cdff371`), em cópia local de trabalho — nada dessa branch foi versionado neste PR nem substitui o contrato do master. Saída literal:

```text
Hisense (evergreen_guia):
FASE 1.1 preview JSONSCHEMA errors: 0
FASE 1.1 preview VALIDATE OK: {"schema": "conexo-intake/1", "idempotency_key": "hisense-qd6sf-guia-2026-12-21-v1", "origin_kind": "PRODUCT_DATA", "genre": "evergreen_guia", "submitted_by": "opencode", "submitted_by_verified": false, "claims": 11, "sources": 6, "media": 2, "subjects": 0, "gate_eligible": false, "review_status": "PENDING_HUMAN_REVIEW"} blockers 5

Galaxy Tab S10 FE (review):
FASE 1.1 preview JSONSCHEMA errors: 1
FASE 1.1 preview REJECTED: ["review: video_review.status deve ser human_approved (piso D5); pending_approval/not_applicable nao sustentam review"]
```

**Leitura:** a prévia da Fase 1.1 aceita o Hisense como guia (`evergreen_guia`), com `gate_eligible=false` e 5 bloqueadores; se o Hisense fosse rotulado `review` sem vídeo `human_approved`, também seria rejeitado. O Galaxy Tab S10 FE é **rejeitado como esperado** enquanto o vídeo estiver `pending_approval`: a Fase 1.1 exige `video_review.status="human_approved"`, com `approved_by` e `approved_at` humanos identificados. O preço de ambos está datado e completo (`amount_brl`, `store`, `url`, `checked_at`) — a rejeição do review Samsung é só pelo vídeo não aprovado. Nenhuma aprovação foi inventada para contornar a validação.

### 5.3 O que não foi feito

- Não houve alteração de `mkt_flow_p0/`, `schemas/`, `docs/` nem do validador.
- Não houve `human_approved`, `verified`, teste em mãos ou declaração de aprovação.
- Não houve criação de rascunho no WordPress, publicação, agendamento ou merge.
- Não houve uso de foto de fabricante, marketplace ou banco de imagens como verificada.

## 6. Mídia

Durante a coleta não foi obtida foto de terceiro com licença clara e página verificável: a busca no Pexels encontrou bloqueio (HTTP 403/captcha) e a API do Wikimedia Commons retornou `cirrussearch-too-busy-error`. Em vez de usar imagem sem licença conferida, os dois pacotes propõem apenas mídia própria:

- **Hisense:** `own_art` (slot `capa`) e `own_diagram` (slot `diagrama_ficha_vs_marketing`), ambos `rights_status="own_work"`, autor "ConexoTech", licença "arte própria".
- **Samsung:** `own_art` (slot `capa`) e `own_diagram` (slot `diagrama_ficha_e_medicoes`), ambos `rights_status="own_work"`, autor "ConexoTech", licença "arte própria".

Os arquivos de arte ainda não foram produzidos. Qualquer foto real que o Gate venha a exigir precisará ser selecionada por humano e ter licença/autor/URL conferidos; `manufacturer_photo` não entra como `candidate_unverified` (o contrato só admite `verified` ou `rejected`) e nenhuma foto de fabricante foi incluída.

## 7. Decisão exclusiva do humano (resumo)

1. **Hisense QD6SF:** decidir se aceita a entrega como guia/ficha (sem vídeo-review do SKU exato) ou se exige um vídeo-review brasileiro aprovado do `50QD6SF`; revalidar a oferta Amazon; confirmar as divergências oficiais (MiniLED/DLED, 120 Hz/60 Hz, HEVC/Dolby Vision, variantes QD68SG); aprovar arte final; revisão editorial e de afiliado.
2. **Galaxy Tab S10 FE:** aprovar ou rejeitar o vídeo do EscolhaSegura (`pending_approval`) e a correspondência da unidade azul Wi-Fi 8 GB com o `SM-X520NZADZTO` Cinza; se rejeitar ou não houver aprovação, rebaixar de review para ficha/guia; revalidar preço/condição; confirmar 45 W; aprovar arte final; revisão editorial e de afiliado.
3. Somente depois dessas decisões humanas o Gate pode avaliar os pacotes; nada é publicado direto (`publish_directly=false`, `human_gate_required=true`).

## 8. Entrega e PR

- **Branch:** `feat/pautas-piloto-opencode` (base `origin/master` `e2b625f`)
- **Arquivos adicionados:** `pautas/inbox/hisense-qd6sf.intake.json`, `pautas/inbox/galaxy-tab-s10-fe.intake.json`, `pautas/inbox/RELATORIO-PAUTAS-PILOTO.md`
- **PR:** [#148 — feat(pautas): piloto conexo-intake/1 — Hisense 50QD6SF e Galaxy Tab S10 FE](https://github.com/rmsports33/MKT-RSS/pull/148) (aberto contra `master`, sem merge)
