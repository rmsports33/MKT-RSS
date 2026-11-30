# Relatório de avanço — A/B cego — 29/11/2026

Nenhum artigo foi gerado. Nenhuma nota foi fabricada. A chave A/B permanece fechada. Briefings, protocolo, contrato, repositórios, WordPress, Turso, PRs e produção não foram alterados.

## 1. O que foi concluído nesta rodada

| Entrega | Arquivo | Resultado |
|---|---|---|
| DNA editorial formalizado | `06_DNA_EDITORIAL_CONEXOTECH.md` | Identidade inteligente e acessível, princípios, limites, "evitar" e mapeamento para o hash canônico |
| Aplicação igual do DNA em A e B | `07_APLICACAO_IGUAL_DNA_AB.md` | Constâncias e único delta identificados; checklist de 7 verificações por par |
| Arquitetura das 24 variantes | `08_ARQUITETURA_PRODUCAO_24_VARIANTES.md` | Papéis, entradas comuns, seis etapas, restrições |
| Procedimento de avaliação posterior | `09_PROCEDIMENTO_AVALIACAO_POSTERIOR.md` | Cegamento, critérios, 72 linhas, fechamento e consolidação |
| Governança registrada | `08_...` e `09_...` | Proprietário = avaliador principal; avaliação adiada; coordenador não pontua |

Verificações feitas no código do motor, sem alterá-lo:

- DNA canônico em `editorial_identity.py`, hash `cc9236105a6c47e0bb0416ff9615ad869e5d99fb3871665597757025b29ef675`.
- Gerador usa `SYSTEM_PROMPT = DNA_EDITORIAL_PROMPT` — bloco comum a qualquer artigo.
- `scripts/prepare_mda_ab.py` prova, com asserção, que seu par difere apenas por `mda_voice_guidance` e nunca chama provedor.
- `diagnosticar_seo_geo_aeo()` é determinístico, local e não altera veredito nem aprova.

## 2. Estado consolidado

| Etapa | Estado |
|---|---|
| Protocolo | Congelado, inalterado |
| 12 pautas e briefings | Congelados, inalterados |
| Fontes verificadas | 15/15 (14 automáticas + TIME por leitura humana) |
| PAUTA-03 | Ressalva resolvida — PASS |
| DNA editorial | Formalizado |
| Igualdade A/B | Verificada documentalmente |
| Arquitetura de produção | Apresentada |
| Procedimento de avaliação | Preparado |
| Produtor | A designar |
| Avaliadores auxiliares | A designar |
| Geração das 24 variantes | **Bloqueada** |
| 72 avaliações | **Pendentes — 0 registradas** |
| Chave A/B | **Fechada** |

## 3. Pendências eliminadas sem depender dos avaliadores

1. Formalização da identidade editorial.
2. Verificação de que o DNA é constante nos dois braços.
3. Arquitetura de produção com responsabilidades por papel.
4. Procedimento de avaliação posterior, incluindo cegamento e fechamento.
5. Mapeamento dos quatro pontos técnicos que ainda podem invalidar o experimento.
6. Governança: proprietário como avaliador principal, sem assumir produção e sem pontuar agora.
7. Ressalva da fonte TIME fechada (rodada anterior).

Nada disso exigiu disponibilidade dos avaliadores nem autorização de geração.

## 4. Decisões exigidas do proprietário

| ID | Decisão | Por que é necessária |
|---|---|---|
| D1 | Designar o **produtor** das 24 variantes | Nenhum nome foi inventado; quem produz não pode pontuar |
| D2 | Designar os **dois avaliadores auxiliares** | O trio independe do coordenador e do produtor |
| D3 | Confirmar que o tratamento B é **diagnóstico SEO/GEO/AEO**, não lente MDA | O script do repositório implementa outro experimento; usá-lo trocaria a variável |
| D4 | Escolher geração: **duas execuções por pauta** ou **um rascunho base replicado** | Afeta diretamente a comparação e o registro de 24 códigos |
| D5 | Definir como o diagnóstico SEO/GEO/AEO deve alterar a revisão do braço B | A função anexa evidência e não muda o veredito sozinha; sem regra, o efeito pode ser nulo |
| D6 | Fixar a **escala** dos sete critérios | O protocolo define pesos, mas não a régua numérica; recomendação: 0–4 |
| D7 | Decidir sobre os **gêneros** dos briefings congelados | `informativa`, `resposta_direta` e `entidades_fontes` são rejeitados por `normalize_brief`; conversão silenciosa alteraria a entrada comum |

## 5. Autorizações exigidas do proprietário

| ID | Autorização | Escopo |
|---|---|---|
| A1 | Capturar o **texto integral** das fontes autorizadas | Somente leitura; registrar hash; sem alterar briefings |
| A2 | Executar **preflight local sem provedor** | Preparar prompts e hashes em pasta privada; nenhum artigo gerado |
| A3 | Gerar os **24 artigos** | Somente após D1–D7; sem escrita remota; sem publicação |
| A4 | Montar os **24 pacotes cegos** | Após os artigos; chave separada |
| A5 | Abrir a chave e consolidar | **Somente após as 72 notas fechadas** — não solicitado agora |

## 6. Integridade

Briefings congelados: 12/12 com hash inalterado. Protocolo, chave A/B e planilha de pautas: hashes inalterados. Nenhum arquivo do repositório foi modificado nesta rodada.

## 7. Conclusão

A preparação documental está pronta. O projeto não está parado pela falta de tempo do proprietário: a avaliação foi reservada, sem nota fabricada. O que resta depende de decisões e autorizações expressas — não de disponibilidade para pontuar.

Fim do relatório.
