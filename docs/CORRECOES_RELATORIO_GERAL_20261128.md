# Correções do Relatório Geral de 28/11 (Conexo OS)

**Data:** 01/12/2026
**Origem:** auditorias de 30/11 e 01/12
**Observação:** o texto original do "Relatório Geral de 28/11" não existe como arquivo versionado; está preservado apenas no histórico de conversa. Este arquivo registra as correções factuais apontadas pelas auditorias posteriores.

## Correções

1. **PRs abertos:** 85 → **87** (inventário `gh` de 30/11).
2. **Repositórios:** "9 repositórios" → **8 checkouts, 6 repositórios GitHub reais** (+1 espelho GitLab).
3. **PRs #135, #136, #137, #140:** mergeados em 26/11. O "não promover" original estava desatualizado.
4. **PR #134:** aberto, draft, em conflito — não mergeado.
5. **RC10.5:** é patch kit isolado, não autoridade. A autoridade é RC10.4.
6. **Gate V2:** descontinuado em 27/11; PR #87 fechado sem merge.
7. **Módulos:** "19 módulos canônicos desatualizados" é inventário histórico; o working tree tem 22 (não commitado).
8. **A/B cego:** "10 PASS, 2 REVIEW, 1 BLOCKED" está em arquivo temporário não versionado; homologação humana em 0%.
9. **CI do núcleo:** falhou por cobrança/limite da conta GitHub, não por bug. Logs inacessíveis.
10. **SHA oficial do núcleo:** não existe SHA único. `c22f1dd` é do `conexo-os` (PR #86); `aa2b132` é do `MKT-RSS` (PR #142).
11. **Gate V1:** estado real ~50% (não ~85%), conforme auditoria de 01/12. Bug crítico de 404 nos assets, com nuance: a correção não é trocar `mkt_flow_p0/` por `includes/`, mas usar o diretório do próprio template.
12. **Commit `83df620`:** não existe em nenhum repositório.

## O que este arquivo NÃO faz

- Não substitui o texto original do Relatório Geral de 28/11.
- Não autoriza merge, deploy ou publicação.
- Não corrige o bug do 404 no código — apenas documenta.
