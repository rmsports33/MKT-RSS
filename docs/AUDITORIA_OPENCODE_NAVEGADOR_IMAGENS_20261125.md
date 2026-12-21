# Auditoria OpenCode 2026 — navegador, permissões e imagens — 25/11/2026

> **Reconciliação 21/12/2026:** a política canônica de mídia é
> `docs/POLITICA_MIDIA_V1.md`. Onde este documento divergir dela
> (incluindo a exceção nominativa de fabricante de 11/12/2026 e o
> registro de Amazon como não adotado), vale a política v1; este texto
> fica como histórico da análise.


**Data:** 25/11/2026
**Escopo:** versões do OpenCode em 2026, buscador de internet, navegador nativo, configuração de permissões e uso de imagens no fluxo MKT-RSS.
**Status:** documento de referência. Não altera diretrizes, não autoriza publicação e não registra aprovação editorial.

---

## 1. O que foi verificado

### 1.1 Versões em 2026

- **258 releases publicadas** no repositório `anomalyco/opencode` em 2026: 196 da linha v1, 51 da linha v2, 7 do `process-daemon` e 4 prévias.
- Linha v1: `v1.0.222` (01/01) até `v1.19.6` (17/11).
- V2: `v2.0.0` em 11/09, `v2.1.0` em 20/10, `v2.2.0` em 27/10 e `v2.4.1` em 23/11 (atual).
- As tags `v2.0.0` a `v2.1.4` existem, mas **não têm nota de release** no GitHub (API retorna 404).
- V1 e V2 conviveram por cerca de um mês: a linha antiga continuou recebendo correções enquanto a v2 já estava em 2.3.x.

### 1.2 Buscador de internet

Melhorias confirmadas em 2026:

| Data | Versão | Mudança |
|---|---|---|
| 16/01 | v1.1.24 | Tool passou a reforçar a data atual |
| 17/04 | v1.4.10 | `EXA_API_KEY` repassada ao tool |
| 13/05 | v1.14.49 | Nome do provedor atualiza na interface |
| 20/08 | v1.18.19 | Busca ativada no provedor OpenCode Go |
| 29/10 | v2.2.1 | Busca do Console só aparece se o workspace habilitar |
| 04/11 | v2.2.6 | Política `websearch.use` por provedor |
| 17/11 | v2.3.1 | Resultado achatado: `[{url, title, content, published}]` |
| 23/11 | v2.4.0 | Provedor `claude-agent`; fim da espera de 5 s pelos plugins |

Estado atual: Exa, Firecrawl, Parallel, Tavily, TinyFish, `claude-agent` e a busca hospedada do Console (US$ 0,01 por busca). Modo `"random"` troca de provedor em caso de HTTP 429.

**Opções gratuitas confirmadas nos sites dos provedores:**

| Serviço | Limite gratuito | Cartão |
|---|---|---|
| TinyFish | TinySearch e TinyFetch grátis (500 buscas/hora) | Não |
| Tavily | 1.000 créditos/mês, renova dia 1º | Não |
| Exa | US$ 10 em créditos ao entrar e todo mês | Não |
| Firecrawl | 1.000 créditos/mês (cerca de 500 buscas) | Não |
| Parallel | Plano Launch gratuito; US$ 5/mês com cartão | Não, no Launch |

`claude-agent` usa o que já vem no plano Claude — não é grátis para quem não tem plano. Busca do Console é paga.

### 1.3 Navegador nativo

