# Tutorial: Pipeline MKT-RSS — RSS → Rascunho WordPress

Este tutorial ensina, passo a passo, como usar o `pipeline_rss.py` depois da correção do bloqueio `gate_factual_pos_ia_nao_integrado`.

---

## O que mudou

Antes: sem credenciais do WordPress, o pipeline travava com
`gate_factual_pos_ia_nao_integrado` e não havia para onde enviar o artigo.

Depois: quando as credenciais do WordPress estão configuradas, o artigo segue
automaticamente como **rascunho (draft)** para revisão humana supervisionada.
O rascunho pode ser editado, receber imagem, links internos e aprovação factual
antes de qualquer publicação.

> **Importante:** rascunho não é publicação. O artigo nunca é publicado
> automaticamente. Publicar exige certificação factual integrada, revisão
> substantiva, aprovação da versão e aceitação explícita do proprietário.

---

## Pré-requisitos

1. Python 3.13+ instalado.
2. Repositório MKT-RSS clonado em `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS`.
3. Uma conta de editor no WordPress do ConexoTech com senha de aplicativo
   (Application Password).
4. Arquivo `.env` na raiz do projeto (veja abaixo).

---

## Passo 1: Configurar as credenciais

Crie ou edite o arquivo `.env` na raiz do projeto:

```ini
WP_URL=https://conexotech.com.br
WP_USER=seu_usuario_editor
WP_APP_PASSWORD=sua_senha_de_aplicativo_wp
GROQ_API_KEY=gsk_sua_chave_groq
GROQ_MODEL=openai/gpt-oss-120b
CONEXO_ACTOR_ID=4
```

> O `WP_APP_PASSWORD` não é a senha de login normal do WordPress. É uma
> "senha de aplicativo" gerada no painel do WordPress (Usuário → Seu perfil →
> Senhas de Aplicativo).

---

## Fallback de IA (OpenCode + NVIDIA) — o site não para por falta de quota

Quando a cota da Groq esgota (limite diário TPD de 200k tokens no plano
gratuito) ou o serviço fica instável, o pipeline pode usar automaticamente o
OpenCode server local como provedor de reserva, via NVIDIA:

```ini
CONEXO_OPENCODE_FALLBACK=1
# opcional: modelo preferido (a cascata tenta o proximo se faltar)
# OPENCODE_FALLBACK_MODEL=nvidia/nvidia/nemotron-3.5-super-vl-120b-a12b
```

Como funciona (tudo fail-closed, nunca vira PASS automático):

1. Groq direto primeiro (modelo preferido + retentativa com backoff).
2. 429/provider_error persistente → **fallback OpenCode** (server local
   `127.0.0.1:28894` autenticado pelo CLI `opencode api`).
3. Cascata de modelos: `nemotron-3.5-super` → `glm-5.3-flash` →
   `nemotron-3.5-lightning` → `deepseek-v4.1-flash` → `minimax-m3.1-flash` →
   `qwen3.8-27b`. Modelos ausentes no catálogo (`ModelNotFoundError`) avançam
   automaticamente.
4. Excerpts da revisão que vierem parafraseados são **resgatados** para o
   trecho literal real do artigo (auditável); sem correspondência, rejeitados.
5. O DIAGNÓSTICO é sanitizado: `Revisão rejeitada: criterion:excerpt-nao-literal`.

Diagnóstico detalhado (apenas para investigação local):

```ini
CONEXO_DEBUG_FALLBACK=1
```

Requisitos: OpenCode instalado (`opencode --version`) e o serviço ativo
(`opencode service status`), com provedor NVIDIA autenticado (`/connect`).

---

## Passo 2: Rodar o pipeline (modo rascunho)

No terminal (PowerShell), na raiz do projeto:

```powershell
# Carrega as variáveis de ambiente para esta sessão
$env:WP_URL="https://conexotech.com.br"
$env:WP_USER="seu_usuario_editor"
$env:WP_APP_PASSWORD="sua_senha_de_aplicativo_wp"

# Executa o pipeline (limite de 2 artigos, fonte tecnoblog)
python pipeline_rss.py --limit 2 --fonte tecnoblog
```

### O que o pipeline faz

1. Coleta itens do RSS da fonte informada.
2. Filtra por tema (whitelist tech) e qualidade do texto extraído.
3. Planeja o briefing editorial com o provedor autorizado.
4. Reescreve a matéria (máximo 2 tentativas).
5. Adiciona atribuição à fonte original.
6. Executa auditorias pós-IA (factual, evidências, lastro, cobertura).
7. Gera o HTML final.
8. Cria um **rascunho** no WordPress (`status=draft`).
9. Retorna o `post_id` do rascunho para você revisar.

