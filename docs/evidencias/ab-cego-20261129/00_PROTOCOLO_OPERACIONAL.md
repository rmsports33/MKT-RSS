# Protocolo operacional — A/B cego SEO/GEO/AEO

Objetivo: medir se os diagnósticos integrados de SEO técnico, AEO e GEO melhoram a qualidade editorial sem prejuízo de precisão factual, clareza ou confiabilidade das fontes.

## Desenho

- 12 pautas independentes.
- 2 variantes por pauta: A = controle sem diagnóstico; B = tratamento com diagnóstico.
- 24 artigos, 3 avaliadores independentes, 72 avaliações.
- Pesos: precisão 25%, completude 15%, SEO 15%, AEO 15%, GEO 15%, clareza 10%, originalidade 5%.

## Papéis

| Papel | Faz | Não faz |
|---|---|---|
| Coordenação | congela briefings, sortea códigos, guarda a chave, consolida | pontuar artigos |
| Produção | gera A e B com o mesmo briefing | ver a chave, pontuar |
| Avaliadores | pontuam às cegas e verificam fatos | conhecer grupo, run_id, notas do sistema |
| Revisor Único/ASVE | fornece diagnosticos ao grupo B | aprovar ou publicar |
| Gate V1 | fora do experimento | participar da decisão |

## Cegamento

1. Usar os 24 códigos `ART-001`…`ART-024` já sorteados.
2. A chave fica em `05_CHAVE_AB_SEPARADA.md`, fora do pacote dos avaliadores.
3. Misturar a ordem de apresentação antes de entregar aos avaliadores.
4. Abrir a chave somente após as 72 notas fechadas.

## Controle de fatores de confusão

Registrar obrigatoriamente: modelo, prompt, parâmetros, tempo disponível, fontes usadas e qualquer diferença entre A e B que não seja o diagnóstico. Se houver divergência, o par é classificado como **confundido** e não entra na média principal.

## Regras de segurança editorial

- Invenção factual grave reprova o artigo, independentemente da nota.
- Fonte inventada ou atribuição falsa reprova o artigo.
- Informação essencial sem sustentação exige revisão.
- SEO não autoriza repetição artificial.
- GEO não autoriza inventar entidades ou relações.
- AEO não autoriza simplificar até distorcer fatos.

Nenhum artigo será publicado em consequência deste experimento; nenhuma nota autoriza publicação.

## Critérios de decisão

| Classificação | Condição |
|---|---|
| FAVORÁVEL | B−A ≥ 0,30; pelo menos 8/12 pautas melhoram; sem regressão factual; 3 avaliações documentadas |
| INCONCLUSIVO | diferença < 0,30, divergência relevante entre avaliadores ou fatores de confusão |
| DESFAVORÁVEL | piora consistente de B, aumento de erros factuais ou dano à clareza/utilidade |

Resultado favorável é evidência de piloto, não prova estatística definitiva nem autorização operacional.

## Arquivos do pacote

- `01_PAUTAS_TEMPLATE.csv`
- `02_BRIEFING_TEMPLATE.md`
- `03_EXECUCAO_REGISTRO_TEMPLATE.csv`
- `04_AVALIACOES_TEMPLATE.csv`
- `05_CHAVE_AB_SEPARADA.md`
- `scripts/consolidar.py`
- `RELATORIO_PREPARACAO_AB_CEGO.md`
