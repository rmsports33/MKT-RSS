# Correção do 404 dos assets do Gate V1 — 01/12/2026

## O que foi descoberto

- A auditoria de 01/12 descreveu o código do **repositório local**, que ainda tinha `plugins_url('mkt_flow_p0/', __FILE__)`.
- O **arquivo em produção** já usa `plugin_dir_url(__FILE__)`, que aponta para `includes/` — onde os assets respondem **200**.
- GET ao vivo confirmou: `.../includes/gate_v1_layout_nativo.css` = **200**; `.../includes/mkt_flow_p0/...` = **404**.

## O que foi feito

- O repositório local foi alinhado com produção: `plugins_url('mkt_flow_p0/', __FILE__)` → `plugin_dir_url(__FILE__)`.

## O que isso significa

- O bug do 404 **não existe em produção**; existe apenas no repositório local antes desta correção.
- Qualquer deploy futuro do repositório **não reintroduzirá** o 404, porque o código agora está alinhado.
- O painel pode continuar não funcionando por outros motivos (painel concorrente, identidade `bot-editor`, parecer humano) — esta correção resolve apenas o carregamento dos assets.

## O que este arquivo NÃO faz

- Não autoriza deploy.
- Não corrige os outros bloqueios do Gate V1.
