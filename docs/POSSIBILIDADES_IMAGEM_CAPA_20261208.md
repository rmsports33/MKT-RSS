# Possibilidades de imagem para capa — todas as marcas (08/12/2026)

> **Reconciliação 21/12/2026:** a política canônica de mídia é
> `docs/POLITICA_MIDIA_V1.md`. Onde este documento divergir dela
> (incluindo a exceção nominativa de fabricante de 11/12/2026 e o
> registro de Amazon como não adotado), vale a política v1; este texto
> fica como histórico da análise.


**Estado:** pesquisa documental. Nenhuma regra foi alterada. Este documento
organiza alternativas para decisão do proprietário. O projeto **não trabalha
com exclusividade de marca** — a política precisa valer para qualquer fabricante.

## 1. panorama: o que a regra atual permite

`data/image-rights-registry.json` separa três listas:

| Lista | Uso permitido | Exemplos |
|-------|---------------|----------|
| `sources` | **Capa** — exige licença documentada | Wikimedia Commons, Openverse, Pexels, Unsplash, Pixabay, Flickr, Rawpixel… |
| `official_sources` | **Apuração de fatos** — NÃO autoriza imagem | Samsung, Apple, Google, LG, Motorola, NVIDIA, Microsoft, Amazon, Meta, gov.br |
| `research_sources` | **Contexto/citação** — NÃO autoriza imagem | Tecnoblog, Canaltech, The Verge, Reuters, GSMArena… |

`mkt_flow_p0/image_protocol.py:41-43` recusa qualquer `source_page` fora de
`sources` com `IMAGE_SOURCE_NOT_ALLOWED`.

## 2. Todas as possibilidades encontradas

### A. Bancos gratuitos com licença documentada — já permitidos

| Fonte | Licença | Status no projeto |
|-------|---------|-------------------|
| Wikimedia Commons | CC0 / CC BY / CC BY-SA | ✅ já em `sources` |
| Openverse (agrega várias) | CC0 / CC BY / CC BY-SA / domínio público | ✅ já em `sources` |
| Pexels | Pexels License | ✅ já em `sources` |
| Unsplash | Unsplash License | ✅ já em `sources` (usado nas capas atuais) |
| Pixabay | Pixabay License | ✅ já em `sources` |
| Flickr, Rawpixel, Reshot, StockSnap etc. | conforme página individual | ✅ já em `sources` |

**Vantagem:** zero mudança de regra; proveniência e crédito já implementados.
**Limite:** foto genérica, raramente o produto exato do artigo.

### B. Press kits / newsrooms de fabricantes — licença editorial limitada

Encontrei políticas públicas de uso editorial:

| Fabricante | Fonte | O que diz |
|-----------|-------|-----------|
| Samsung | `news.samsung.com/medialibrary` | "property of Samsung Electronics... **provided for the media publishing purpose only**" |
| Apple | `apple.com/newsroom` | "download images" (recursos para imprensa) |
| Intel | `intel.com/.../press-hub` | press kits, logos, imagens, contatos para jornalistas |
| Motorola Solutions | `motorolasolutions.com/newsroom` | media kit com imagens para download |
| LG | `lg.com/us/newsroom` | imagens para imprensa, com aviso de que podem ser simuladas |

**Interpretação:** fabricantes oferecem fotos **para uso jornalístico/editorial**,
não para publicidade. Isso combina com o ConexoTech (análise crítica), mas a
licença é **limitada** — exige registrar os termos e conferir a página individual.

**No projeto:** exigiria adicionar o domínio do fabricante em `sources`, caso a
caso, com autorização do proprietário. Hoje `official_sources` não autoriza imagem.

### C. Fotos de produto em sites de vendas — não permitidas

| Loja | Motivo da recusa |
|------|------------------|
| Mercado Livre, Shopee | scraping proibido por ToS; regra explícita do projeto |
| Amazon e varejistas | imagem de terceiros, watermark, não é fonte primária (`docs/M04.16_FAIL_CLOSED_GATE.md:58`) |
| Qualquer vitrine | fora de `sources` → `IMAGE_SOURCE_NOT_ALLOWED` |

**Exceção teórica:** APIs oficiais de afiliado que cedam imagens licenciadas —
ainda assim, o projeto não usa imagem de afiliado como capa e a política de
economia prioriza gratuidade.

### D. Agências editoriais pagas — fora da política atual

| Serviço | O que oferece |
|---------|---------------|
| AP Images | licenças editoriais e comerciais (pagas) |
| Reuters Connect | licenciamento de fotos/vídeos de notícias |
| Getty Images | licença royalty-free / rights-managed (paga) |

**Limite:** a política do projeto diz "MVP grátis primeiro; pago só com receita
cobrindo". Não é caminho atual.

### E. Commons por marca — alternativa imediata sem mudar regra

O Wikimedia Commons tem categorias por fabricante
(`Category:Samsung monitors`, categorias Apple, LG, Motorola etc.) com fotos
reais sob CC BY-SA 4.0, crédito obrigatório e share-alike.

**Vantagem:** é o meio-termo entre "foto genérica" e "press kit do fabricante",
já dentro da lista branca.

### F. Geração de imagem original (IA)

Permitida quando a busca gratuita não encontra opção adequada
(`docs/AUDITORIA_OPENCODE_NAVEGADOR_IMAGENS_20261125.md:157`). Exige:

- prompt derivado do texto do artigo, sem foto de terceiro como referência
- `generated_by`, `generated_at`, `prompt`, `alt`, `caption`, `credit`
- `image_is_illustrative: true`, `official_product_photo: false`
- revisão visual 390/1440 e `third_party_branding_review: PASS_NO_THIRD_PARTY_BRANDING`
- consentimento do proprietário **por lote** (o de 12/11 cobre só 6 capas)
- saldo na conta do provedor de imagem

## 3. Direito autoral no Brasil (contexto)

- Lei 9.610/1998 protege toda obra produzida no Brasil; foto é obra protegida (art. 7º, VII)
- *Fair use* é doutrina dos EUA (17 U.S.C. §107), **não se aplica automaticamente no Brasil**
- Usar imagem exige autorização prévia e expressa ou licença; modificar (corte, edição) exige autorização específica (Manual de Comunicação do Senado)
- "Estar no site" ≠ "licença para reutilizar"

## 4. Recomendação de política (para decisão)

Ordem de preferência **por marca, não exclusiva**:

1. **Banco gratuito CC** (A) — caminho padrão, zero fricção
2. **Commons por marca** (E) — quando se quer foto real do produto sem mudar regra
3. **Press kit do fabricante** (B) — quando houver licença editorial explícita; adicionar domínio em `sources` caso a caso, com autorização e prova arquivada
4. **IA original** (F) — quando nada acima serve, com consentimento e saldo
5. **Nunca** sites de vendas/scraping (C) nem agências pagas sem decisão de orçamento (D)

## 5. O que exigiria decisão do proprietário

| Ação | Por que |
|------|---------|
| Adicionar domínio de fabricante em `sources` | Muda a regra de imagem do projeto |
| Assinar laudo de "sem marca de terceiro" em foto com logo do próprio assunto | Exige interpretar a regra (marca do produto ≠ marca alheia enganosa) |
| Recarregar saldo para geração IA | Envolve dinheiro |
| Contratar AP/Reuters/Getty | Envolve dinheiro e muda política de economia |

Nenhuma dessas ações foi executada nesta pesquisa.
