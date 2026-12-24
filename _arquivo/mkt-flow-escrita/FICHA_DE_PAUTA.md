# FICHA DE PAUTA — preencha e envie para gerar o artigo
Copie este bloco, preencha o que souber e cole no chat.
O que faltar de essencial, a IA vai perguntar (nunca inventar).

```
PRODUTO: (ex.: Galaxy S26 Ultra)
PALAVRA-CHAVE: (ex.: galaxy s26 ultra review)
CATEGORIA: (slug: smartphones | notebooks | audio | ...)
TIPO: (review | comparativo | noticia | ranking)

FICHA OFICIAL (cole specs ou link oficial):
-

NÚMEROS MEDIDOS NO LAB (se testado; se não, escreva "não testado"):
-

PREÇOS + DATA DA CAPTURA (ex.: Amazon R$ 8.499 em 05/09/2026):
-

CONTRAS REAIS (obrigatório — ao menos 1):
-

LINK OFICIAL DO PRODUTO (se houver):
-

# --- OBRIGATÓRIO PARA TIPO=noticia (regra 14, 28/09/2026) ---
# Sem estes 3 campos, NÃO existe artigo: o item sai como link no digest.
# É o que faltou no post 9160 (reescrita sem nenhum dado próprio).

FONTE PRIMÁRIA OFICIAL (link de ONDE o fato nasceu — press release, estudo,
docs, blog oficial do fabricante. NÃO é a matéria de terceiro sobre o fato):
-

CRUZADO COM (outras fontes que você viu — 2 ou mais é o ideal. Se só tem
uma, escreva "só uma" e o item vira link, não artigo):
-

DADO PRÓPRIO DESTE ARTIGO (o número ou fato que NÃO existe em nenhuma das
fontes acima e que só sai porque você foi lá buscar — data da post original,
nome do estudo, número de outro recorte, medição sua). Se não tiver nada
disso, escreva "não tenho" e o item vira link, não artigo):
-

OBSERVAÇÕES / TOM ESPECÍFICO:
-
```
Regras: Mercado Livre = cole os dados (a IA nunca busca lá).
Links de afiliado: não precisa enviar — saem como placeholder e
você cola os Links Especiais no painel antes de publicar.

**Gate da regra 14:** o artigo só existe se a pauta trouxer ≥1 destes —
(1) preço brasileiro com data de captura, (2) link de fonte primária oficial,
(3) medição própria ou vídeo transcrito, (4) cruzamento de 2+ fontes com
critério de pontuação. Se não trouxer nenhum, a entrega correta é o item no
digest RSS com título + veículo + link. "Nãoachei pauta" é uma entrega válida.
Ferramenta que aplica o gate: `filtrar_valor_acrescentado()` em
`MY PROJECTS FLOW/mkt_flow_p0/content_filter.py`.
