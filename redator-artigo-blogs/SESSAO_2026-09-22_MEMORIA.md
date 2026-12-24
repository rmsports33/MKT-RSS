# MEMÓRIA DE SESSÃO — 2026-09-22
# Projeto: redator-artigo-blogs (Redator de Artigo de Blogs / ConexoTech)
# Formato: Markdown estruturado para leitura por IA. Seja fiel a este arquivo ao reiniciar a conversa.

> **Decisão final (23/12/2026):** o autor humano do ConexoTech é **Reinaldo Mendes**.
> As menções a persona anterior neste registro histórico foram substituídas;
> qualquer persona diferente está revogada.

---

## 1. IDENTIFICAÇÃO DO PROJETO

| Campo | Valor |
|---|---|
| Nome | Redator de Artigo de Blogs |
| Pasta local | `C:\Users\LIVE2PC\Desktop\MY PROJECTS FLOW\redator-artigo-blogs` |
| Workspace raiz | `C:\Users\LIVE2PC\Desktop\MY PROJECTS FLOW` |
| Objetivo | SaaS/MVP interno que gera artigos comparativos e evergreen de eletrônicos (1000+ palavras, estilo Canaltech, SEO/AEO/GEO, AdSense-safe) com specs determinísticas, sem hallucination, publicados em `conexotech.com.br` |
| Princípio fundador | Pré-processador determinístico; LLM só redige. `FAIL > UNKNOWN > PASS`. Não-invenção: `UNKNOWN` nunca vira PASS (`MDA_AUTO_Controlador_Autonomo.md:240`) |
| Site de publicação | https://conexotech.com.br (Hostinger, WordPress, Rank Math, `wp-json` liberado) |
| Usuário | Leigo — sempre explicação simples/didática e tutorial passo a passo (gravado em memória) |
| Idioma | pt-BR |
| Data desta sessão | 2026-09-22 |

---

## 2. ENDEREÇOS DE BACKUP E REPOSITÓRIOS

### 2.1 GitHub (SITUAÇÃO RESOLVIDA em 2026-09-22)
| Endereço | Situação |
|---|---|
| `https://github.com/rmsports33/redator-artigo-blogs` | **URL escolhida pelo usuário** e aplicada como `origin`. Push OK (`b16891c..ac82ef1`). |
| `https://github.com/rmsports33/bot-redator-artigo.git` | Nome canônico no GitHub — o outro nome **redireciona** para este (repo renomeado). Mesmo repositório. |
| `https://github.com/rmsports33/MKT-RSS.git` | Remote antigo errado (outro projeto). Não usar neste repo. |

### 2.2 Backup local
| Endereço | Situação |
|---|---|
| `C:\Users\LIVE2PC\Desktop\MY PROJECTS FLOW\redator-artigo-blogs-BACKUP-2026-09-14-0955.zip` | ZIP local (0.05 MB). Sem `.env` (gitignored). |
| Comando | `Compress-Archive -Path "$proj\*" -DestinationPath $backup -Force` |

### 2.3 Ações de backup — FEITAS nesta sessão
- [x] Commitar arquivos untracked → `616a399` (fontes_pesquisa + ponte_redator).
- [x] Commitar memória da sessão → `ac82ef1`.
- [x] Remote corrigido para `redator-artigo-blogs` + `git push -u origin main` OK.
- [ ] Criar novo ZIP de backup atualizado (opcional).
- [ ] Guardar `.env` (senhas) em local SEPARADO do zip/repo.

