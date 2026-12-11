# 13 checks editoriais, SEO, GEO e AEO — arquitetura vigente — 29/11/2026

Documento local de consolidação. Nenhuma alteração de produção, commit ou push.

## 1. Lista canônica dos 13 checks

`versao, titulo, categoria, capa, licenca_imagem, fontes, alegacoes, links_internos, seo, html, revisao_substantiva, visual_390, visual_1440`

### Atualização 11/12/2026 — aceite do Gate reduzido a uma caixa

Por decisão explícita do proprietário, o **Gate V1 passou a exigir apenas uma
caixa**: o aceite final do proprietário ("Li e conferi esta versão..."). Esse
clique atesta a `revisao_substantiva`; o **texto escrito é opcional**.
As outras 12 dimensões continuam sendo produzidas pelo Revisor Único como
**diagnóstico** e permanecem no contrato canônico; elas não são mais caixas
obrigatórias no formulário do proprietário.

Arquivos ajustados:

| Repositório | Arquivo | Mudança |
|---|---|---|
| `site-conexotech-editorial-gate` | `conexo-editorial-gate-core.php` | `cxeg_quality_required_checks()` retorna só `revisao_substantiva` |
| `site-conexotech-editorial-gate` | `conexo-owner-review.php` | formulário com uma caixa; evidência sem mínimo de 8 caracteres |
| `site-conexotech-editorial-gate` + `MKT-RSS` | `gate_v1_layout_nativo.php` | validação espelhada, sem mínimo de texto |
| `MKT-RSS` | `tools/publish_owner_approved.py` | rastreio usa o único check em todos os estágios |

O contrato `editorial-quality-v1.json` **não foi alterado**: seu hash
`6b55c87c…` continua válido e as 13 dimensões seguem como framework de
diagnóstico. A identidade humana, o hash da versão, o SEO e o destino de
publicação continuam obrigatórios e separados do parecer assistido.

Esta mudança **enfraquece a verificação humana por dimensão** e foi feita com
autorização expressa. Ela não fabrica aceite, não substitui revisão humana e
não autoriza publicação automática. Implantação em produção depende de ordem
e acesso autenticados — este trabalho é somente código e testes locais.

Quatro fontes coincidem:

| Fonte | Caminho |
|---|---|
| Gate V1 RC10.4 | `site-conexotech-editorial-gate/.../conexo-editorial-gate-core.php` — `cxeg_quality_required_checks()` |
| Revisor Único | `mkt_flow_p0/revisor_qualidade_unico.py` — `REQUIRED_CHECKS` |
| Contrato v1.1 | `conexo-os/contracts/editorial-quality-v1.json` — `human_checks` |
| Cópia operacional | `MKT-RSS/data/editorial-quality-v1.json` — mesmo hash `6b55c87c…` |

## 2. Arquitetura recomendada — executor oficial

| Camada | Responsabilidade | Não faz |
|---|---|---|
| **Revisor Único** (`avaliar_artigo`) | Produz o parecer com os 13 checks e evidências | Não aprova, não publica |
| **`wp_quality_executor.review_once`** | Orquestra leitura do rascunho, parecer, score diagnóstico, ASVE opcional e sidecar | Não publica, não aprova |
| **ASVE** (`executar_revisao_com_asve`) | Segunda leitura independente, P0/P1/P2, decisões vinculadas à versão | Não substitui revisor humano |
| **Gate V1** | Valida parecer, identidade, hash, recibo assinado e escrita | Não gera texto nem parecer |
| **Score 0–100** | Diagnóstico com 9 verificações próprias | Não é um dos 13 checks, não autoriza |

**Não criar segundo Revisor.** Lista de 16 checks do Gate V2 (`voz_editorial`, `persona`, `imagens_internas`) permanece fora de escopo: componente descontinuado, sem merge.

## 3. SEO / GEO / AEO hoje

