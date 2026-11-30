# Relatório de Preflight Local — A/B cego — 29/11/2026

Autorização executada: **A2 — preflight local sem provedor**. Nenhuma chamada de IA, nenhuma rede, nenhum artigo ou variante gerado, nenhuma nota preenchida, chave A/B fechada. Nenhum briefing, protocolo, repositório, WordPress, Turso ou produção foi alterado.

Evidência bruta: `PREFLIGHT_LOCAL_AB_20261129.json`.

## 1. Resumo

| Classe | Quantidade |
|---|---:|
| PASS | 27 |
| REVIEW | 16 |
| BLOCKED | 1 |

As 15 entradas REVIEW de `C1.7` são a mesma situação repetida nos 12 briefings; somadas a `C4.2`, `C6.8`, `C6.9` e ao resultado dos testes locais, totalizam 16.

## 2. PASS — verificado

| Verificação | Evidência |
|---|---|
| 12 briefings presentes, IDs PAUTA-01…12, campos obrigatórios completos | C1.1, C1.2, C1.8 |
| Cada briefing tem fontes, fatos e restrições; sem caracteres estranhos; distribuição 4/4/4 | C1.3, C1.5, C1.9 |
| Mapeamento de gêneros é viável: `informativa→noticia`, `resposta_direta→guia`, `entidades_fontes→analise` | C2.1 |
| 12/12 briefings convertíveis **em memória** para o contrato do motor, sem editar os congelados | C2.2, C2.3 |
| `rewriter.SYSTEM_PROMPT` é exatamente `DNA_EDITORIAL_PROMPT` | C3.2 |
| Hash do DNA confere: `cc9236105a6c47e0bb0416ff9615ad869e5d99fb3871665597757025b29ef675` | C3.1 |
| Prova válida de aplicação aceita; hash de DNA divergente rejeitado | C3.3, C3.4 |
| `writing_instruction`: braço MDA difere do controle apenas pela lente editorial | C4.1 |
| Ambos os caminhos de prompt carregam o mesmo `SYSTEM_PROMPT` com DNA | C4.3 |
| Diagnóstico SEO/GEO/AEO é determinístico em duas execuções iguais | C5.1 |
| Módulo do diagnóstico não usa requests/httpx/urlopen/socket | C5.2 |
| `build_analysis_request` injeta o diagnóstico no `INPUT_JSON` **somente quando fornecido** | C5.3 |
| Registro tem 24 linhas, 24 códigos únicos e exatamente um A e um B por pauta | C6.1, C6.2, C6.3 |
| `diagnostico_disponivel` é coerente com o grupo; hash do contrato igual em todas as linhas | C6.4, C6.5 |
| Planilha de avaliações tem 72 linhas, 3 avaliadores por código, nenhuma nota preenchida | C6.6, C6.7 |
| Pesos somam 1,00; sete critérios presentes; consolidador não impõe teto; limiares do protocolo preservados | C7.1…C7.5 |
| Hashes dos instrumentos registrados; testes locais: 36 aprovados + 5 subtests, sem provedor | C8.1, C8.2 |

## 3. REVIEW — exige análise ou decisão

| ID | Achado | Correção necessária |
|---|---|---|
| R1 (C1.7, 12 ocorrências) | Os briefings dizem "Verificação ao vivo das URLs: PENDENTE", mas as 15 URLs já foram verificadas (14 por automação + TIME por leitura humana). | Não editar os briefings. Registrar a verificação real em relatório separado — já feito em `RELATORIO_VERIFICACAO_FONTES_20261129.json` e `RELATORIO_REVISAO_HUMANA_TIME_PAUTA03_20261129.md`. |
| R2 (C4.2) | O gerador usa `voice_variant="mda"` por padrão. D3 diz que o tratamento é SEO/GEO/AEO, "não MDA". | Decidir se ambos os braços usam MDA como base constante (`mda`) ou base pré-MDA (`control`). O que importa é ser idêntico nos dois; precisa estar registrado. |
| R3 (C6.8) | O pacote não fixa modelo, temperatura, `max_tokens` nem semente. | Fixar parâmetros antes da geração e registrá-los por pauta. Sem isso, não há como provar equivalência. |
| R4 (C6.9) | O registro de execução não tem coluna de condições de revisão nem `run_id`. | Acrescentar campo local para registrar revisão A sem diagnóstico e revisão B com diagnóstico, com o mesmo parecer-base. |
| R5 (C8.2) | 3 testes falharam apenas em `assert st_mode & 0o077 == 0` no Windows. | São bits de permissão POSIX; não são aplicáveis no Windows e não são comparáveis a Linux. Não indicam falha funcional. Não foram reexecutados em Linux nesta etapa. |