### 2.4 Credenciais expostas em conversa (rotacionar/revogar)
- Groq `gsk_On7K...` — revogada.
- OpenRouter `sk-or-[REMOVIDA-EM-26-09-2026] (+ versão concatenada estranha em `.env` linha 5) — rotacionar.
- WordPress app password `b5LX G3wk EUdX LEzh CjaC A0BX` — expirada/revogada (401 `rest_not_logged_in`).
- Senha WP antiga wuaze `m%p9IJgaL@` — exposta; rotacionar.
- GitHub: `gh` NÃO logado; API `Unauthorized` (sem `GH_TOKEN`/`GITHUB_TOKEN`).

---

## 3. ÚLTIMAS ALTERAÇÕES (histórico git completo da sessão)

- Remote: `origin → https://github.com/rmsports33/redator-artigo-blogs.git` (canônico no GitHub: `bot-redator-artigo`; mesmos repo)
- Branch: `main`. **HEAD = `ac82ef1`, sincronizado com `origin/main` (push OK).**
- **UNTRACKED restante:** apenas artefatos locais se houver (`.env` ausente; cache gitignored).
- Testes: **53 passed** (`python -m pytest -q`, ~0.3s).

### 3.0 Commits NOVOS desta sessão (após análise)
```
ac82ef1 | docs: memoria de sessao 2026-09-22 (melhorias, pendencias, backup, automacoes)
616a399 | feat: fontes_pesquisa + ponte_redator (coletor fabricante + ponte)
```

### 3.1 Commits (mais recente → mais antigo)
```
b16891c | 2026-09-22 14:27 | E1: autor e persona Reinaldo Mendes no gerador
a766072 | 2026-09-22 10:11 | F4+F5: regra ampla nao-informado + normalizacao + regra 10 contagem
8877fd2 | 2026-09-21 23:15 | Fichas S24 e iPhone 15 com video PT aprovado
9687614 | 2026-09-21 23:09 | Coletor: busca livre, ordem por views, filtro PT
dfc8b5d | 2026-09-21 22:45 | Ficha A54 com video Canaltech + youtube_* fora da tabela
2a3c9e3 | 2026-09-21 22:40 | Coletor le .env global e stdout UTF-8 no Windows
01e5c5e | 2026-09-21 22:16 | Integra melhorias paralelas (gate specs, p0p1, ponte, timeout, datas) + datas_lancamento no payload
48b5df5 | 2026-09-21 21:30 | Coletor sugestao de review YouTube (Data API v3 + score + aprovacao humana)
da3a22d | 2026-09-21 21:18 | Video automatico da ficha (youtube_*), explicito vence, 3 testes
8ec829f | 2026-09-21 20:48 | Bloco review em vídeo (facade + VideoObject) e regra de citacao no prompt
b697216 | 2026-09-21 09:13 | Remove palavra TL;DR do prompt, usa Resumo
e06e4bd | 2026-09-20 22:04 | Expande LABEL_SPEC com especs comuns e nomenclatura PT-BR
1703a5c | 2026-09-20 21:55 | Resolve merge README.md com histórico remoto
6098818 | 2026-09-20 21:46 | Ajustes prompt e testes pendentes
6493896 | 2026-09-20 12:20 | Atualiza LABEL_SPEC + Galaxy S24 e iPhone 15 no curated_specs.json
97bb471 | 2026-09-16 15:54 | primeiro commit
d2798a7 | 2026-09-14 10:05 | Backup MVP completo: artigos + websearch + memo
```

### 3.2 Diff do commit mais recente (`b16891c` — E1)
Arquivos: `src/generator/prompt.py`, `src/generator/render.py`, `tests/test_render.py`
- Prompt: `"Você é o Redator, ..."` → `"Você é Reinaldo Mendes, redator de comparativos técnicos em PT-BR."`
- JSON-LD: `"author": {"@type":"Organization","name":"Redação ConexoTech"}` → `"author": {"@type":"Person","name":"Reinaldo Mendes"}`
- Testes: `test_titulo_usa_marca` agora exige `Reinaldo Mendes` e proíbe `Redação ConexoTech`; novo `test_persona_assina_daniel_trindade`.

