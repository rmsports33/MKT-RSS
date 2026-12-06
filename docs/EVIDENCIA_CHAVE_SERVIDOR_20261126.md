# EVIDÊNCIA — Chave de verificação no servidor (26/11/2026)

## O que foi feito

A chave `CONEXO_REVIEW_REGISTRY_KEY` foi provisionada no servidor WordPress
seguindo o mesmo padrão já usado para a chave do certificado:

| Item | Resultado |
|------|-----------|
| Arquivo | `wp-content/mu-plugins/conexo-review-registry-key.php` |
| Tamanho | 343 bytes |
| Sintaxe PHP | ✅ Válida |
| Readback (existência/tamanho) | ✅ Confirmado |
| Valor da chave | ❌ Nunca lido, impresso, enviado ao chat ou versionado |

O arquivo usa `define()` protegido por `if (!defined(...))` e `if (!defined('ABSPATH')) exit;`.

## Verificação de funcionamento

| Verificação | Resultado |
|-------------|-----------|
| Homepage | ✅ HTTP 200 |
| Rota registry anônima | ✅ HTTP 401 (protegida) |
| Site sem erro fatal | ✅ |

**Nota:** a rota anônima retorna 401 no `permission_callback`, antes da checagem da
chave. Portanto a disponibilidade da chave foi comprovada pela presença do arquivo
MU-plugin (carregado automaticamente pelo WordPress), não pela resposta HTTP.

## Limpeza pendente

Durante os testes de upload foram criados arquivos inofensivos:
- `teste_upload.txt` (raiz e `includes/`)
- `=true` (em `mu-plugins/`, nome gerado por erro de parsing)

Não foi possível removê-los (o MCP não tem operação de delete de arquivo individual).
Não contêm segredos e não afetam o Gate.

## Estado

- ✅ Passo 1 do tutorial concluído
- ⏸️ Passo 2 pendente: revisão humana no Gate
- ❌ Nenhuma publicação, escrita no WordPress/Turso, merge ou deploy