| Área | Estado | Liga ao Revisor/ASVE |
|---|---|---|
| Native SEO offline (`conexo-os/scripts/native_seo_*`) | Código e testes válidos; crawler live bloqueado; transporte não ligado à CLI | **Nenhuma** |
| Tema WordPress (`functions.php`) | JSON-LD, Breadcrumb, FAQPage, Organization/Article/VideoObject, Rank Math vigente | **Nenhuma direta** |
| Ferramentas GEO/AEO manuais (`-site-conexotech/tools/2026-10-*`) | Auditorias pontuais, score 0 em artefatos antigos, dashboard parado em 04/10 | **Nenhuma** |
| `mkt_flow_p0/seo.py` | Gera `llms.txt`, FAQ schema e prévia SEO | **Nenhuma** no fluxo de revisão |
| ASVE | Dimensões: contexto global, conexões, contrapontos, limitações, valor original, continuidade | Já integrada ao parecer, **sem dimensões SEO/GEO/AEO** |

Atualização 29/11 (implementação): SEO técnico, AEO e GEO passaram a ser calculados por `diagnosticar_seo_geo_aeo()` dentro do próprio Revisor Único, anexados ao parecer como `seo_geo_aeo_diagnostic` e enviados à ASVE em `editorial_diagnostics`. As dimensões `seo_tecnico`, `aeo_resposta_direta` e `geo_entidades_e_fontes` foram acrescentadas ao contrato da ASVE. Nenhuma delas aprova, altera os 13 checks ou autoriza publicação.

## 4. Correções realizadas nesta etapa

| Arquivo | Correção |
|---|---|
| `tools/publish_owner_approved.py` | Mapa de rastreio passou a cobrir **13/13** checks (`titulo` e `categoria` incluídos em `editorial_approval`) |
| `docs/REVISOR_QUALIDADE_UNICO_P0.md` | Regra antiga “até três links internos” substituída por “sem quota mínima ou máxima”, conforme contrato v1.1 |

## 5. Evidências e testes

```
pytest test_revisor_qualidade_unico.py
       test_editorial_secondary_analysis.py
       test_editorial_secondary_reviewer_integration.py
       test_editorial_gate_traceability.py
       test_wp_quality_executor.py
       test_publish_owner_approved.py
→ 80 passed, 25 subtests, 0 falhas
```

Gate V1 e ASVE com sidecar já possuem evidência própria em `docs/CLOSURE_RECORD_20261128.md`.

## 6. Duplicações e pendências

- Lista dos 13 checks aparece em pelo menos quatro lugares no código e testes — concentrar no contrato é trabalho futuro, sem remoção agora.
- Gate V2 tem 16 checks incompatíveis e descontinuado — preservado, não ativo.
- Score 0–100 tem 9 verificações com nomes sobrepostos (`seo`, `links_internos`, `imagem_direitos`) — camada diagnóstica separada.
- ~~`mkt_flow_p0/seo.py:227-228` ainda emite aviso `menos_de_tres_links_internos`; teste versionado espera esse aviso.~~ **Corrigido em 08/12/2026:** o aviso foi removido por contrariar o contrato v1.1 (links internos sem quota), e o teste passou a exigir sua ausência.
- Workflows que chamam `conexotech_seo_*.py` e três arquivos `.mjs` apontam para arquivos ausentes neste checkout — preservados para decisão.
- GEO/AEO ainda **não têm caminho automatizado** até o dossiê ASVE nem até o Revisor Único.

## 7. Percentual de conclusão

| Critério | Conclusão |
|---|---:|
| Lista canônica dos 13 checks identificada e sincronizada | 100% |
| Executor oficial definido (Revisor Único + orquestrador existente) | 100% |
| Rastreio dos 13 checks no publicador | 100% (corrigido) |
| Gate V1 como autoridade de escrita | 100% (homologado em Lote 1) |
| SEO/GEO/AEO integrados como evidência ao Revisor/ASVE | 100% — diagnóstico no mesmo parecer e dimensões na ASVE |
| Homologação humana de qualidade (A/B cego) | 0% — depende de revisores |

**Conclusão geral da etapa: 80%** — cadeia dos 13 checks, Gate e integração técnica SEO/GEO/AEO fechados; avaliação humana permanece pendente. Nenhum percentual foi inflado por documentação.