### 3.3 Diff do commit `a766072` (F4+F5)
- Regra 1 do prompt alargada: proíbe **qualquer variante** de `não informado/informada/informados`.
- `render.py:_sanitizar_llm_html` — normalização: `não informad[oa]s?` → `não divulgado pela fabricante` (regex, IGNORECASE).
- Nova regra 10: proíbe palavras de contagem de câmera (`única`, `dupla`, `tripla`, `quádrupla`) sem dado na ficha.
- Testes: `test_normaliza_qualquer_nao_informado`, `test_prompt_regra_10_contagem_camera`.

---

## 4. MELHORIAS IMPLEMENTADAS (completo)

### 4.1 Geração e honestidade (anti-hallucination)
- Só entra texto o que está em `specs_PASS`; ausente → omitir ou `não divulgado pela fabricante`.
- Proibição ampla de variantes de "não informado" (prompt) + normalização regex no sanitizer (render.py:68).
- Auto-correção de hallucination (`_detectar_hallucination`): números checados contra specs (`suspeitas_hallucination`).
- Remoção de alusão a teste de bancada: `ALUSOES_TESTE` regex + regra 2 no prompt ("você não testou nada").
- Regra 10: contagem de câmera/lente sem dado na ficha proibida.
- Citação `[fonte: X]` só de fonte da entrada; sanitização remove placeholders `[...]` que não sejam `[fonte:`.
- Placeholders em prosa removidos (`PROSE_PLACEHOLDERS`: "tabela será inserida", "conforme tabela abaixo", etc.).
- FIX: placeholder `[TABELA INSERIDA]` substituído pela tabela real; H2 proporcional à qtd. de fatos.
- Regras: preço com data de captura obrigatória; sem data → omite. `inches` proibido (usar `pol`). TL;DR → "Resumo". Nada de "líder/melhor/imbatível/revolucionário" sem fonte.

### 4.2 Estrutura do artigo
- Seções: Resumo, Intro, seções por critério, Prós e Contras, Preço, Veredito, FAQ, Ficha Técnica.
- JSON-LD Article com author=Person "Reinaldo Mendes", publisher, image, datePublished/Modified.
- Galeria de fotos com crédito clicável; `og:image` coletada e validada (HEAD/GET, rejeita genéricas).
- ≥3 links internos "Leia também" no final (`_gerar_leia_tambem`) — regra gravada na memória do projeto.
- Gráfico de preço (Chart.js), slots AdSense, meta description, título `| ConexoTech`.
- Bloco review em vídeo: facade + schema `VideoObject` + regra no prompt (não escrever seção do vídeo; citar canal 1x no veredito).
- `datas_lancamento` vai ao payload/JSON-LD mas NUNCA vaza na tabela.
- `youtube_*` fora da tabela (não vira linha de ficha).

### 4.3 Cadeia LLM (gratuita)
- Groq REMOVIDO a pedido do usuário.
- Cadeia atual: `OpenRouter google/gemini-flash-1.5:free` (429 intermitente) → `Groq (free, se chave)` → `Ollama local` (grátis, ilimitado).
- `.env` da sessão anterior: `OPENAI_MODEL=qwen2.5:7b`, `OLLAMA_MODEL=qwen2.5:7b` (atualmente **`.env` AUSENTE** — ver §6).
- Timeout LLM explícito: `LLM_TIMEOUT_S = 120` (evita travar cron).
- `evergreen.py` lê `.env` da pasta do pacote E da raiz (fallback global).
- Ollama precisa restart manual: `"C:\Users\LIVE2PC\AppData\Local\Programs\Ollama\ollama.exe" serve`.

