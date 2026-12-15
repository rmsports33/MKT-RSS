---
name: Gerar artigo ConexoTech
description: Gera um artigo do site ConexoTech (qualquer gênero) a partir de um tema, produto, link ou notícia pedido no chat, usando o motor MKT-RSS e as diretrizes do projeto. Sempre produz rascunho PENDING_HUMAN_REVIEW, nunca publica.
---

# Gerar artigo ConexoTech

Use quando o proprietário pedir um artigo para o site a partir de um produto, notícia, link ou tema.

## 0. Contrato do motor
Rode e leia:
```
python -m mkt_flow_p0.motor descrever
```
Ele traz os gêneros, os documentos que valem e as regras. As diretrizes completas estão em
`docs/MODELO_ARTIGOS_CONEXOTECH_V1.md` (modelo único de todos os gêneros) e no `AGENTS.md`.

## 1. Classifique o pedido
- Produto com ficha → **review** (piso: ficha oficial do fabricante + vídeo-review aprovado).
- Notícia/link → **noticia**.
- Tema sem produto → **analise** ou **guia**.
- Oferta/preço → **oferta**, com preço lido de fonte oficial e datado.

## 2. Pesquisa na web (quando for necessário ou pedida)
- Use as ferramentas de busca da sessão (por exemplo `tools.jina.search_web` via `execute`, ou a busca web configurada).
- Abra as páginas escolhidas: **snippet não é fonte** para número, preço ou especificação.
- Hierarquia de fontes: página oficial do fabricante (ficha) > imprensa especializada (contexto) > marketplace (só preço datado) > redes sociais (nunca como fonte).
- Registre cada URL usada e a data de leitura; cite as fontes no artigo.
- Para priorizar produtos por segmento/faixa, use `python research.py top10 --segmento <segmento> --search-console-site "https://conexotech.com.br/" --search-console-dias 28` e, somente quando necessário, `--trends` em lotes comparáveis. Siga `docs/DEMANDA_TOP10_PRODUTOS_20261215.md`.
- Se a busca não encontrar fonte confiável, diga que não encontrou - nunca complete com conhecimento próprio.

## 3. Levante evidências (nada sem fonte)
- Link/tema: leia a página. Se o corpo for curto ou bloqueado, procure uma cobertura completa do mesmo assunto.
- Especificações: **somente** domínio oficial do fabricante (varejo e marketplace não são fonte de spec).
- Preço: coletor oficial (Shopee/Mercado Livre) ou "preço não divulgado" - nunca estimado.
- Vídeo: em português primeiro; entre os em português, o de maior audiência; só entra aprovado por humano.
- Imagem: própria ou banco licenciado; figura de produto só pela exceção nominativa documentada.
- Contexto brasileiro: implicação sustentada por fonte; sem material, justifique o recorte global.

## 4. Monte a pauta estruturada
JSON no formato `PRODUCT_DATA` (review) ou `ORIGINAL_TOPIC` (tema), com produto/variante,
fontes oficiais, especificações com URL, vídeo (canal, URL, fatos com timestamp), preço datado,
imagem com licença e links internos publicados (até 3).

## 5. Rode o motor
- Review:
  ```
  python -m mkt_flow_p0.motor review --pauta PAUTA.json --saida output/<slug> --gerar-redacao
  ```
  (ou `--redacao REDACAO.json` quando o texto já existir)
- Notícia/RSS: `python pipeline_rss.py --pauta-id ID` ou `--fonte NOME --limit 1`.

## 6. Entregue
- Apresente o artigo completo (ou o caminho do arquivo) e o resultado do motor.
- O status será `PENDING_HUMAN_REVIEW`. Diga explicitamente o que não foi verificado.
- Só crie rascunho no WordPress pela via supervisionada, com autorização, e **nunca publique**:
  publicação exige revisão humana e aceite da versão no Gate.

## Regras duras
- Não invente fato, número, preço, teste, benchmark, fonte ou direito de imagem.
- Não alegue teste próprio; medidas de terceiros entram como "medido por [canal]".
- Não publique, não agende e não altere post publicado.
