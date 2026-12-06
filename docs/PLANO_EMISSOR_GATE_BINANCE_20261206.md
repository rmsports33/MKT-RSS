# Plano do emissor autorizado — rascunho Binance pelo Gate (issue #121)

**Data:** 06/12/2026 · **Estado:** PLANO PREPARADO, NADA EXECUTADO NO HOSTINGER

## 1. Objetivo

Fazer o pacote Binance existente (`version_sha256` `d2ccb99e2dbe0dbc999a4b8e1fdd49d089c9299c679f5cb6200edc5db6e00fd2`, `content_sha256` `1969799ce2c4a1b6ad629eec62c39095ac58418695bab2f3f53efefe57448b60`) virar **um rascunho privado** no WordPress, usando **exclusivamente** a rota canônica do Gate:

```
POST https://conexotech.com.br/wp-json/conexo/v1/editorial/write
```

## 2. O que já está provado (não precisa ser refeito)

| Item | Evidência |
|------|-----------|
| Rota canônica | `mkt_flow_p0/editorial_transport.py:417` |
| Contrato do envelope | `conexo-os/scripts/editorial_write.py` — `SCHEMA = "conexo-editorial-write/1"`, receipt em base64url + assinatura HMAC-SHA256 |
| Núcleo fixado por hash | `mkt_flow_p0/editorial_core.lock.json` — `scripts/editorial_write.py` = `823d97d5...` |
| Chave fora do repositório | `CONEXO_EDITORIAL_GATE_KEY` (nunca no pacote, nunca em log) |
| Separação de papéis | MKT-RSS produz/assina; Gate valida e grava; humano aprova |
| Persistentcia Turso | homologada (seed `new=true`, verify `duplicate/persisted=true`) |

## 3. O que falta (fora do alcance deste agente)

1. **Um emissor autorizado no Hostinger**, porque o conector disponível só expõe criação REST genérica (`wp/v2/posts`), que é **bypass do Gate**.
2. **Aprovação factual humana das 4 claims** ainda `PENDING`.
3. O pacote privado em `/home/u401421381/.local/share/conexo-os/handoffs/binance-revisao-48f1ea5be313` — não está neste checkout.

**Decisão arquitetural vigente (14/11):** **não reutilizar** os emissores existentes do plugin (`cxeg_broker_write`, `cxeg_seo_finalize`, `cxgna_publish_one`, `cxgna_schedule_one`, `cxgna_review_token`, `cxgna_signed_ids_token`). O inventário mostrou que `cxeg_decode` valida HMAC e `cxeg_write_locked` executa a escrita, mas não constou como emissor.

## 4. Especificação do emissor (para execução no Hostinger)

O emissor deve rodar no mesmo ambiente do núcleo confiável e seguir exatamente esta sequência:

### 4.1 Carregar e verificar o núcleo
- Confirmar que `scripts/editorial_write.py` e `scripts/validate_editorial_package.py` batem com os hashes de `editorial_core.lock.json`.
- Qualquer divergência → **parar** (`núcleo ausente/alterado`).

### 4.2 Validar o pacote imutável
- `schema_version` = `editorial-workflow/2`
- `stage` em `{review, presentation, ready}` (para `stage`, `review` é suficiente)
- `article_id`, `version_sha256`, `content_sha256` conferidos com os valores da issue
- `payload.wordpress`: `post_id = 0` (criação), `title`, `content`, `excerpt`, `slug`, `author_id > 0`, `featured_media = 9892`, `categories` com inteiros positivos (incluir categoria Notícias `10` se `article_format = noticia`)
- 3 links internos confirmados permanecem no corpo

### 4.3 Gerar o envelope com `prepare_write`
```python
prepare_write(
    package=pacote_binance,
    root=<raiz conexo-os>,
    intent="stage",
    actor_id=<ID autorizado>,
    key=<CONEXO_EDITORIAL_GATE_KEY>,   # 32+ bytes, fora do repo
    snapshot=None,                      # criação não aceita snapshot
    publication_reference=None,         # stage não exige ordem
)
```
Saída: `{"receipt": <base64url do claim>, "signature": <HMAC-SHA256 hex>}`.

O claim contém: `schema`, `site`, `actor_id`, `issued_at`, `expires_at` (300 s), `nonce` (32 hex), `intent`, `version_sha256`, `expected_sha256=null`, `publication_reference`, `post`.

### 4.4 Enviar uma única vez
- POST com `receipt` + `signature`, autenticação da conta de serviço MKT-RSS.
- Timeout ou incerteza → **não repetir o POST**; conservar o nonce e consultar a operação remota.

### 4.5 Readback obrigatório
- `GET /wp-json/conexo/v1/editorial/snapshot/{post_id}`
- Confirmar: `post_id` inteiro > 0, `status = draft`, `featured_media = 9892`, categoria, data, título, corpo e `version_sha256` iguais aos do envelope.
- Qualquer divergência → falha fechada, sem publicar e sem nova tentativa automática.

## 5. O que NÃO fazer

- ❌ Usar `wp/v2/posts` ou `wpcom_mcp_posts_create` (bypass)
- ❌ Reutilizar os emissores antigos do plugin
- ❌ Colocar a chave no repositório, no pacote, em log ou no chat
- ❌ Aprovar as 4 claims sem conferência humana
- ❌ Publicar, agendar ou alterar os posts **#9708** (iPhone) e **#9744** (Binance já publicado)
- ❌ Criar versão adicional do artigo em caso de falha

## 6. Critérios de conclusão da issue #121

| Critério | Valor esperado |
|----------|----------------|
| Rota usada | `/conexo/v1/editorial/write` (nenhuma outra) |
| `intent` | `stage` |
| Novo post | `ID` inteiro > 0, `status = draft` |
| Capa | `featured_media = 9892`, sem vínculo com outro post |
| Hash da versão | `d2ccb99e...` |
| Hash do texto | `1969799c...` |
| Claims | 4 aprovadas por humano, com evidência vinculada |
| Posts existentes | #9708 e #9744 intactos |
| Publicação | `publication_authorized = false`, `human_acceptance = PENDING` |

## 7. Papéis (regra que não muda)

- **MKT-RSS** = produtor oficial e único publicador do fluxo
- **Gate/plugin** = guardião da escrita; valida assinatura e grava o pacote
- **Humano** = aprova a versão

Nada neste plano transfere autoria ou redação para o plugin.