### 4.4 Coletas / collectors
- `curated_specs.json` (fichas manuais do fabricante — fonte primária).
- `websearch_specs.py`: DuckDuckGo + Trafilatura + Jina; extração LLM via Ollama; cache `search_cache.json`.
- `sugerir_video.py`: YouTube Data API v3 — busca → detalhes → score → ranking; **aprovação humana obrigatória**; heurística PT (`PT_RE`), anti-clickbait (`CLICKBAIT_RE`), duração ISO8601; lê `.env` global; stdout UTF-8 no Windows; busca livre, ordem por views, filtro PT.
- `fontes_pesquisa.py` (UNTRACKED): só domínios de fabricante; varejo/marketplace BLOQUEADO (ToS); stdlib only; cache `fontes_cache.json`; nível `B-pendente` (humano confirma).
- `ponte_redator.py` (UNTRACKED): adapta `pesquisar()` → contrato `fetcher(modelo, categoria)` do redator; nunca inventa (specs vazias → redator escreve regra).
- `price_history`: **ainda sintético** (`random.uniform`) — ML API `search` retorna 403.
- `og:image`: coletor de imagem do fabricante; 9/12 modelos ok; **pendentes: Galaxy S23, Redmi Note 13, Motorola Edge 40**.

### 4.5 Autoria / E-E-A-T
- Persona única: **Reinaldo Mendes** (prompt + JSON-LD Person).
- (Sessões anteriores sugeriam "Reinaldo" — decisão vigente é Reinaldo Mendes; confirmar com usuário se trocar.)

### 4.6 Automação do site e dos artigos
- Publicação via WordPress REST API (`wp-json`), app password (Bearer).
- **`--publish` BLOQUEADO**: app password revogada → 401 `rest_not_logged_in`. Usuário publica colando manual.
- Artigos publicados/live:
  - **ID 26** — Galaxy S24 vs iPhone 15 (1661p, PASS 20/20)
  - **ID 9009** — A54 vs Redmi Note 13 (1661p, PASS 20/20)
  - **ID 9010** — S24 Ultra vs 15 Pro (rascunho, pronto p/ afiliados)
  - **Evergreen** — "Como escolher celular 5G até R$2000" (982p, 1 H1, 6 H2, PASS) — aguarda categoria `Guias` no WP
- Saídas em `output/`:
  - `post26_video_2026-09-22.html`, `post9009_video_2026-09-22.html` (mais recentes, 21/09 22–23h)
  - `post26_final_2026-09-21.html`, `post9009_final_2026-09-21.html`
  - `demo_video_2026-09-21.html`, `demo_s24_vs_iphone15.html`, `demo_a54_vs_redmi.html`
  - `comparativo-a54-vs-redmi-2026-09-12.html` + `.json`
- Rodapé do tema WP ainda contém **"Testado em bancada"/"COMPRADO NO VAREJO • MEDIDO • PUBLICADO"** — usuário deve apagar manualmente no WP.
- Artigos ID 26/9009 no site ainda têm erros antigos (frase quebrada `— não informado`, "Em testes") — precisam ser **regenerados/limpos**.

---

## 5. ARQUIVOS DO PROJETO (estado atual)

### 5.1 Existentes e versionados
```
redator-artigo-blogs/
├── README.md                 (reconstruído 12/09/2026 pós-incidente de disco)
├── .gitignore
├── .env.example              (OpenRouter/Groq/Ollama)
├── requirements.txt          (openai, python-dotenv, requests, pytest)
├── data/
│   ├── curated_specs.json    (4 modelos — ERA 12; reduziu pós-restore; 2292 bytes, 21/09)
│   ├── search_cache.json     (gitignored)
│   ├── README.md
│   └── .gitkeep
├── output/                   (HTMLs de artigos/demos)
├── src/
│   ├── __init__.py
│   ├── evergreen.py          (LLM fallback + gerador de guias)
│   ├── collectors/
│   │   ├── __init__.py
│   │   ├── websearch_specs.py
│   │   ├── sugerir_video.py
│   │   ├── fontes_pesquisa.py   ← UNTRACKED
│   │   └── ponte_redator.py     ← UNTRACKED
│   └── generator/
│       ├── __init__.py
│       ├── prompt.py         (persona Reinaldo Mendes, regras 1–10)
│       └── render.py         (sanitiza, anti-teste, hallucination, tabela, galeria, leia também, JSON-LD)
└── tests/                    (53 testes verdes)
    ├── test_render.py
    ├── test_evergreen.py
    ├── test_sugerir_video.py
    └── test_websearch_specs.py
```

