# Por que o Gate V1 ficou problemático — 28/11/2026

## Resumo em palavras simples

O Gate V1 (plugin `conexo-editorial-gate`, RC10.4, instalado na Hostinger) virou um "mini-sistema" dentro do WordPress. Ele começou como um simples botão de aprovação e foi ganhando uma nova regra a cada erro encontrado. Hoje ele faz de novo quase todo o trabalho que o MKT-RSS já faz, exige muitas confirmações humanas e só pode ser testado em cópias isoladas. Resultado: burocracia, falhas que reaparecem e ninguém consegue homologar com segurança.

## Causas (com evidência nos PRs)

1. **Camadas de regras em cima de regras** — PR #63 (broker de dois executores) → #65 (MKT-RSS único publicador) → #66 (lixeira sem publicar) → #67 (SEO) → #68 (aprovação explícita do dono) → #73 (publicação imediata) → #74/#76 (links internos e justificativa, depois removidos) → #79 (proveniência RC10.5) → #91 (locks, nonce, readback, identidade do revisor). Cada correção acrescentava um "check", nunca removia. O PR #76 já mostrava o sintoma: era preciso *retirar* a obrigação de links internos.

2. **Trabalho duplicado com o MKT-RSS** — o coletor/gerador já prepara e valida o artigo; o Gate validava proveniência, SEO e qualidade outra vez e pedia confirmação campo a campo. O próprio dono resumiu: "O MKT-RSS prepara tudo e o Gate só confirma."

3. **Aprovação humana virou gargalo** — 13 confirmações autenticadas, revisor diferente do autor, Owner Approval/Release assinados, registro assinado do Revisor Único. O PR #86 foi criado só para "remover checkboxes, confirmações marcadas e campos manuais de seleção/justificativa", deixando um único campo de observação opcional.

4. **Não havia como testar de verdade** — o plugin ativo vivia só na Hostinger. Os PRs #90 e #91 existem apenas para tornar o plugin instalado reproduzível (lista fechada de 26 arquivos, drift por SHA-256).GitHub Actions estourou a cota; CircleCI exigia config na branch; integração WordPress/MariaDB ficou sem aprovação no SHA exato. A correção só podia ser aplicada em cópia isolada com sentinel.

5. **Falhas que voltavam** — PR #91: escrita REST comum pode intercalar entre o snapshot e a escrita do Gate (bypass do lock); falha parcial se `wp_insert_post` succeede e `update_post_meta` falha; conta de serviço MKT-RSS podia ser aceita como "revisor humano" porque a checagem era só `reviewer !== post_author`.

6. **Esforço dividido com a V2** — a V2 foi construída como núcleo separado (Ed25519, WriteGuard, Quality Record v3) para provar o fluxo, mas ficou Draft e foi descontinuada por decisão do dono em 27/11. A autoridade continuou na V1 RC10.4. Isso custou tempo sem cutover.

## Ferramentas online similares encontradas (regra permanente do AGENTS.md)

Pesquisa em 28/11/2026 (DuckDuckGo + WordPress.org):

| Ferramenta | O que faz | Instalações |
|---|---|---|
| PublishPress Checklists | checklist antes de publicar; tarefas "required" bloqueiam publicação; integra Rank Math/Yoast | 3.000+ |
| Edit Flow | statuses próprios, comentários editoriais, calendário (gratuito) | 4.000+ |
| Oasis Workflow | roteamento formal multi-etapas com assinaturas | 600+ |
| PublishPress Capabilities | controla quem pode publicar | 90.000+ |
| Multicollab | comentários/sugestões dentro do Gutenberg | 300+ |
| Jumplinks Flow | revisão na página renderizada; bloqueio de publicação no servidor; via MCP o agente envia/resubmete, mas **nunca aprova** | <10 |

Fontes: https://wordpress.org/plugins/publishpress-checklists/ e
https://jumplinks.net/blog/wordpress-editorial-workflow-plugin/ (dados de 04/11/2026).

## Vale incorporar?

- **Sim, como padrão (sem instalar plugin novo):** o modelo do Jumplinks Flow de separar "agente prepara/envia" de "humano aprova" resolve diretamente o achado #5 do PR #91 (conta de serviço não pode assinar revisão humana). Manter no Gate V1: identidades humanas autorizadas de forma fail-closed.
- **Parcialmente:** o PublishPress Checklists mostra que as 13 checagens poderiam ser configuração visível em vez de código, mas instalar mais um plugin contraria o plano de *reduzir* plugins. Aproveitar a ideia (checklist enxuto, recomendado vs. obrigatório), não o plugin.
- **Não:** Oasis/Edit Flow/Planner resolvem planejamento, que o MKT-RSS já cobre.

## Direção recomendada

Manter Gate V1 como **único writer** e ponto de decisão; enxugar a interface para uma única ação de aprovação (já iniciado no PR #86); transformar os recibos de integridade em evidência anexada, não em novas etapas de aprovação; e usar o ambiente Linux/Docker local (validado em 28/11) para testar antes de qualquer toque em produção.
