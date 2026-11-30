# Aplicação igual do DNA nas variantes A e B — verificação documental

Data: 29/11/2026

Objetivo: demonstrar, antes da geração, que a identidade editorial é constante e que o único delta permitido entre A e B é o definido no protocolo congelado. Nenhum artigo foi gerado nesta verificação.

## 1. O que é igual nos dois braços

| Elemento | A | B | Origem | É constante? |
|---|---|---|---|---|
| DNA editorial (system prompt) | mesmo bloco | mesmo bloco | `06_DNA_EDITORIAL_CONEXOTECH.md` / `editorial_identity.py` | Sim |
| Hash do DNA | `cc9236…` | `cc9236…` | `DNA_PROMPT_SHA256` | Sim |
| Briefing congelado da pauta | idêntico | idêntico | `02_BRIEFINGS_CONGELADOS/PAUTA-XX.md` | Sim |
| Fontes autorizadas | mesmas URLs | mesmas URLs | briefing + verificação de 15/15 | Sim |
| Modelo e parâmetros | iguais | iguais | registro de execução | Sim |
| Contrato de qualidade | `6b55c8…` | `6b55c8…` | contrato vigente | Sim |
| Chave A/B | não visível | não visível | `05_CHAVE_AB_SEPARADA.md` | Sim |
| Diagnóstico SEO/GEO/AEO | ausente | presente | protocolo congelado, item "Revisor Único/ASVE" | **Não — único delta** |

## 2. Por que o DNA não pode virar diferença entre os braços

O DNA mora no prompt base do gerador (`SYSTEM_PROMPT = DNA_EDITORIAL_PROMPT`). A prova de aplicação é verificada por hash em `editorial_identity.normalizar_aplicacao_voz`: hash divergente é rejeitado; ausência vira `NOT_APPLIED`, nunca aprovação.

O briefing comum é preparado uma vez por pauta e reutilizado nos dois braços. O protocolo congelado diz explicitamente: "O mesmo briefing serve para os dois grupos" e "Alteração no briefing após a produção invalida o par A/B".

Portanto, qualquer ajuste de voz, tom, clareza ou proximidade com a identidade do site deve estar **no bloco comum**, antes da separação em A e B — nunca em apenas um braço.

## 3. Verificações obrigatórias antes de cada par

Registrar no `03_EXECUCAO_REGISTRO_TEMPLATE.csv`, por código cego:

1. `hash_brief` igual entre A e B da mesma pauta.
2. `hash_fontes` igual entre A e B.
3. `hash_prompt_base` (com DNA) igual entre A e B.
4. Mesmo modelo, temperatura, `max_tokens`, janela de contexto e orçamento de tempo.
5. `hash_contrato` igual a `6b55c87c15b004169a77a73d3064fb02072c1cc370e7c9be68bee20e9abde9f7`.
6. `diagnostico_disponivel = NAO` no A e `SIM` no B.
7. Nenhuma diferença não registrada entre os braços.

Se qualquer item divergir, o par é marcado como **CONFUNDIDO** e não entra na média principal, conforme o protocolo.

## 4. Armadilhas identificadas — exigem decisão, não foram alteradas

### 4.1 Dois experimentos diferentes no mesmo tema

- `scripts/prepare_mda_ab.py` implementa o experimento **MDA**: seu manifesto declara `only_delta = "mda_voice_guidance"`. Lá o tratamento é a lente adaptativa MDA, não o diagnóstico SEO/GEO/AEO.
- O protocolo congelado `00_PROTOCOLO_OPERACIONAL.md` define o tratamento B como **diagnóstico SEO/GEO/AEO**.

Usar o script MDA como se fosse este experimento **trocará a variável testada**. O mecanismo dele (mesmas entradas, um único delta, hashes) serve como modelo de engenharia; o conteúdo do delta precisa ser o do protocolo congelado. Qualquer troca exige autorização expressa.

### 4.2 Gêneros dos briefings

Os 12 briefings congelados usam `informativa`, `resposta_direta` e `entidades_fontes`. A função `normalize_brief` do motor aceita apenas `noticia`, `guia`, `analise`, `comparativo`, `review`, `nota_breve` — os três gêneros congelados **são rejeitados**.

Converter silenciosamente os gêneros alteraria a entrada comum e poderia invalidar o par. A conversão, se necessária, precisa de decisão e registro explícito. Os briefings não foram alterados.

### 4.3 O diagnóstico não muda o veredito sozinho

`diagnosticar_seo_geo_aeo()` é determinístico, local e "não altera veredito, não aprova e não publica" — ele anexa evidência ao parecer. Para que o braço B produza um texto diferente, é preciso definir como o revisor age sobre esse diagnóstico. Essa regra ainda não foi formalizada no pacote.

### 4.4 Escala de notas

O protocolo define pesos, mas não define a escala numérica dos sete critérios. O `consolidar.py` aceita valores numéricos e não impõe limite. A escala precisa ser fixada antes da avaliação para que os três avaliadores usem a mesma régua.

## 5. Conclusão parcial

O DNA **pode** ser aplicado igualmente a A e B; a arquitetura do motor já mantém o bloco de identidade fora do delta. Os quatro pontos acima são pendências de decisão, não falhas já corrigidas. Nenhum deles foi resolvido por alteração em arquivo congelado.

Fim do documento.