### 5.2 Arquivos AUSENTES (perdidos no incidente / nunca recriados)
| Arquivo | Status | Impacto |
|---|---|---|
| `.env` | **AUSENTE** | Geração real bloqueada sem chaves/Ollama configurado |
| `data/redator.db` | **AUSENTE** (gitignored) | Histórico/rascunhos/prices perdidos |
| `data/memoria_projeto.json` | **AUSENTE** | Memória do projeto (regras, ≥3 links, prefs) — tentativa de editar falhou |
| `RESTAURACAO_2026-09-12.md` | **AUSENTE** (referenciado no README) | Doc de restauração sumiu |
| `docs/specs/2026-08-30-redator-artigo-blogs-design.md` | Não visto no glob | Spec de design |
| `docs/plans/...plan.md` | Não visto | Plano |
| `docs/AUDITORIA_2026-09-05.md` | Não visto | Auditoria |
| `docs/MANUAL_WORDPRESS_FREE.md` | Não visto | Manual WP free |
| `src/main.py`, `src/validator.py`, `src/db.py`, `src/collectors/{ml_api,fabricante,reviews,price_history}.py` | Não vistos no glob atual | Pipeline CLI antigo pode ter sido removido/reestruturado |

> **Hipótese:** README diz "Reconstruído em 12/09/2026 após incidente de disco" — o rebuild não restaurou docs/, .env, db nem todos os collectors originais. Verificar antes de assumir que existem.

### 5.3 `curated_specs.json` (4 modelos, chave = `modelo` não `nome`)
Chaves por item: `categoria`, `fonte`, `modelo`, `specs`, `data_lancamento`.
- Ex.: Galaxy A54 — fonte `fabricante Samsung (samsung.com/br + news.samsung.com/br)`; specs: `armazenamento.gb`, `bateria.mah`, `camera.traseira.mp`, `certificacao`, `chipset.modelo`, `expansao`, `peso.g`, `ram.gb`, `so`, `tela.hz`, `tela.polegadas`, `tela.resolucao`, `tela.tipo`, `youtube_id`, `youtube_titulo`, `youtube_canal`…
- `youtube_*` aprovados: A54 (Canaltech), S24, iPhone 15 (vídeo PT).
- **Queda de 12 → 4 modelos** precisa ser investigada/restaurada.

---

## 6. AUDITORIAS E RELATÓRIOS

| Artefato | Caminho esperado | Status atual |
|---|---|---|
| Auditoria geral | `docs/AUDITORIA_2026-09-05.md` | Não encontrado no glob (possivelmente perdido) |
| Benchmark/competidores | mesma auditoria (eesel, HIX, SEOmatic, ComparaPreços, SetupBarato) | Citado em sessão anterior; arquivo não localizado |
| Spec de design | `docs/specs/2026-08-30-redator-artigo-blogs-design.md` | Não localizado |
| Plano | `docs/plans/*plan.md` | Não localizado |
| Manual WP free | `docs/MANUAL_WORDPRESS_FREE.md` | Não localizado |
| Restauração disco | `RESTAURACAO_2026-09-12.md` (raiz) | **AUSENTE** (README aponta para ele) |
| Relatório desta análise | Esta sessão (commits, status, gaps) | Registrado em §3–§7 deste arquivo |

### 6.1 Diagnóstico estrutural (da análise da sessão — ainda válido)
1. **Pergunta inteligente:** "O que diferencia nossos artigos de 1000 comparativos idênticos que o Google já ignora?" Tudo respondia "como gerar mais rápido"; nada respondia "por que alguém escolheria o ConexoTech".
2. **Erro A — funil raso:** produto é o funil de dados, não o texto. `reviews.py` devolvia `[]`; `price_history` sintético. Artigo raso porque entrada é ficha técnica, não experiência.
3. **Erro B — sem E-E-A-T/AdSense:** autor era e-mail; rodapé mentia "testado em bancada"; zero foto própria, zero dado medido. *(Parte endereçada: persona Reinaldo Mendes; pendentes: foto, dado medido, limpar rodapé.)*
4. **Erro C — sem demandagem:** `keyword_research.py` nunca rodou; gerávamos no escuro.
5. **Estrutura vs voz:** funil exige 1000 palavras com ~15 fatos → pressão para invenção.

