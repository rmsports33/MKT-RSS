# Emissor autorizado do Gate — Hostinger (issue #121)

Este diretório contém o emissor que cria o **rascunho Binance** usando apenas a
rota canônica do Gate. Ele **não publica, não agenda e não repete POST**.

## Arquivos

| Arquivo | Finalidade |
|---------|-----------|
| `emissor_gate_binance.py` | Emissor autorizado (envia um único envelope assinado) |
| `README.md` | Estas instruções |

## Pré-condições (antes de rodar)

1. **Aprovação factual humana das 4 claims** do pacote Binance — está pendente na issue #121.
2. **Núcleo confiável** em `$HOME/conexo-os` com os 5 arquivos do `editorial_core.lock.json` íntegros.
3. **Chave HMAC** disponível apenas na variável de ambiente `CONEXO_EDITORIAL_GATE_KEY` (32+ bytes).
4. **Conta de serviço MKT-RSS** com `WP_USER` e `WP_APP_PASSWORD` no ambiente.
5. **actor_id** autorizado (não é a conta WordPress, é o ID do executor no Gate).
6. **Pacote privado** em `/home/u401421381/.local/share/conexo-os/handoffs/binance-revisao-48f1ea5be313`.

## Como executar

```bash
cd ~/MKT-RSS   # ou onde o repositório estiver no Hostinger
export CONEXO_EDITORIAL_GATE_KEY="..."   # nunca colar em chat, log ou arquivo
export WP_USER="..."
export WP_APP_PASSWORD="..."

# 1) Teste sem gravar (recomendado antes da execução real)
python ops/hostinger/emissor_gate_binance.py \
  --core-root "$HOME/conexo-os" \
  --pacote /home/u401421381/.local/share/conexo-os/handoffs/binance-revisao-48f1ea5be313 \
  --actor-id ID_AUTORIZADO \
  --dry-run

# 2) Execução real (um único POST)
python ops/hostinger/emissor_gate_binance.py \
  --core-root "$HOME/conexo-os" \
  --pacote /home/u401421381/.local/share/conexo-os/handoffs/binance-revisao-48f1ea5be313 \
  --actor-id ID_AUTORIZADO
```

## O que esperar na tela

```
OK: nucleo verificado (b485d910c80501d64c5f15ab45366a61832fae17)
OK: pacote imutavel validado (version_sha256 e midia 9892)
OK: envelope assinado (nonce <32 hex>, intent stage, expira em 300s)
{
  "status": "RASCUNHO_CRIADO_PELO_GATE",
  "post_id": 12345,
  "status_wp": "draft",
  "featured_media": 9892,
  "version_sha256": "d2ccb99e...",
  "nonce": "...",
  "publication_authorized": false,
  "revisao_factual": "PENDENTE"
}
```

## Falhas e retomada

- **Timeout ou incerteza:** o script **não repete o POST**. Guarde o `nonce` exibido.
- Para retomar, use `--nonce <nonce>`: o script consulta a operação antes de qualquer escrita.
- Qualquer divergência no readback (ID, status, mídia, slug) → **falha fechada**, sem publicar.

## Regras que o script aplica

- `intent="stage"` → rascunho privado; nunca `publish` nem `schedule`.
- `post_id=0` na criação; `featured_media=9892`; `snapshot=None`.
- Um único POST por nonce.
- Não altera os posts **#9708** (iPhone) nem **#9744** (Binance já publicado).
- Não reutiliza os emissores antigos do plugin.
- Chave nunca entra em pacote, log, GitHub ou chat.

## Teste sintético (sem risco)

```bash
python tools/gerar_fixture_emissor_teste.py
export CONEXO_EDITORIAL_GATE_KEY="<CHAVE_DE_TESTE_COM_32_BYTES>"
export WP_USER=teste WP_APP_PASSWORD=teste
python ops/hostinger/emissor_gate_binance.py \
  --core-root "$HOME/conexo-os" \
  --pacote tools/fixture_emissor_teste.json \
  --actor-id 4 --dry-run --fixture-teste
```

`--fixture-teste` **força** `--dry-run` e nunca permite POST.
