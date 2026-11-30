# Procedimento de avaliação posterior — A/B cego

Data: 29/11/2026

A avaliação está **pendente e não foi iniciada**. Nenhuma nota foi preenchida, estimada ou fabricada. Este documento apenas fixa o procedimento para quando o proprietário tiver disponibilidade.

## 1. Premissa

O proprietário do ConexoTech é o **avaliador principal** e responde pela avaliação editorial final. Dois avaliadores auxiliares independentes completam o trio. Quem produziu os artigos não pontua; o coordenador não pontua.

## 2. Preparação do pacote cego

Para cada código `ART-001`…`ART-024`:

1. Texto completo da variante, sem marcação de grupo.
2. Briefing congelado da pauta, idêntico ao usado na geração.
3. Instruções de pontuação e escala.
4. Campos em branco para justificativa com trecho literal do texto.

O pacote **não** contém: chave A/B, `run_id`, grupo A/B, hashes de prompt, notas do Revisor Único/ASVE, diagnóstico aplicado nem identidade do produtor.

A ordem de apresentação deve ser a já sorteada e registrada na chave, sem revelar a correspondência.

## 3. Critérios e pesos

Conforme protocolo congelado:

| Critério | Peso |
|---|---:|
| Precisão factual | 25% |
| Completude e relevância | 15% |
| SEO técnico/editorial | 15% |
| AEO | 15% |
| GEO | 15% |
| Clareza e legibilidade | 10% |
| Originalidade e utilidade | 5% |

**Escala: decisão pendente.** Recomendação: 0 a 4 para todos os critérios, acompanhada de justificativa curta e trecho literal. A escala precisa ser fixada antes da primeira nota para que os três avaliadores usem a mesma régua. O `consolidar.py` apenas lê números; não impõe escala.

## 4. Regras de pontuação

- Cada nota precisa de justificativa vinculada a trecho do artigo e ao briefing.
- Fato inventado, fonte inventada ou atribuição falsa reprova o artigo, independentemente da nota.
- Informação essencial sem sustentação vira REVIEW, não aprovação.
- SEO, AEO e GEO não autorizam repetição artificial, simplificação que distorça fatos ou entidades inventadas.
- A nota é diagnóstica: não publica, não aprova e não libera versão no WordPress.
- O avaliador pode usar o mesmo modelo ou apoio assistido para conferir, mas deve declarar isso; não pode alegar revisão independente que não ocorreu.

## 5. Registro

Preencher `04_AVALIACOES_TEMPLATE.csv`: uma linha por código por avaliador = **72 linhas** (24 × 3). Cada linha deve conter justificativa e, quando aplicável, problema factual, fonte ausente, entidade incorreta, resposta incompleta e correção necessária.

O arquivo só é considerado fechado quando as 72 linhas estiverem preenchidas, com avaliador e data registrados.

## 6. Fechamento e abertura da chave

1. Congelar o CSV com as 72 notas e registrar data/hora.
2. Somente depois disso abrir `05_CHAVE_AB_SEPARADA.md`.
3. Rodar `scripts/consolidar.py` para calcular média ponderada por pauta e diferença B−A.
4. Aplicar os critérios de decisão do protocolo:
   - **FAVORÁVEL:** B−A ≥ 0,30; pelo menos 8/12 pautas melhoram; sem regressão factual; 3 avaliações documentadas.
   - **INCONCLUSIVO:** diferença menor que 0,30, divergência relevante entre avaliadores ou fator de confusão.
   - **DESFAVORÁVEL:** piora consistente de B, mais erros factuais ou dano à clareza/utilidade.
5. Resultado favorável é evidência de piloto — não prova estatística, não homologação e não autorização operacional.

## 7. Estado atual

| Item | Situação |
|---|---|
| Pacotes cegos | Não montados |
| Avaliação do proprietário | Pendente, sem nota |
| Avaliadores auxiliares | A designar |
| Notas registradas | 0 de 72 |
| Chave A/B | Fechada |
| Consolidação | Não executada |
| Publicação/aprovação | Nenhuma |

Fim do documento.
