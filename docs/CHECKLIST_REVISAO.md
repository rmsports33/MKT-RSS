# Checklist de revisão — 5 min por rascunho (obrigatório antes de publicar)

O pipeline faz o trabalho pesado, mas a decisão final é sempre humana.
Só clique em **Publicar** depois destes 7 itens.

> A assinatura vale para a **versão exata** revisada. Qualquer edição depois
> da revisão invalida a aprovação e exige novo Gate.
> Política completa: `docs/POLITICA_DESBUROCRATIZACAO.md`.

## 1. Fatos fortes (2 min — o mais importante)
- [ ] Os 2–3 fatos centrais (nomes, números, datas, recursos) conferem com a fonte original linkada?
- [ ] Números com unidade certa (GB vs TB, mm vs cm, R$ vs US$)?
- [ ] Rumor está marcado como rumor (sem afirmação absoluta)?
- [ ] Se houver claim de produto com data (lançamento, preço), foi checado em 2ª fonte?

## 2. Título (30 seg)
- [ ] Inteiro, sem corte no meio da palavra?
- [ ] Promete só o que o texto entrega (sem clickbait além da fonte)?

## 3. Formatação (30 seg)
- [ ] Sem `**`, `##` ou `[texto](link)` literais no corpo?
- [ ] Listas aparecem como listas, não como parágrafos numerados à mão?
- [ ] Lead não repete o título palavra por palavra?

## 4. SEO (30 seg — Rank Math)
- [ ] Nota Rank Math ≥ 70? (título SEO + meta + slug preenchidos pelo pipeline)
- [ ] Categoria certa (não `Uncategorized`)? Tags coerentes (3–5)?

## 5. Imagem e fonte (30 seg)
- [ ] Foto tem a ver com a matéria e carrega?
- [ ] Link "Fonte original" abre a matéria certa?
- [ ] Se foto é de banco gratuito, o crédito está visível?

## 6. Compliance editorial (30 seg)
- [ ] Nada de aposta/adulto/violência que o filtro possa ter deixado passar?
- [ ] Tom de rumor claramente separado de fato confirmado?
- [ ] Aviso de afiliados do tema continua no rodapé (não remover)?

## 7. Avisos do linter (WARN)
O linter só bloqueia invenção, metadado interno e fonte ausente. Os demais
achados vêm como WARN e são decisão humana:
- [ ] Cada WARN foi corrigido ou **aceito com justificativa registrada** (motivo curto no recibo do Gate)?
- [ ] Nenhum WARN de placeholder ficou no texto publicado?
- [ ] Nenhum WARN de estilo foi "resolvido" por regeneração automática (a correção é edição declarada)?

**Regra de ouro:** na dúvida entre publicar e segurar, segure. Um rascunho
espera; um post errado indexa.
