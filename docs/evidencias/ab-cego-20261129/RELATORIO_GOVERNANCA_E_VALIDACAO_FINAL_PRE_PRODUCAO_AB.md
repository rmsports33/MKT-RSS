# Relatório de governança e validação final pré-produção — A/B cego

Data: 29/11/2026

Escopo executado: decisões de governança, rotação de chave, A1 com escopo ajustado, validação do caminho `control`, equivalência de parâmetros e testes locais. **Nenhum artigo, variante ou nota foi gerado.** A3 e A4 não foram executados. Repositório, WordPress, Turso e produção não foram modificados.

## 1. Classificação

| # | Item | Classe | Evidência / pendência |
|---:|---|---|---|
| 1 | A1 — verificação das 15 fontes | **PASS** | `A1_VERIFICACAO_FONTES_20261129.json`: URL, URL final, status, data, SHA-256, metadados e trecho curto; nenhuma cópia integral armazenada |
| 2 | Rotação dos 24 códigos | **PASS** | `AB2-001`…`AB2-024`, gerados por `secrets.SystemRandom.shuffle` |
| 3 | Nova chave em custódia separada | **PASS** | diretório irmão, fora do pacote; ACL restrita; SHA-256 `600b16c1…`; conteúdo não reproduzido |
| 4 | Registro de execução sem grupo | **PASS** | `03_EXECUCAO_REGISTRO_AB2_TEMPLATE.csv`: 24 linhas, sem coluna de grupo |
| 5 | Caminho de geração `control` | **PASS** | `private/generation_path.py` + `GERACAO_CONTROL_EVIDENCIA_LOCAL.json`; sem MDA, sem `reescrever_materia()` |
| 6 | Parâmetros congelados com evidência de execução | **PASS** | modelo `llama-3.3-70b-versatile`, temperatura 0,0, 3000 tokens, timeout 60, `voice_variant=control`; hash dos parâmetros e do prompt registrados |
| 7 | Equivalência A/B | **PASS** | mesmo rascunho-base; `verificar_delta_unico` aprova; único delta é `editorial_diagnostics` no B |
| 8 | Testes locais sem provedor | **PASS** | 10/10 aprovados |
| 9 | Briefings, protocolo e contrato preservados | **PASS** | hashes inalterados; nenhum briefing editado |
| 10 | A3 e A4 não executados | **PASS** | nenhuma geração, nenhum pacote cego montado |
| 11 | Isolamento real entre agentes | **REVIEW** | pastas separadas e ACL funcionam por conta do sistema; se o produtor rodar na mesma conta Windows, a segregação não é real |
| 12 | Produtor real usar os parâmetros congelados | **REVIEW** | a evidência é de executor simulado; não prova a conduta de um produtor futuro |
| 13 | Produtor independente designado | **BLOCKED** | depende de decisão do proprietário; nenhum nome inventado |

Resumo: **10 PASS, 2 REVIEW, 1 BLOCKED**.

## 2. A1 — resultado detalhado

- **15/15 URLs verificadas** em modo somente leitura.
- 14 respostas HTTP 200; TIME devolveu 406 por anti-automação, resolvida por leitura em navegador com hash do texto renderizado.
- Cada registro contém: URL consultada, URL final, status, data/hora UTC, `content_type`, bytes, SHA-256, título, autor, data de publicação e publicador.
- Trecho curto de evidência registrado quando necessário para validar o briefing; **nenhum texto integral foi armazenado**.
- O PDF da Tesla tem hash sobre os bytes; não foi convertido em cópia de texto.

## 3. Governança executada

| Função | Responsável |
|---|---|
| Coordenador | OpenCode — não produz, não pontua |
| Produtor | novo agente independente — **a designar** |
| Avaliador principal | proprietário do ConexoTech — avaliação adiada |
| Avaliadores auxiliares | dois participantes — a confirmar |
| Custódia da chave | diretório separado com ACL |

A chave antiga (`ART-…`) está declarada comprometida e não será usada. A nova chave não foi exibida neste relatório nem entregue a qualquer produtor.

## 4. Caminho `control` — evidência

O gerador padrão `reescrever_materia()` força `mda` e não aceita `voice_variant`. O caminho privado `private/generation_path.py` constrói as mensagens com `voice_variant="control"` e injeta o executor, sem depender daquela função. O registro local contém:

| Campo | Valor |
|---|---|
| Modelo | `llama-3.3-70b-versatile` |
| Temperatura | `0,0` |
| `max_tokens` | `3000` |
| Timeout | `60 s` |
| Base | `control` |
| Hash dos parâmetros | `1b3313f8d70afffde8f2941f2adf0a554fec4e4a2976a459d1e8b13d13db12df` |
| Hash do prompt | `b6b8f6279b3ac32076224ced3e0a4f70c2e492b91a40da3642d013a1c03ec273` |
| Provedor real chamado | **não** |
| Artigo publicável gerado | **não** |

O executor do teste é um placeholder determinístico. Ele comprova que o código usa os parâmetros congelados; **não** comprova execução de provedor nem qualidade de texto.

## 5. O que ainda depende de decisão do proprietário

1. **Designar o produtor independente** — bloqueio atual.
2. **Confirmar os dois avaliadores auxiliares.**
3. **Decidir o isolamento real do produtor**: conta/sandbox separada, não apenas pasta com ACL.
4. **Confirmar modelo e parâmetros no momento de A3** — disponibilidade do provedor ainda não verificada.
5. **Decidir se a evidência com executor simulado é suficiente** ou se a comprovação definitiva só ocorrerá com o produtor designado em execução supervisionada.
6. **Autorizar A3 e A4 separadamente**, quando os itens acima estiverem fechados.

## 6. Estado final

| Item | Situação |
|---|---|
| A1 | **Executada** |
| Rotação de chave | **Executada** |
| Caminho `control` | Validado localmente |
| Parâmetros | Congelados com evidência local |
| Isolamento entre papéis | Parcial |
| Produtor | Pendente |
| 24 artigos | Não gerados |
| 72 avaliações | Não iniciadas |
| Chave nova | Fechada em custódia |
| Repositório, WordPress, Turso, produção | Inalterados |

O experimento está pronto para a decisão de governança. Não está pronto para A3 enquanto o produtor independente e o isolamento real não forem definidos.

Fim do relatório.
