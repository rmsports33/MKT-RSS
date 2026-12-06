# Auditoria comparativa — Tecnoblog x ConexoTech — 25/11/2026

**Data:** 25/11/2026
**Escopo:** home do Tecnoblog (`tecnoblog.net`), home do ConexoTech (`conexotech.com.br`), WordPress REST público, feed RSS e blocos JSON-LD. Nenhuma escrita remota.
**Status:** diagnóstico para decisão do proprietário. Não autoriza publicação nem altera o Gate.

---

## 1. O que foi visto no Tecnoblog

- Título: `Tecnoblog • tecnologia que interessa` — marca + benefício, curto.
- Descrição: “Tecnologia que interessa – smartphones, hardware, games e aplicativos...”.
- Navegação: Achados, Melhores Ofertas, Guias, Comparativos, Fichas Técnicas, Comunidade, Celulares, Segurança e Privacidade, Jogos, Sistemas Operacionais, Redes Sociais, Streaming, Inteligência Artificial, Telecomunicações.
- **Frescor:** várias notícias no mesmo dia — “Hoje às 10:40”, 10:25, 10:06, 08:52, 00:40 — com autor nomeado em cada uma.
- Cards trazem: categoria, título, resumo de 1–2 frases com dado concreto, hora relativa, autor e contagem de comentários.
- Seções: Achados (ofertas), Mais Populares (ranking numerado), Originais (reportagens próprias), Marcas Parceiras (publi editorial identificado), Responde (conteúdo evergreen: direitos autorais, ABNT, health tech).
- Guias e comparativos com autoria e data: “Poco X8 vs Poco X8 Pro”, “Melhor celular custo-benefício em 2026”, “Melhor teclado gamer em 2026”.
- 1 bloco JSON-LD na home.

## 2. O que foi visto no ConexoTech

- Título: `ConexoTech - Reviews independentes, comparativos justos e notícias de tecnologia.` — **corrigido** em relação ao registro de 18/11, que apontava `ConexoTech -` quebrado.
- Descrição e canonical corretos; `og:title` presente; H1 presente.
- Estrutura boa: Review da Semana com pontos fortes/fracos e veredito em uma frase; Ranking Atualizado com notas; Comparativos com tabela e vencedor por critério; bloco “Pesquisa séria, não palpite”.
- Navegação: Início, Notícias, Reviews, Guias, Comparativos, Ranking, Como avaliamos, Sobre nós, Contato, Assinar grátis.
- **Frescor:** últimos posts publicados em **13/11/2026**. O feed RSS tem `lastBuildDate` em 13/11. Em 25/11 isso representa **12 dias sem publicação**.
- Notícias da home mostram “2 SEMANAS ATRÁS” em pelo menos 9 trechos.
- Ranking exibe preços capturados em 26–28/09/2026 — quase dois meses atrás.
- JSON-LD: home com 2 blocos (Organization + WebSite); página de review com 5 blocos e contagens `Person×2`, `Review×2`, `Rating×2`, `Product×1`, `Organization×1`, `BreadcrumbList×1`.
- REST público (`/wp-json/wp/v2/posts`) responde 200; mídia recente com ALT preenchido.

## 3. Comparativo direto

| Item | Tecnoblog | ConexoTech | Prioridade |
|---|---|---|---|
| Cadência | Várias notícias por dia | Última publicação em 13/11 | **Alta** |
| Data na home | “Hoje às 10:40” + autor | “2 SEMANAS ATRÁS” e sem autor nas notícias | **Alta** |
| Preço | Datado e próximo do dia | Capturado em 26–28/09 | **Alta** |
| Título da home | Marca + benefício | Corrigido, mas longo | Baixa |
| Navegação | Guias, Comparativos, Fichas Técnicas, Comunidade | Guias, Comparativos, Ranking — falta Fichas Técnicas e hub evergreen | Média |
| Reportagens próprias | Seção “Originais” | Review da Semana e notas documentais | Média |
| Conteúdo evergreen | Seção “Responde” | Guias existem, mas sem hub visível | Média |
| JSON-LD | 1 bloco na home | Review com Person/Review/Rating duplicados | Média |
| Publi editorial | Marcação explícita | Links de afiliado com disclose | Baixa |
| Engajamento | Contagem de comentários nos cards | Não visível na home | Baixa |

## 4. Em desuso ou incompleto (origem: `REGISTRO_UNICO_20261118.md`)