- Antes: links abriam no navegador do sistema.
- V2: painel de navegador ao lado da conversa.
- 20–23/11 (v2.4.0, PRs #63002 e #65073): Chromium embutido no app desktop, perfil persistente `persist:opencode-browser`, importação de logins/histórico de Chrome, Edge, Firefox, Safari e outros, extensões de loja, cookies criptografados, menu próprio, busca na página e diálogos.
- O agente controla o navegador pelo Code Mode (`tools.browser.*`), com `tabID` explícito: abrir aba, ler árvore de acessibilidade, clicar, preencher, capturar tela, ler console/rede, medir performance e rodar Lighthouse.
- O PR #63002 mediu 14.974 chamadas em quatro dispositivos, com 3.099 erros (20,7%); os principais grupos foram corrigidos.

Fontes: documentação oficial V2 (`opencode.ai/docs`), API pública do GitHub e PRs #63002, #65073, #65704, #64471, #61557.

---

## 2. Como configurar o navegador e as permissões

### 2.1 Pré-requisito

O navegador só funciona com o **app desktop do OpenCode** aberto e a sessão conectada a ele. No terminal puro, o agente responde `[browser.not_attached]`.

Se o app desconectar no meio de uma ação, o erro é `[browser.disconnected]`.

### 2.2 Onde fica a regra

Em `opencode.jsonc` (global em `~/.config/opencode/`, ou no projeto). A configuração recarrega sozinha; use `/reload` só para forçar.

**Proibir tudo:**

```jsonc
{
  "$schema": "https://opencode.ai/config.json",
  "permissions": [
    { "action": "browser", "resource": "*", "effect": "deny" }
  ]
}
```

**Proibir só ações que escrevem** (deixar ler):

```jsonc
{
  "permissions": [
    { "action": "browser", "resource": "click", "effect": "deny" },
    { "action": "browser", "resource": "fill", "effect": "deny" },
    { "action": "browser", "resource": "press", "effect": "deny" },
    { "action": "browser", "resource": "files.upload", "effect": "deny" },
    { "action": "browser", "resource": "files.drop", "effect": "deny" },
    { "action": "browser", "resource": "dialog", "effect": "deny" }
  ]
}
```

**Proibir só para um agente:**

```jsonc
{
  "agents": {
    "explore": {
      "permissions": [
        { "action": "browser", "resource": "*", "effect": "deny" }
      ]
    }
  }
}
```

### 2.3 Operações que podem ser usadas como `resource`

`tabs.list`, `tabs.open`, `tabs.focus`, `tabs.close`, `navigate`, `back`, `forward`, `reload`, `stop`, `frames`, `snapshot`, `find`, `evaluate`, `click`, `hover`, `drag`, `fill`, `fill_form`, `select`, `check`, `press`, `scroll`, `wait`, `screenshot`, `dialog`, `files.upload`, `files.drop`, `files.list`, `files.get`, `console`, `network.list`, `network.get`, `trace.start`, `trace.stop`, `trace.analyze`, `cpu.start`, `cpu.stop`, `cpu.analyze`, `heap.snapshot`, `heap.summary`, `heap.query`, `heap.object`, `heap.compare`, `lighthouse` e `preview` (mostrar arquivo do workspace). Curingas como `files.*` funcionam. A última regra que casa vence.

### 2.4 A armadilha do `ask`

Em sessão com o app desktop anexado, uma regra `"effect": "ask"` **não pergunta**: a conexão concede o acesso e a chamada acontece. Para bloquear de verdade, use **`deny`**.

Mesmo com `deny`, as ferramentas continuam aparecendo na lista do agente. Isso é comportamento conhecido: toda chamada é recusada antes de qualquer ação.

### 2.5 Como testar

Pedir ao agente para abrir um site. Com a regra ativa, ele responde:

```text
[browser.denied] Browser tools are denied for this agent by configuration; no action ran. Do not retry browser tools.
```

Para liberar, apague a linha ou troque `deny` por `allow`.

### 2.6 Sites importantes do fluxo MKT-RSS

| Site | Uso | Cuidado |
|---|---|---|
| `conexotech.com.br/wp-admin` | Rascunhos, SEO, links internos, revisão do dono | Nunca publicar sozinho |
| `staging.conexotech.com.br` | Testar antes da produção | Lugar seguro para experimentar |
| `github.com/rmsports33` | Issues, PRs, diffs | Commits já autorizados; só conferir |
| `hpanel.hostinger.com` | Domínio, DNS, cron, e-mails | Confirmação antes de mexer |
| `docs.google.com` / `sheets.google.com` | Planilha de links afiliados | Conferir links antes de salvar |
| `opencode.ai/console` | Busca hospedada, gastos, membros | Mexe em cobrança |

Não alterar: Mercado Livre e Shopee (proibição de scraping no projeto); fontes de notícia (somente leitura e citação); Wikimedia/Unsplash apenas para verificar licença.

**Limite da regra:** o `opencode.jsonc` controla ações, não sites. Não há como escrever “permitir clicar só no WordPress”. Permissões por site (câmera, microfone, notificações) ficam em Settings › Browser › Advanced do app. Na prática: deixe o agente ler qualquer site e só libere clicar/escrever com acompanhamento humano.

---

## 3. Imagens — diretrizes e proposta

### 3.1 O que NÃO muda

- Buscar em banco gratuito primeiro.
- Provar origem, autor e licença antes de usar.
- Revisão visual e dos recortes 390/1440 px.
- Nunca publicar sozinho.
- IA somente quando a busca gratuita não encontra opção adequada.
- Imagem do RSS nunca vira capa sem direito.

Ampliar o catálogo é **ampliação de opções dentro da mesma tranca**, não afrouxamento de regra.

### 3.2 Situação atual

`mkt_flow_p0/image_protocol.py` aceita só `CC0-1.0`, `CC-BY-4.0` e `CC-BY-SA-4.0`, com URL oficial exata. O `image_figure` escreve crédito fixo “/ Wikimedia Commons”.

Na prática, o projeto já usou Pexels com prova documentada (`docs/editorial-evidence/9810/image-license-proof.json`), mas pelo caminho supervisionado — não pelo validador automático.

### 3.3 Aplicado em 25/11/2026

Foi criado `data/image-rights-registry.json` com duas partes:

- `licenses`: id, URL oficial, exige crédito?, uso comercial?, permite recorte?, compartilhar igual?. Inclui as três licenças Creative Commons anteriores mais Pexels, Unsplash e Pixabay.
- `sources`: lista branca de domínios — `commons.wikimedia.org`, `openverse.org`, `pexels.com`, `unsplash.com`, `pixabay.com`, `flickr.com`, `europeana.eu`, `si.edu`, `metmuseum.org`, `rijksmuseum.nl`, `artic.edu`, `clevelandart.org`, `loc.gov`, `nasa.gov`, `noaa.gov`, `usgs.gov`, `geograph.org.uk`, `burst.shopify.com`, `stocksnap.com`, `reshot.com`, `rawpixel.com`, `picjumbo.com`, `kaboompics.com`, `freepik.com`.

Mudanças aplicadas em `mkt_flow_p0/image_protocol.py`:

1. Nova `load_registry()` lendo o JSON.
2. `validate_resource()` troca o `LICENSES` fixo pelo JSON e valida o domínio da `source_page` contra a lista branca (`IMAGE_SOURCE_NOT_ALLOWED` quando fora dela).
3. `image_figure()` usa `source_name` do recurso — ou o nome do domínio no registro — em vez de “Wikimedia Commons” fixo.

`data/licensed-image-catalog.json` ganhou `source_name` na entrada existente.

Trancas mantidas: `rights_review = DOCUMENTED_SOURCE_CHECK`, hash da original e dos recortes, `visual_review`, `content_fit`, `third_party_branding_review` e `wordpress_written: false`.

Dois testes novos em `tests/test_image_protocol.py` cobrem: domínio fora da lista branca é recusado; crédito usa o nome do registro (Pexels) e não “Wikimedia Commons”.

### 3.4 Geração de imagem com IA

**Permitido:** gerar imagem original só com o texto do artigo (briefing, tese, fatos verificados). O código já prevê `AI_GENERATION_REQUIRED` e exige `generated_by`, `generated_at`, `prompt`, `alt`, `caption`, `credit` e `content_fit_review: PASS`.

**Não permitido:** usar imagem sem licença verificada como entrada ou referência da IA. Gerar algo “baseado em” foto de terceiro pode continuar sendo obra derivada. O mesmo vale para pedir “igual à imagem X”.

Para foto de produto específico, não inventar aparência: usar descrição neutra ou ficar sem capa. O prompt do código já proíbe logos, prints falsos e detalhes de interface sem respaldo.

Registro necessário por lote: prompt, ferramenta, data, hash da imagem final, `image_is_illustrative: true`, `official_product_photo: false`, revisão visual 390/1440 e `third_party_branding_review: PASS_NO_THIRD_PARTY_BRANDING`. O consentimento de 12/11 (`owner-consent-six-ai-covers-20261112.json`) vale apenas para as seis capas daquele lote; não autoriza lotes novos. Publicação continua dependendo do Gate e de revisor diferente do autor.

### 3.5 Ordem para aplicar a proposta

1. Criar o JSON com as três licenças atuais mais Pexels e Unsplash (já com prova no repositório).
2. Ajustar as três funções do `image_protocol.py`.
3. Rodar apenas `tests/test_image_protocol.py` e `tests/test_image_batch_uniqueness.py` — sem Actions.
4. Registrar a mudança neste registro único.
5. Ampliar a lista de domínios aos poucos, um por vez, com licença conferida na página individual.

### 3.6 Fontes de apuração (somente leitura)

Em 25/11/2026 o registro foi ampliado com duas listas **separadas** das imagens:

- `research_sources`: X (antigo Twitter), grandes portais mundiais (The Verge, TechCrunch, WIRED, TechRadar, Engadget, Ars Technica, CNET, Tom's Hardware, Android Authority, 9to5Google, 9to5Mac, MacRumors, GSMArena, The Register, Reuters, AP, BBC, The Guardian, NYT, Bloomberg) e portais brasileiros (Tecnoblog, Canaltech, Exame, Olhar Digital, Oficina da Net, Promobit, Top Tecnologia, JáCotei, MacMagazine, Mundo Conectado, The Tech, Gizmodo Brasil, FCC ID).
- `official_sources`: Apple, Samsung, Google, Android Developers, NVIDIA, Microsoft, LG, Amazon, Meta e `gov.br` (Anatel).

**Essas listas não autorizam imagem.** Somente `sources` entra na validação de `source_page`; qualquer domínio de apuração usado como origem de imagem continua sendo recusado com `IMAGE_SOURCE_NOT_ALLOWED`.

Regras para uso:

- Portais servem para **contexto, citação e contraponto**, não para copiar texto nem para virar capa (imagem de portal costuma ter marca/direito de terceiro).
- Post no X é **pista extraoficial**, não confirmação. Registrar URL, autor e data; cruzar com fonte oficial antes de afirmar qualquer fato.
- Nunca usar imagem de post do X ou de portal como capa sem licença verificada e página individual comprovada.
- Fontes oficiais têm precedência sobre portais e redes sociais quando há conflito.

---

## 4. Status

- A proposta do item 3.3 foi aplicada: catálogo de regras criado, três funções ajustadas e `source_name` acrescentado ao catálogo de imagens.
- O item 3.6 foi aplicado: fontes de apuração e fontes oficiais acrescentadas como listas separadas, sem efeito sobre a validação de imagem.
- Testes focados: `python -m pytest tests/test_image_protocol.py tests/test_image_batch_uniqueness.py -q` → **13 passed**.
- Checagem do registro único: `python tools/check_registro_unico.py` → **OK**.
- Nenhuma imagem foi gerada, publicada ou associada a artigo; nenhuma publicação foi feita.
- Não houve commit: as alterações ficam no workspace para revisão do proprietário.
