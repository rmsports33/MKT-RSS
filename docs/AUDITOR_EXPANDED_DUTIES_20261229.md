# Auditor pré-Gate ampliado — análise de atribuições e proposta

Data: 2026-12-29. Origem: caso #10027 (v5 bypass sem auditoria; v5 reprocessada
auditada; v6/v6b regeneradas). Decisão do proprietário: qualidade sobre pressa;
ampliar responsabilidades do auditor para mitigar erros.

## 1. Atribuições atuais (verificado no código)

Três camadas dentro de `audit_draft` (`mkt_flow_p0/intake_auditor.py` +
`intake_linter.py`), orquestradas por `intake_corrector.correct` (máx. 2 ciclos)
e `intake_pipeline.run` (auditor de provedor diferente do redator, ledger
AUDIT_PASSED/FAILED/MISSING, relatório hasheado no recibo):

### 1.1 Linter determinístico (`lint_draft`)
- BLOCKER: bloqueadores do intake; referências `[cN]` inválidas/ausentes;
  data de preço inválida; nota divergente; vocabulário interno ("claim");
  metadado interno vazado; bloco de fontes ausente; figura sem crédito.
- WARN: links internos excedentes; nota ausente; título/seções genéricos;
  placeholder; mídia sem capa/alt/crédito; fontes duplicadas; limiar numérico
  sem fonte; estilo (título com método, metodologia repetida, listas demais,
  H2 sem prosa).

### 1.2 Auditoria de texto por IA (5 grupos de regras no prompt)
1. Fidelidade factual (número/unidade/condição vs claim citada; número literal
   na claim não é achado).
2. Atribuição ("medido por [canal]"; spec oficial ≠ opinião).
3. Método (linguagem de teste em mãos / certeza sem evidência).
4. Coerência (conclusão × nota/preço/ângulo).
5. Risco (comparativo/superlativo sem fonte; compra sem preço válido).
Saída fail-closed: só `findings[]` com trecho literal, severidade e confiança;
nunca aprova/publica. Pacote compacto enviado: claims integrais com caveats,
fontes só id/veículo, brief reduzido a ângulo e limites honestos.

