# Imagens de afiliado em reviews — possibilidades e limites (08/12/2026)

> **Reconciliação 21/12/2026:** a política canônica de mídia é
> `docs/POLITICA_MIDIA_V1.md`. Onde este documento divergir dela
> (incluindo a exceção nominativa de fabricante de 11/12/2026 e o
> registro de Amazon como não adotado), vale a política v1; este texto
> fica como histórico da análise.


**Estado:** pesquisa documental. Nenhuma regra alterada, nenhuma imagem baixada
de marketplace, nenhuma credencial usada. Vale para **qualquer marca**, não só Samsung.

> **Atualização — decisão do proprietário (11/12/2026):** links curtos reais
> de afiliado estão adotados quando fornecidos por programa oficial/API ou
> evidência salva (ex.: `s.shopee.com.br/...`), sempre com disclosure visível,
> preço datado e produto correspondente. O modelo nunca inventa nem altera o
> token. O placeholder `[LINK AFILIADO: loja — produto]` fica apenas como
> pendência em rascunho — nunca publicar com placeholder. Esta atualização
> substitui as menções a placeholder permanente nas §§ 4 e 6 abaixo.

## 1. O que os programas de afiliado permitem

### Amazon Associates — permitido, mas só pelos canais oficiais

Cláusula literal do Operating Agreement (`affiliate-program.amazon.com/help/operating/agreement`):

> "In order to facilitate your advertisement of these items or services, we may make available to you data, **images**, text, link formats, widgets, links, marketing content, and other linking tools, application program interfaces... ('**Program Content**'). Program Content specifically excludes any data, images, text... relating to product offerings on any site other than the Amazon Site."

Interpretação: imagens disponibilizadas pelo programa (PA-API / Creators API /
SiteStripe) são **Program Content** licenciado para uso no site do afiliado.
**Não** é permitido baixar a imagem diretamente da página do produto por scraping.

Requisitos: conta de afiliado ativa, credenciais da PA-API, links com tag
própria e disclosure visível ("As an Amazon Associate I earn from qualifying
purchases").

### Shopee Affiliate — permitido via materiais do programa

Os termos do programa definem "Affiliate Links" como materiais publicitários
disponibilizados pela Shopee, **incluindo graphics, artwork e texto**. Ou seja,
imagem fornecida pelo programa é utilizável; imagem obtida por scraping não.

### Mercado Livre — proibido no projeto

A skill `pesquisa-conexotech` é explícita: **"NUNCA buscar/extrair páginas do
Mercado Livre (ToS proíbe automação)"**. Não há exceção para imagem.

## 2. O bloqueio interno do MKT-RSS

Mesmo com imagem licenciada por programa de afiliado, o domínio do marketplace
**não está** na lista `sources` de `data/image-rights-registry.json`. O validador
`mkt_flow_p0/image_protocol.py:41-43` recusa com `IMAGE_SOURCE_NOT_ALLOWED`.

Para usar imagem de afiliado como **capa**, seria preciso:
1. Autorização do proprietário para adicionar `amazon.com` / `shopee.com` em `sources`
2. Prova dos termos do programa arquivada como `rights_review: DOCUMENTED_SOURCE_CHECK`
3. Credenciais reais da PA-API / API de afiliado — **hoje ausentes** no `.env`

## 3. Distinção importante: capa × figura do produto

| Uso | Recomendação |
|-----|--------------|
| **Capa do artigo** | Manter banco CC / Commons / IA — imagem editorial neutra, sem marca |
| **Figura dentro do review** ("indicação do produto") | Imagem do programa de afiliado é adequada: mostra o produto que está sendo analisado |

Misturar os dois papéis gera dois problemas: (a) capa com marca parece endosso;
(b) figura de afiliado sem disclosure fica irregular.

## 4. Política proposta para figura de afiliado (para decisão)

Campos obrigatórios por imagem:

```
source_type: affiliate_program_image
program: amazon | shopee
provider_item_id: ASIN / item id
source_page: URL pública do produto (NÃO URL de afiliado)
image_url: URL devolvida pela API oficial
author/publisher: nome do programa ou do vendedor conforme a API
license: termos do programa de afiliado
license_url: URL oficial dos termos
checked_at: data da consulta
rights_review: DOCUMENTED_SOURCE_CHECK
disclosure: visível no artigo
affiliate_link: link curto real fornecido pelo programa/API ou evidência salva
```

Regras preservadas da skill `pesquisa-conexotech`:
- Usar somente link curto real fornecido pelo programa/API ou evidência salva; nunca inventar nem alterar o token. Placeholder só como pendência em rascunho
- Disclosure visível é inegociável
- NUNCA extrair Mercado Livre
- Preço sempre com data de captura

## 5. Estado atual das credenciais

| Variável | Situação |
|----------|----------|
| `AMAZON_PA_API_ACCESS_KEY` | ausente |
| `AMAZON_PA_API_SECRET_KEY` | ausente |
| `AMAZON_PA_API_ASSOCIATE_TAG` | ausente |
| `AMAZON_PA_API_REGION` | ausente |
| Shopee / Mercado Livre | ausente |

Sem credenciais, **não é possível** obter imagem licenciada via API oficial.
Qualquer tentativa de buscar imagem diretamente na vitrine seria scraping —
proibido.

## 6. Decisões necessárias do proprietário

1. Criar/habilitar conta de afiliado com credenciais reais (Amazon e/ou Shopee)
2. Autorizar adicionar domínios de afiliado em `sources` **apenas para figura**, não capa
3. Aprovar o formato de proveniência acima e o disclosure
4. Manter a proibição de Mercado Livre; links curtos reais somente de programa oficial/API ou evidência salva

Nada disso foi executado nesta pesquisa.
