# Guarda de escrita para um futuro MCP do WordPress (OpenCode)

Data: 16/12/2026
Arquivo: `opencode.json` (raiz do projeto)

## O que faz

Usa `policies` (`tool.use`) do OpenCode V2 para dar **hard-deny** em ferramentas
de escrita de servidores MCP cujo nome remeta a WordPress, caso algum seja
conectado no futuro:

- servidores com nome contendo `wordpress` em qualquer caixa
  (`wordpress`, `WordPress`, `mcp-wordpress`, ...);
- servidores chamados `wp`/`WP`.

O nome da ação de uma ferramenta MCP é `<servidor>_<tool>`, com caracteres fora
de `[A-Za-z0-9_-]` trocados por `_` (ex.: `wordpress_create_post`,
`mcp_wordpress_update_post`, `wp_upload_media`).

Verbos bloqueados: `create`, `update`, `edit`, `publish`, `delete`, `remove`,
`upload`, `save`, `insert`, `modify`, `apply`, `set_*`.
Leituras (`get`, `list`, `search`, `find`) continuam permitidas.

## Por que `policies` e não `permissions`

- Policies `tool.use` são avaliadas **depois** de todas as regras de permissão,
  aprovações salvas e do `* allow` global, e não promptam: qualquer tentativa
  falha com `Blocked by configuration policy`.
- Permissões são um array ordenado em que "última regra que casa vence"; a
  mesclagem entre config global e de projeto é mais difícil de prever. A policy
  não depende dessa ordem para negar.

Precedência de policies: config de projeto perde para a global, mas a global
atual não define policies; se um dia definir, a global prevalece.

## O que NÃO cobre

- Escrita no WordPress via `shell` (`curl`, `wp-cli`, scripts Python): isso
  continua sob o Gate (`editorial_publish_gate.py`) e sob a auditoria do plugin
  `conexo-audit`.
- Servidores MCP com nome que não contenha `wordpress` nem seja `wp`/`WP`
  (ex.: `site` ou `blog`): nesse caso é preciso ajustar o padrão da policy para
  o nome real do servidor.

## Verificação

```sh
opencode debug config
```

A saída deve conter as 24 statements em `policies` no documento do
`opencode.json` do projeto, sem avisos de validação no log do servidor
(`~/.local/share/opencode/log/opencode.log`).

## Remoção

Apague as statements de `policies` em `opencode.json` (ou o arquivo, se não
houver outra configuração de projeto).