### 1.3 Auditoria de visão por IA (opcional)
Identidade, direitos visíveis (marca d'água/concorrente), qualidade e coerência
slot/título/números. Só roda se `image_urls` for passado; sem ela, com mídia no
pacote, entra apenas WARN `auditor.visao_nao_executada` e não bloqueia.

### 1.4 Loop de correção
Só BLOCKER factual (não-intake) dispara reescrita do trecho, até 2 ciclos;
estilo/WARN vai ao Gate sem correção por política. Correção nunca muda
número/preço/nota/fonte/conclusão sem claim (`validate_generated` barra).

## 2. Lacunas observadas no caso #10027 (evidência)

1. **Sem matriz de cobertura:** claim c11 não usada nas duas regenerações v6 e
   fonte s14 órfã na v5 passaram sem achado. O auditor confere texto→claims,
   mas não claims/fontes→texto.
2. **Caveats obrigatórias tratadas como WARN:** na v6b inicial, ressalvas de
   protocolo regional e de nota-de-sistema ausentes foram WARN; só a mistura
   explícita v6×v5 virou BLOCKER. Caveat de claim é obrigatória por contrato.
3. **Afirmações sem claim sobrevivem como WARN:** gargalos térmico/shutter lag
   (`fid_sem_claim`), causalidade direta "maior área → menos ruído"
   (`OVERSTATED_CAUSAL_CLAIM`) não bloqueiam nem são removidas.
4. **Semântica macro ausente:** repetição OIS/ISP em 3 seções na v5, títulos H2
   copiados literalmente de `brief.structure` e prosa genérica não são regra do
   auditor de texto (estilo é WARN determinístico e o corretor ignora estilo).
5. **Visão opcional:** pacote com 5 imagens passou `gate_eligible` sem nenhuma
   imagem vista; o canônico continua pedindo `visual_check` ×5.
6. **Contexto brasileiro não conferido:** regra do projeto (tema global exige
   contexto BR com fonte ou justificativa explícita) não está no prompt.
7. **Pacote compacto cego a estrutura/audiência:** o auditor recebe ângulo e
   limites, mas não `structure` nem `audience` — não pode julgar aderência.
8. **Sem trilha para o pacote canônico:** o relatório emite achados, mas não
   vereditos por claim, registros de visual_check nem insumos de manutenção/
   keyword; as 24 pendências canônicas seguem manuais.
9. **WARN sem triagem:** 13 WARN na v5 aprovada sem nenhuma consequência;
   regra repetida (ex.: limiar sem fonte ×3) não escala.
10. **Pós-HTML não auditado:** marcadores `[cN]` são removidos na conversão;
    nenhum passo confere que o HTML publicado corresponde ao Markdown auditado.

## 3. Novas atribuições propostas (prioridade)

### Fase 1 — regras e cobertura (baixo risco, alto ganho)
- **Matriz de cobertura obrigatória:** toda claim essencial usada ou marcada
  `unused` com justificativa; toda fonte citada ou órfã sinalizada. Claim
  essencial não usada sem justificativa = BLOCKER; fonte órfã = WARN.
- **Caveat obrigatória = BLOCKER:** claim com `caveat` afirmada no texto sem a
  ressalva correspondente (protocolo, SKU regional, nota de sistema).
- **Brasil quando global:** tema sem vertente BR exige contexto brasileiro
  sustentado por fonte ou justificativa explícita no texto; ausência = WARN
  forte (BLOCKER em modo qualidade).
- **Títulos literais:** H2 igual/equivalente a item de `brief.structure` =
  WARN (BLOCKER em modo qualidade); incluir structure/audience no pacote do
  auditor.
- **Causalidade rotulada:** inferência a partir de especificação (área→ruído,
  sem OIS→borrão) só como inferência declarada; afirmação causal direta sem
  claim = BLOCKER.

### Fase 2 — visão obrigatória e triagem (modo qualidade)
- Com mídia no pacote, visão é **obrigatória** para PASS: sem ela,
  `auditor.visao_nao_executada` vira BLOCKER. Cada slot gera registro
  `visual_check` (slot, veredito, evidência) no anexo.
- **Escalonamento de WARN:** ≥3 achados da mesma regra ou WARN em seção de
  compra/veredito sobem para BLOCKER no modo qualidade.
- **Ciclo de estilo opt-in (`--quality`):** até 2 ciclos também para estilo
  BLOCKER-equivalente (repetição entre seções, H2 sem prosa, platitude sem
  consequência prática), mantendo o teto de 2 ciclos e o registro de diff.

### Fase 3 — auditor como produtor de evidência (sem fabricar PASS)
- **Anexo de evidências v2** no relatório: veredito por claim (trecho literal +
  fonte + caveat conferida), visual_check por slot, correções aplicadas por
  ciclo, e *rascunho* de insumos canônicos (manutenção sugerida, lacunas de
  keyword) marcados como proposta não verificada para humano/motor confirmar.
  O conversor consome o anexo; nada vira PASS sem a conferência correspondente.
- **Auditoria pós-HTML:** confere que o corpo publicado (sem marcadores)
  corresponde ao Markdown auditado (mesmas frases fora marcadores/listas de
  fontes), fechando o circuito MD→WP.
- **Independência dura no modo padrão:** remover `allow_same` do fluxo normal;
  mesmo provedor = BLOCKER de processo (dispensa só registrada e visível).

## 4. O que NÃO muda
- Auditor continua **apontando, nunca aprovando**: vereditos finais são do
  Gate humano (aceite) e do validador canônico (completude). Evidência
  proposta não é PASS; é trabalho economizado com rastreabilidade.
- Teto de 2 ciclos de correção e diff registrado permanecem (qualidade com
  parada definida, não loop infinito).
- Sem chave/provedor: falha fechado (AUDIT_MISSING, nada escrito).

## 5. Ordem de implementação sugerida
1. Fase 1 (prompt + lint de cobertura/caveat/BR/títulos) com testes de regressão
   usando os casos v5/v6/v6b como fixtures (incl. c11 não usada, s14 órfã,
   mistura DXOMARK, custo-benefício sem preço, hands-on OnePlus).
2. Fase 2 (visão obrigatória no modo qualidade + escalonamento + ciclo de estilo).
3. Fase 3 (anexo de evidências v2 + consumo pelo conversor + pós-HTML), com
   teste ponta a ponta: pacote com evidências reais diagnostica só o aceite
   humano pendente.

## Implementação executada (2026-12-29)

- intake_auditor: regras 6-10 no prompt (caveat obrigatoria BLOCKER, custo-beneficio sem preco BLOCKER, causalidade rotulada, cobertura, macroestrutura/titulos literais, contexto BR); pacote compacto agora inclui audience/structure/kind/essential; require_vision opcional (BLOCKER quando exigido e midia sem visao); evidence_annex deterministico (claims/fontes usados/nao usados/orfaos, caveat citadas, slots de visao).
- intake_linter: cobertura.claim_nao_usada e cobertura.fonte_orfa (WARN); estilo.titulo_literal_estrutura (WARN).
- pacote_canonico_rss.montar_pacote_canonico: parametro maintenance opcional incluido no payload quando fornecido.
- intake_wordpress: pacote_canonico_intake/criar_rascunho_intake aceitam evidence (keyword_research, correcoes, maintenance, claims_conferidas, visual_checks por slot); CLI --evidence; guarda anti-marcador no HTML apos limpeza.
- intake_pipeline: execucao constroi evidence.json (keyword via keyword_research com sementes curtas do brief ate 8 sugestoes; correcoes do historico do corretor; manutencao evergreen explicita; claims_conferidas somente com auditoria final aprovada; visual_checks somente de URLs declaradas no manifesto) e passa --evidence ao subprocesso; visao executada quando todo slot tem URL HTTPS declarada.
- Verificacao: suite focada 61 passed + 2 skipped (pipeline/pacote/linter/wordpress/auditor) e 15 passed (generation/corrector). Diagnostico do caso #10027 com evidencias da v6b: blockers 24 -> 11 (saem claims x11, correcoes, manutencao; keyword sai quando o autocomplete responde as sementes curtas).
- Restam deliberadamente: revisao separada/substantiva localizada (exige brief editorial + avaliacao assistida/humana, nao fabricada), visual_check x5 para midia local sem URL declarada (operador roda auditoria de visao com URLs WP e injeta via evidence.json), e aceite humano no Gate.

## Execução visão + substantiva no caso #10027 (2026-12-29)

- Visao via API indisponivel nos provedores configurados (OpenRouter e Groq scout: HTTP 404 com imagem). Conferência visual feita por leitura direta dos arquivos locais (declarada como assistida), com achado real: diagrama_cadeia_da_luz original (1200x420) com ALGORITMO cortado. Arte corrigida localmente via PIL (1200x675, texto completo) e enviada como novo anexo WP 10047 (substituicao no mesmo ID foi ignorada pelo WP; arquivo antigo 10023 permanece na biblioteca). Demais imagens coerentes com slot/titulo/numeros; direitos declarados no manifesto nao sao provados pela visao (Pexels/own_work conforme intake).
- Revisao substantiva assistida produzida (brief editorial derivado do intake + avaliador Groq, trechos literais validados): assess_substance PASS apos troca do excerpt de decision_support para trecho literal localizavel. Scores 4/4 nos seis criterios (revisao assistida generosa; nao e revisao humana). Arquivo: primeira-geracao-local/v6b/substantive_review.json.
- Plumbing: montar_pacote_canonico aceita substantive_review_ready; pacote_canonico_intake aceita substantive_review_raw e usa o HTML limpo como corpo_publicavel (payload.content alinhado ao corpo publicado).
- Diagnostico final local com todas as evidencias (keyword 8 sugestoes BR, correcoes PASS, manutencao, claims conferidas, visual_checks x5, substantiva convertida): errors=0, blockers 24->5 (revisao humana separada pendente; process_steps.review; tres artigos relacionados obrigatorios; revisao separada da versao pendente; aceite humano pendente). Arquivo: primeira-geracao-local/v6b/diagnostic_final.json.
- Testes: 76 passed, 2 skipped nas suites focadas. Nenhuma escrita adicional no WP nesta etapa alem do anexo corrigido 10047: o recibo do post segue o da execucao v6b anterior ate nova execucao com evidence.json completo.

## Gravação com evidências no #10027 (2026-12-29)

- evidence.json completo (keyword 8 sugestoes, correcoes PASS, manutencao, claims conferidas, visual_checks x5 assistidos declarados, substantive_review_raw) passado via parametro evidence; diagrama corrigido forcado como novo upload 10048 nesta execucao (slug antigo 10023 defeituoso mantido na biblioteca, sem exclusao permanente).
- Resultado: rascunho_reutilizado via wp_rest_pendente, audit_status=passed, recibo_meta=gravado, publication_authorized=false. Readback: status=draft, assinatura valida, auditoria_sha256 == relatorio v6b, pendencias=5 (revisao separada x2/process review, 3 artigos relacionados, aceite humano), media_ids com 10048 (1200x675, bytes iguais ao corrigido), corpo sem marcadores. Registro: primeira-geracao-local/v6b/execucao_evidence.json.