---

## 7. FERRAMENTAS UTILIZADAS (catálogo da sessão)

### 7.1 Runtime / código
| Ferramenta | Uso |
|---|---|
| Python 3.14 (`pythoncore-3.14-64`) | Runtime |
| pytest | 53 testes |
| openai SDK | Cliente OpenAI-compatible (OpenRouter/Groq/Ollama) |
| python-dotenv | `.env` (projeto + global `MY PROJECTS FLOW/.env`) |
| requests | HTTP |
| Trafilatura / Jina / DuckDuckGo | Extração web (websearch) |
| stdlib `urllib` | Coletor fontes/vídeo sem dependência |

### 7.2 LLM / mídia
| Ferramenta | Status |
|---|---|
| OpenRouter `google/gemini-flash-1.5:free` | 1ª opção (429 intermitente) |
| Groq `llama-3.3-70b-versatile` | 2ª opção (chave do .env raiz como fallback) |
| Ollama `qwen2.5:7b` / `llama3.1:8b` | Local, ilimitado; precisa `ollama serve` manual |
| Groq (sessão antiga) | **REMOVIDO a pedido** |
| YouTube Data API v3 | `search.list` + `videos.list`; cota grátis 10.000/dia; `YOUTUBE_API_KEY` só em sessão |

### 7.3 Publicação / infra
| Ferramenta | Status |
|---|---|
| WordPress REST API | `conexotech.com.br/wp-json` |
| App Password WP | **REVOGADA (401)** — publish manual |
| Rank Math | SEO no WP |
| Hostinger | Hospedagem |

### 7.4 Versionamento / backup / shell
| Ferramenta | Status |
|---|---|
| git | main sincronizado em `b16891c` |
| GitHub | `gh` NÃO logado; API sem token → Unauthorized |
| `Compress-Archive` (PowerShell) | ZIP local de backup |
| PowerShell 5.1 | Shell do ambiente (atenção: só comandos, não texto corrido) |

### 7.5 Bloqueios de ferramenta
- ML API `search` → **403** (price_history real impossível por ora).
- `websearch` fora do `curated` → Trafilatura <500 chars / PASS 0 (modelos novos exigem entrar no curated).
- GitHub auth indisponível no ambiente.

---

## 8. PENDÊNCIAS (checklist para a próxima conversa)

### 8.1 Imediato (backup/infra)
- [x] Commitar `fontes_pesquisa.py` + `ponte_redator.py` → `616a399`.
- [x] Resolver divergência de remote e push → `origin = redator-artigo-blogs`, push `b16891c..ac82ef1` OK.
- [ ] Recriar `.env` a partir de `.env.example` (chaves novas — as antigas vazaram).
- [ ] Investigar por que `curated_specs.json` caiu de 12 → 4 modelos; restaurar os 8 faltantes.
- [ ] Recriar/achar `data/memoria_projeto.json` e `RESTAURACAO_2026-09-12.md`.
- [ ] Verificar se `docs/` (auditoria/spec/plan/manual WP) existe ou foi perdido.

### 8.2 Publicação / site
- [ ] Regenerar/limpar **ID 26** e **ID 9009** (frase quebrada, "Em testes", placeholder).
- [ ] Usuário: apagar rodapé "Testado em bancada" no WP (passo a passo já dado).
- [ ] Criar categoria **Guias** no WP e publicar evergreen 5G.
- [ ] Nova app password WP → religar `--publish`.
- [ ] Publicar rascunho ID 9010 (S24 Ultra vs 15 Pro).

