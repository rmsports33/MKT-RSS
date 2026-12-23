# Política de desburocratização editorial (22/12/2026)

Documento normativo do projeto MKT-RSS / MDA AUTO. Aplica-se a toda entrega de
conteúdo produzida com apoio de IA: linter, auditoria, gate humano, PRs e
relatórios.

**Fonte ativa dos manuais:** `mkt-flow-escrita/MCA_AUTO_2.9.md` e
`mkt-flow-escrita/MDA_AUTO_Controlador_Autonomo.md`. As cópias em `_arquivo/`
estão congeladas e não devem ser editadas nem usadas como regra vigente.

## Fica (protege o leitor e o site)

1. **Pauta com fontes datadas e claims.** Toda afirmação sobre produto vem de
   fonte datada e registrada na pauta. (MCA §5, Claim Firewall; FICHA_DE_PAUTA.)
2. **Mídia com direitos e crédito.** Imagem só entra com licença verificada,
   crédito visível e alt text final. É lei e é confiança.
3. **Auditor de provedor diferente, um passe, teto de 2 correções.** A
   auditoria roda uma vez, por um provedor diferente do que escreveu. No
   máximo duas rodadas de correção; depois disso vai ao Gate como está.
4. **Gate humano com assinatura na versão exata.** A aprovação humana vale
   para a versão exata revisada (hash/recibo), nunca para "o artigo" em geral.
   Mudou o texto depois da assinatura → volta ao Gate. (docs/CHECKLIST_REVISAO.md.)
5. **Preço datado e revalidado no dia.** Preço, cupom, estoque e frete levam
   data de captura e são revalidados no dia da publicação. (MCA §6, dados
   voláteis.)

## Sai, ou vira aviso (protegia o processo, não o leitor)

1. **Linter:** bloqueia só três coisas:
   - invenção (dado sem fonte);
   - metadado interno vazando no texto final;
   - fonte ausente.
   Estilo, limiar e placeholder viram `WARN` e ficam para o Gate decidir.

   Mapeamento de severidade:

   | Achado | Severidade |
   |---|---|
   | invenção / afirmação sem fonte | BLOCKER |
   | metadado interno no texto | BLOCKER |
   | bloco de fontes ausente | BLOCKER |
   | estilo, tom, formatação | WARN |
   | limiar (mínimo de palavras etc.) | WARN |
   | placeholder não preenchido | WARN |

2. **Um PR por entrega, nunca por correção.** Correção pequena espera a
   próxima entrega e entra junto.
3. **Sem revisão cruzada de rotina entre IAs.** Só quando o proprietário
   pedir ou em mudança estrutural.
4. **Sem regeneração por defeito de estilo.** O ajuste de estilo é edição
   humana declarada, não reescrita automática do texto inteiro.
5. **Relatório curto:** resultado, limite honesto, próximo passo. Sem folha de
   confronto para artigo comum.

## Regra nova (teste antes de criar qualquer trava)

Antes de criar qualquer trava, responda:

- que dano ao leitor ela evita?
- quanto custa em tempo?

Se o dano é hipotético e o custo é real, não cria.

## Backstop do Gate

Como o linter passa a bloquear menos, o Gate humano é o backstop real de
estilo e limiar. Nenhum `WARN` segue para publicação sem uma decisão
registrada: corrigido ou aceito com justificativa curta no recibo do Gate.
Ver `docs/CHECKLIST_REVISAO.md`, item 7.

## Nota de implementação

Estado verificado em 22/12/2026:

- neste checkout só existem artefatos `linter.json` / `auditor.json` com o
  schema `conexo-draft-review/1`; não há código do linter;
- `mkt_flow_p0/intake_linter.py` não existe no working tree deste checkout;
- **localização confirmada em 22/12/2026 por `git fetch`:** repositório
  MKT-RSS (`rmsports33/MKT-RSS`), branch `master`, arquivo
  `mkt_flow_p0/intake_linter.py`, blob
  `a9c12477ef2858adf7316889fbd5bfc6f52b30c4` (SHA curto `a9c1247`,
  12.569 bytes). O clone local estava desatualizado (`master` avançou
  `f021ea9..9b8685c`) e foi apenas atualizado por fetch; o working tree não
  foi alterado para não misturar com o trabalho não commitado;
- portanto a tabela de severidade acima é a **especificação** a ser aplicada
  nesse arquivo, num PR só, junto com a próxima entrega.

As regras de PR, auditoria, Gate e relatório valem desde já para o trabalho
editorial feito neste repositório.
