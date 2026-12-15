# Handoff — comparativo nos outros repositórios (14/12/2026)

O motor de comparativos do MKT-RSS está concluído e testado neste repositório
(contrato endurecido, FAQ/JSON-LD, segunda passada, pipeline
`redator-artigo-blogs/src/pipeline_comparativo.py`). O que falta depende de
outros repositórios e deve ser executado por uma sessão com cópia de trabalho,
testes e autorização do proprietário. **Nada foi escrito nesses repositórios.**

## Correção de estado (14/12/2026)

- **Coleta automática de preço: somente Shopee.** O proprietário não tem acesso
  a Amazon nem Mercado Livre; não existe tarefa de credencial para elas.
  `price_collector.MARKETPLACES_COM_ACESSO` declara só `shopee` e as demais
  fontes ficam fail-closed.
- O comparativo está pronto para **gerar e validar** no MKT-RSS. Ele **não**
  está "a um passo" de entrar no site: o canal oficial ainda não aceita o tipo
  comparativo, e isso exige **implementação** nos repositórios do site e do
  núcleo, não apenas autorização.
- **15/12/2026:** o proprietário autorizou a Rota 1 (rascunho supervisionado via
  MCP `create_comparativo`, com flag explícita). Já implementada no MKT-RSS:
  com `COMPARATIVO_RASCUNHO_MCP_ENABLED=1` o fluxo cria **rascunho** e confere
  por readback REST; **nunca publica**. A publicação continua dependente do
  canal assinado (seções A e B). Ver `docs/COMPARATIVO_RASCUNHO_MCP_20261215.md`.

Referências de linha conferidas em 14/12/2026; podem mudar.

## Ambiente verificado em 14/12/2026

Clones rasos em `%TEMP%\opencode\verificacao` (temporários), feitos com `gh` autenticado:

- `conexo-os`: `pytest tests` → **318 passed, 1 skipped**.
- `bot-redator-artigo`: `pytest tests` → **140 passed**.
- `site-conexotech`: 9 testes PHP → **7 passam**; falham no clone limpo
  `test_conexo_gate_agenda_native_dynamic.php` (asserção de elegibilidade) e
  `test_gate_immediate_publish_v030.php` (stub `wp_attachment_is_image` ausente).
  `pytest tests/test_gate_v1_drift.py` → **9 passam, 1 falha**:
  `includes/conexo-review-publisher.php` diverge do artefato instalado.

Nenhuma dessas falhas foi causada por mudança desta sessão (o clone estava limpo).
O núcleo fixado **não está no HEAD** do `conexo-os`: `scripts/editorial_write.py` e
`scripts/validate_editorial_package.py` existem no commit `b485d91` (o campo
`commit` do lock). Localizar a arquitetura atual do núcleo antes de alterar.

## A) `rmsports33/conexo-os` — núcleo editorial assinado

Contexto: `mkt_flow_p0/editorial_core.lock.json` prende
`scripts/editorial_write.py` e `scripts/validate_editorial_package.py` a esse
repositório por hash. Hoje o núcleo só entende `post`.

1. `scripts/validate_editorial_package.py`: aceitar `post_type=comparativo`
   com `_conexo_prod_1..3`, `_conexo_nota_1..3`, `_conexo_buy_1..3`,
   `_conexo_crit_1..6_label/_v1..3/_win` e `_conexo_comp_veredito`; exigir
   2–3 produtos, notas 0–10, critérios alinhados e URLs `https`.
2. `scripts/editorial_write.py`: incluir esses metas no snapshot/hash e no
   readback; permitir `stage`/`draft` para o CPT. Publicação continua exigindo
   aprovação humana.
3. Rodar os testes do repositório e atualizar a documentação canônica.
4. Só depois atualizar `editorial_core.lock.json` no MKT-RSS com o novo
   commit/hashes e rodar a suíte de comparativo.

Aceite: comparativo válido passa; 1 produto, 4 produtos, nota inválida e
`win` fora da faixa falham; readback confere todos os metas; nada publica.

## B) `rmsports33/-site-conexotech` — WordPress/Gate

Fatos verificados:

- `plugins/conexo-editorial-gate/includes/conexo-editorial-broker.php:84`
  exige `post_type === 'post'`.
- `.../conexo-editorial-gate-core.php:25-36` (`cxeg_snapshot`), `:459`
  (escrita só `post`) e `:473` (`meta_input` aceita só `_thumbnail_id`).
- `conexotech/inc-mcp-server.php:279` (`create_comparativo`) grava os metas.
- `conexotech/single-comparativo.php` lê esses metas.

1. `cxeg_snapshot()`: para `comparativo`, incluir os metas `_conexo_*` e o
   termo `tipo_produto` no hash, em ordem determinística.
2. `cxeg_write_locked()`: incluir `comparativo` na allowlist de `post_type`;
   permitir os metas do comparativo sanitizados no `meta_input`; não exigir
   categoria de `category` quando a taxonomia usada for `tipo_produto`.
3. Broker (`:84`): aceitar comparativo em `stage`/`draft`. `publish`/`schedule`
   continuam bloqueados sem aprovação específica.
4. Testes no repositório do site: rascunho assinado criado com readback;
   publish sem aprovação → 409; meta fora da allowlist → 409.
5. Decidir o destino do MCP `create_comparativo`: manter como ferramenta
   manual autenticada ou restringir a leitura quando o fluxo assinado existir.

Aceite: somente rascunho, nenhum deploy/publicação, Gate humano obrigatório.

## C) `rmsports33/bot-redator-artigo` — decisão

O redator foi vendorizado no MKT-RSS. Se aquele repositório continua fonte de
verdade, portar `render.py`, `prompt.py`, `pipeline_comparativo.py` e testes;
se não, arquivá-lo e declarar o MKT-RSS canônico. É decisão do proprietário.

## Limite honesto

Sem ambiente de teste desses repositórios nesta sessão, alterá-los remotamente
seria escrever código de produção sem verificação. A validação de cada um deve
acontecer no próprio repositório, por outra sessão autorizada.