| Item | Situação registrada | Ação sugerida |
|---|---|---|
| `conexo-gate-agenda-nativa` 0.3.3 | Inativo; causa fatal se ativado | Manter desligado; não reativar sem auditoria |
| `conexo-native-seo (mu)` 0.5.1 | Inativo, duplicado | Manter desligado |
| Native SEO assinado | Bloqueado por `CONEXO_EDITORIAL_GATE_KEY` ausente | Decidir se vale a chave; Rank Math segue vigente |
| Dashboard GEO | Parado desde 04/10, scores 0 | Retomar com baixo custo ou arquivar |
| Ferramentas GEO/AEO | Pontuais, não integradas | Integrar só se houver uso real |
| Tokens Turso | Registro indica expiração em 20/11 | **Verificar renovação antes de qualquer escrita** |
| Capas suspeitas | `featured-N.jpg/webp` sem licença documentada; #9900 e #9906 sem capa | Auditar item a item; não apagar em lote |
| Preços antigos | Ranking com capturas de setembro | Atualizar com data nova, sem inventar valor |
| Rascunhos pendentes | Gate aguardando revisão/distinto do autor | Não publicar; manter fluxo supervisionado |

## 5. Melhorias práticas, em ordem de custo

**Fáceis (sem mexer no Gate):**

1. Mostrar autor e data absoluta nas notícias da home; trocar “2 SEMANAS ATRÁS” por data + “atualizado em”.
2. Atualizar os preços do ranking com captura recente — ou sinalizar claramente “preço de 28/09, consultar loja”.
3. Corrigir o JSON-LD do review para um único grafo com `@id`, eliminando Person/Review/Rating duplicados.
4. Verificar a validade dos tokens Turso e o estado do dashboard GEO.

**Médias (planejadas, com revisão):**

5. Criar hub “Fichas Técnicas” e hub “Responde/Guias rápidos”, inspirados na navegação do Tecnoblog — sem copiar texto ou estrutura de terceiros.
6. Separar **notícia curta** de **review pesado**: notícia com fonte oficial + uma independente e imagem do catálogo licenciado já conferida, mantendo Gate e aceite humano.
7. Reduzir o custo por artigo com briefing pronto e pacote de imagem pré-aprovado, para subir a cadência sem pular revisão.

**Difíceis (decisão do proprietário):**

8. Renovar chave de SEO nativo assinado ou confirmar Rank Math definitivamente.
9. Auditar capas históricas e substituir por imagens com licença documentada.
10. Retomar GEO/AEO com integração real e medição, ou arquivar a iniciativa.

## 6. O que não fazer

- Não publicar para “matchar” a cadência do Tecnoblog sem revisão e aceite da versão.
- Não inventar preço, data de captura, teste próprio ou experiência de uso.
- Não copiar títulos, texto ou estrutura do Tecnoblog — usar apenas como referência de critério.
- Não reativar plugin inativo que causa fatal.
- Não apagar mídia em lote nem trocar crédito para esconder origem.

## 8. Melhorias fáceis — preparação aplicada em 25/11/2026

| Item | Entregável | Situação |
|---|---|---|
| Autor/data absoluta | `docs/patches/conexotech-home-data-autor.patch` | Patch pronto; `php -l` sem erros. Aplicar exige deploy do tema |
| Preços datados | `tools/audit_price_dates.py` + inventário abaixo | Script somente leitura executado; 5 reviews com capturas de 57 a 104 dias |
| JSON-LD único | `docs/patches/conexotech-jsonld-grafo-unico.patch` | Patch pronto; `php -l` sem erros. Resultado esperado: Person×1, Product×1, Review×1, Rating×1 |
| Tokens Turso | — | Não há arquivo `turso*.token` neste checkout; o registro indica expiração em 20/11. Verificação pendente no ambiente que guarda os tokens |

Inventário produzido pelo script (somente leitura):

- 104 dias — captura 13/08/2026 — Samsung Galaxy A57 5G
- 69 dias — captura 17/09/2026 — Galaxy A37 5G
- 60 dias — captura 26/09/2026 — Galaxy S26 Ultra
- 59 dias — captura 27/09/2026 — iPhone 17e
- 57 dias — captura 29/09/2026 — TCL 50P7L

Nenhum preço foi alterado: trocar valor publicado exige captura nova e aprovação da versão.

## 9. Status

- Patches e script foram preparados localmente; **nada foi aplicado no site, no tema ativo ou no WordPress**.
- `php -l` passou nos dois trechos PHP propostos.
- `python tools/audit_price_dates.py` executado com sucesso (leitura pública).
- Nenhum artigo foi publicado, agendado ou aprovado.
- Tokens Turso seguem pendentes de verificação no ambiente que os guarda.
- Não houve commit.