## 4. BLOCKED — impede o desenho B-only

| ID | Achado | Correção necessária |
|---|---|---|
| B1 (C5.4) | `wp_quality_executor.py` **não tem flag** para desativar o diagnóstico SEO/GEO/AEO. Ele calcula `diagnosticar_seo_geo_aeo()` sempre que há conteúdo bruto, independentemente de `run_asve`. | Para aplicar o diagnóstico somente ao braço B é preciso um wrapper local privado que chame as funções de nível inferior (`build_analysis_request(..., diagnostico=None)` para A; com diagnóstico para B), ou uma alteração autorizada no repositório. Nenhuma das duas foi feita. |

**Ponto favorável parcial:** a injeção em si é limpa — `build_analysis_request` inclui `editorial_diagnostics` no `INPUT_JSON` apenas quando o diagnóstico é passado (C5.3). O bloqueio está no orquestrador, não no mecanismo de diagnóstico.

## 5. Validação técnica das decisões D1–D7

| ID | Decisão proposta | Validação no preflight |
|---|---|---|
| D1 | Um único motor de IA como produtor dos dois braços | **Compatível** com o código: mesmo prompt/parâmetros para A e B. Produtor ainda não designado. |
| D2 | Proprietário como avaliador principal + dois auxiliares | **Compatível** com o desenho de 3 avaliações por código. Nomes não designados; não inventados. |
| D3 | B = diagnóstico SEO/GEO/AEO, não MDA | **Parcial.** Suportado na função de diagnóstico; bloqueado no orquestrador (B1) e depende de definir a base MDA/control (R2). |
| D4 | Um rascunho-base por pauta + duas revisões independentes | **Compatível**: as funções de revisão recebem texto e parecer por parâmetro. Exige registrar hash do rascunho-base e as duas revisões. Não executado. |
| D5 | B com diagnóstico; A com revisão equivalente sem diagnóstico | **Parcial**: `diagnostico=None` é suportado (C5.3); orquestrador bloqueia (B1); falta campo de registro (R4). |
| D6 | Escala 0–4, pesos preservados | **Compatível**: `consolidar.py` aceita números sem teto e os pesos somam 1,00. |
| D7 | Camada de compatibilidade de gêneros | **Viável**: 12/12 convertíveis em memória. O mapeamento específico ainda precisa ser formalizado. |

## 6. O que impede a futura geração das 24 variantes

1. **B1** — não há caminho B-only no orquestrador atual.
2. **D1** — produtor não designado.
3. **R2** — base MDA ou `control` não decidida.
4. **R3** — parâmetros de geração não fixados.
5. **R4** — registro sem condições de revisão e `run_id`.
6. **D7** — mapeamento de gêneros proposto, mas não formalizado.
7. **A1** — captura do texto integral das fontes não autorizada.
8. **A3** — geração dos 24 artigos não autorizada.

Itens 1 a 6 são preparação técnica; 7 e 8 são autorizações. Mesmo resolvendo os seis primeiros, a geração continua bloqueada sem A1 e A3.

## 7. Estado final

| Item | Situação |
|---|---|
| A2 — preflight local | **Executado** |
| Briefings, protocolo, chave, contrato | Inalterados |
| Provedor de IA | Não chamado |
| Artigos/variantes | Nenhum gerado |
| Notas | 0 de 72 |
| Chave A/B | Fechada |
| Repositório, WordPress, Turso, produção | Não modificados |
| Geração das 24 variantes | **Bloqueada** |

Fim do relatório.