### Exemplo de saída esperada

```
[INFO] 2026-12-04 10:00:00 gate_publicacao não está ativo; seguindo sem gate de valor.
[INFO] 2026-12-04 10:00:01 Extraído: Título da matéria (342 palavras)
[INFO] 2026-12-04 10:00:05 Reescrita concluída (tentativa 1/2)
[INFO] 2026-12-04 10:00:08 Auditorias pós-IA: SEM_ALERTAS
[INFO] 2026-12-04 10:00:09 Rascunho criado no WordPress: post_id=9769, status=draft
[INFO] 2026-12-04 10:00:09 URL do rascunho: https://conexotech.com.br/wp-admin/post.php?post=9769&action=edit
```

---

## Passo 3: Revisar o rascunho no WordPress

1. Acesse `https://conexotech.com.br/wp-admin`.
2. Vá em **Posts → Todos os posts** e filtre por **Rascunhos**.
3. Abra o artigo recém-criado.
4. Revise:
   - Título e SEO
   - Conteúdo e formatação
   - Imagem destacada (dirigida por direitos verificados)
   - Links internos (somente quando acrescentam contexto real)
   - Fontes e atribuições
5. Salve como rascunho novamente após edições.

> O rascunho fica disponível para edição por quanto tempo for necessário.
> Não há prazo para publicar.

---

## Passo 4: Publicar (após aprovação)

Publicar é uma **decisão humana separada** da geração. Somente publique quando:

- [ ] Fatos verificados com fontes rastreáveis
- [ ] Imagem com direitos confirmados
- [ ] Revisão editorial humana feita
- [ ] Aprovação explícita do proprietário vinculada à versão
- [ ] Gate Editorial assinado (quando ativo)

Para publicar, edite o rascunho no WordPress e mude o status de **Rascunho** para
**Publicar** (ou **Agendar**) manualmente no painel administrativo.

> O pipeline Python **não** publica automaticamente. Nunca.

---

## Comandos úteis

| Comando | O que faz |
|---------|-----------|
| `python pipeline_rss.py --limit 1` | Processa 1 artigo da fonte padrão |
| `python pipeline_rss.py --limit 5 --fonte tecnoblog` | Processa 5 artigos da fonte tecnoblog |
| `python pipeline_rss.py --dry-run` | Testa sem escrever nada (apenas valida extração) |
| `python -m pytest tests/test_m052b_no_wp_publish.py -v` | Testa que o bloqueio de segurança está intacto |

---

## Solução de problemas

### "gate_factual_pos_ia_nao_integrado" continua aparecendo

Verifique se as variáveis de ambiente estão realmente carregadas:

```powershell
Get-ChildItem Env: | Where-Object { $_.Name -like "WP_*" }
```

Se não aparecer `WP_URL`, `WP_USER` e `WP_APP_PASSWORD`, defina-as novamente
na sessão atual ou crie o arquivo `.env`.

### "handoff_editorial_ausente" ou "handoff_editorial_invalido"

O briefing editorial não foi gerado corretamente. Verifique se o provedor de
briefing (`plan_brief_with_provider`) está funcionando e se o gênero do item
é válido.

### WordPress retorna erro de autenticação

Verifique se `WP_APP_PASSWORD` é uma senha de aplicativo do WordPress, não a
senha de login do painel administrativo.

---

## Regras de ouro (nunca esquecer)

| Regra | Significado |
|-------|-------------|
| Rascunho ≠ Publicação | O pipeline cria rascunhos, nunca publica automaticamente |
| Não contornar o bloqueio | Sem credenciais WP, o artigo fica retido propositalmente |
| Aprovação humana obrigatória | Publicar exige revisão factual e aceitação do proprietário |
| Não usar GitHub Actions para publicar | Publicação é ação humana, não automatizada |
| Imagem com direitos | Nunca use imagem extraída do RSS sem verificar direitos |

---

## Fluxo completo resumido

```
RSS → Filtro → Extração → Briefing → Reescrita IA →
Auditorias pós-IA → HTML → Rascunho WordPress (draft) →
Revisão humana → Imagem/Links → Aprovação factual →
Aceitação do proprietário → Publicar (manual no WP)
```

---

*Tutorial gerado em 04/12/2026. Mantenha este documento atualizado conforme o
pipeline evoluir.*