### 8.3 Fase Produto (aguardando aprovação — E-E-A-T real)
- [ ] Estrutura `notas_de_bancada`: 5 balas de teste real por aparelho → fato `PASS [fonte: teste próprio]`.
- [ ] Schema `celular.json` + `curated_specs.json` + prompt aceitar `[fonte: teste próprio]`.
- [ ] 1 foto real do autor; autor com nome (decidido: Reinaldo Mendes — confirmar).
- [ ] Remover mito "testado em bancada" do rodapé (manual WP).

### 8.4 Fase Eficiência
- [ ] Cron `price_history --daily` real (hoje sintético; ML 403 impede).
- [ ] Integrar `keyword_research.py` ao pipeline (demandagem).
- [ ] Fotos `og:image` pendentes: S23, Redmi Note 13, Edge 40.
- [ ] Aprovar 1 vídeo por ficha restante via `sugerir_video.py` (precisa `YOUTUBE_API_KEY`).

### 8.5 Fase Maturação (decisão, não código)
- [ ] Escolher 1 nicho e dominar: profundidade > volume (ex.: 3 celulares com bancada real vs 12 rasos).

### 8.6 Regra permanente (AGENTS.md)
- [ ] Toda sessão: pesquisar na internet ferramentas online similares com funções que o projeto ainda não tem; registrar descobertas e avaliar incorporação.

---

## 9. PRÓXIMOS PASSOS RECOMENDADOS (ordem sugerida)

1. **Fechar backup:** ~~commitar untracked~~ ~~reconciliar remote~~ ~~push~~ → (opcional) novo ZIP.
2. **Recriar `.env`** (chaves novas) + subir Ollama → destravar geração.
3. **Restaurar curated (12 modelos)** e `memoria_projeto.json`.
4. **Regenerar ID 26/9009** com todas as correções e reapublicar no WP.
5. **E2 manual:** rodapé WP + categoria Guias + evergreen + nova app password.
6. **Fase Produto** (notas_de_bancada) quando usuário aprovar — é o que dá voz/diferencial real.
7. Demandagem (`keyword_research`) antes do próximo lote de artigos.

---

## 10. COMANDOS ÚTEIS (copiar e colar; terminal só aceita comandos, não texto explicativo)

```powershell
# Status
cd "C:\Users\LIVE2PC\Desktop\MY PROJECTS FLOW\redator-artigo-blogs"
git status -sb
git remote -v

# Commitar pendências
git add src/collectors/fontes_pesquisa.py src/collectors/ponte_redator.py
git commit -m "feat: fontes_pesquisa + ponte_redator (coletor fabricante + ponte)"

# Corrigir remote (escolher URL final)
git remote set-url origin https://github.com/rmsports33/redator-artigo-blogs.git
git push -u origin main

# Testes
python -m pytest -q

# Ollama
& "C:\Users\LIVE2PC\AppData\Local\Programs\Ollama\ollama.exe" serve

# Backup ZIP
$proj = "C:\Users\LIVE2PC\Desktop\MY PROJECTS FLOW\redator-artigo-blogs"
Compress-Archive -Path "$proj\*" -DestinationPath "$proj-BACKUP-$(Get-Date -Format 'yyyy-MM-dd-HHmm').zip" -Force
```

---

## 11. MEMÓRIA PERSISTENTE

- Arquivo global de memória da ferramenta: `C:\Users\LIVE2PC\.local\share\opencode\memory\MEMORY.md` (criado nesta sessão; contém URL do repo pedida + regra permanente + preferências do usuário).
- Este arquivo (sessão): `C:\Users\LIVE2PC\Desktop\MY PROJECTS FLOW\redator-artigo-blogs\SESSAO_2026-09-22_MEMORIA.md`
- Ao iniciar a NOVA conversa: ler este arquivo + `MEMORY.md` + `README.md` + `git log --oneline -15` + `git status` antes de qualquer ação.

---

**FIM DA SESSÃO 2026-09-22 — usar este documento como contexto inicial da próxima conversa.**
