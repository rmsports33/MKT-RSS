# EVIDÊNCIA — APLICAÇÃO DOS PATCHES NO GATE V1 (26/11/2026)

**Autorização:** usuário autorizou o passo 1 (aplicar patches no plugin instalado).
**Restrições respeitadas:** sem merge, deploy, publicação, escrita no Turso, alteração do core RC10.4 ou MU-plugins.

## Arquivos aplicados (upload via TUS, readback conferido)

| Arquivo | Destino | Tamanho | Linhas | Readback |
|---------|---------|---------|--------|----------|
| `gate_v1_registry_route.php` | `includes/` | 9527 | 221 | ✅ |
| `gate_v1_layout_nativo.php` | `includes/` | 12059 | 294 | ✅ |
| `gate_v1_layout_nativo_template.php` | `includes/` | 9575 | 185 | ✅ |
| `gate_v1_layout_nativo.css` | `includes/` | 4080 | 51 | ✅ |
| `gate_v1_layout_nativo.js` | `includes/` | 9361 | 196 | ✅ |
| `conexo-editorial-gate.php` | raiz do plugin | 3878 | — | ✅ (linhas aditivas conferidas) |

## Bootstrap

Adicionadas 3 linhas aditivas em `cxeg_standard_boot()`:

```php
require_once __DIR__ . '/includes/gate_v1_layout_nativo.php';
require_once __DIR__ . '/includes/gate_v1_layout_nativo_template.php';
require_once __DIR__ . '/includes/gate_v1_registry_route.php';
```

Core RC10.4 e MU-plugins **não alterados**. Backup do bootstrap salvo localmente.

## Verificação de funcionamento (somente leitura)

| Verificação | Resultado |
|-------------|-----------|
| Homepage | HTTP 200 ✅ |
| Nova rota `registry/9906` anônima | HTTP 401 ✅ (protegida) |
| Nova rota `registry/9906` OPTIONS | HTTP 200 ✅ (registrada) |
| Nova rota `registry/9906` autenticada (conta de serviço) | HTTP 403 ✅ (permissão restrita — fail-closed) |
| Rota `quality/9906` anônima | HTTP 401 ✅ (inalterada) |

## Observação

O HTTP 403 na conta de serviço é o comportamento esperado: a rota exige
`cxeg_owner_current()` ou o executor `mkt_rss` configurado em
`cxeg_broker_authorized_actors`. A conta usada em `WP_USER` não possui esse papel.
Não foi feita tentativa de elevar permissão ou burlar a proteção.

## Estado

- ✅ Patches aplicados e verificados por readback
- ✅ Site sem erro fatal
- ✅ Rota registrada e protegida
- ⏸️ Pendente: parecer humano vigente e chave `CONEXO_REVIEW_REGISTRY_KEY` no servidor WordPress
- ❌ Nenhuma publicação, escrita no WordPress/Turso, merge ou deploy
