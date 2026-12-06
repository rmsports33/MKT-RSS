# EVIDÊNCIA — PROVISIONAMENTO SEGURO E LEITURA REAL (26/11/2026)

**Escopo:** somente leitura autenticada. Nenhum POST, escrita, publicação, upload ou deploy.

---

## 1. Provisionamento da chave separada

| Verificação | Resultado |
|-------------|-----------|
| `CONEXO_REVIEW_REGISTRY_KEY` provisionada no `.env` local | ✅ Sim |
| Valor exposto em log/chat/arquivo versionado | ❌ Não |
| `certificate_key_available` | ✅ `True` |
| `registry_key_available` | ✅ `True` |
| `keys_are_distinct` | ✅ `True` |
| `safe_for_publication` (chaves) | ✅ `True` |

**Nota:** `safe_for_publication=True` aqui refere-se **apenas ao provisionamento das chaves**, não à autorização de publicação.

## 2. Leitura real do registro (GET autenticado)

Endpoint: `GET /wp-json/conexo/v1/editorial/quality/{id}`

| Post | HTTP | `valid_for_current_version` | `report` |
|------|------|-----------------------------|----------|
| #9906 | 200 | `False` | ausente |
| #9900 | 200 | `False` | ausente |

## 3. Bloqueio real identificado

O formato retornado pelo Gate V1 é:

```
{ "post_id", "report", "valid_for_current_version" }
```

O adaptador `registry_adapter_real.py` exige um envelope assinado:

```
{ "record": {...}, "signature": "<HMAC-SHA256 com CONEXO_REVIEW_REGISTRY_KEY>" }
```

**O Gate V1 RC10.4 não produz esse envelope.** Portanto:

| Verificação | Status |
|-------------|--------|
| Assinatura HMAC do registro | ⏸️ PENDENTE — registro assinado inexistente |
| Identidade do artigo no registro | ⏸️ PENDENTE — sem registro |
| Estado da aprovação no registro | ⏸️ PENDENTE — `valid_for_current_version=False` |
| Correspondência com certificado | ⏸️ PENDENTE — sem certificado real emitido |

## 4. Conclusão

- ✅ Chaves separadas provisionadas e confirmadas sem exposição de valores.
- ✅ Leitura autenticada real executada (HTTP 200).
- ❌ **A guarda ainda não pode ser comprovada com dados reais**: não existe registro assinado com a chave separada no Gate V1 instalado.
- ❌ Nenhum artigo tem parecer humano vigente (`valid_for_current_version=False`).

**A publicação real continua bloqueada por decisão editorial, não apenas por configuração.**

## 5. O que NÃO foi feito

- Nenhum POST, escrita no WordPress ou Turso.
- Nenhuma publicação.
- Nenhum upload, deploy ou alteração no plugin instalado.
- Nenhum valor de credencial/chave impresso ou transmitido.
