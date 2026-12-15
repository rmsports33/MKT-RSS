# Execução editorial supervisionada — v2.2 (seleção normativa revisada)

Este procedimento aplica o [DNA vigente](EDITORIAL_DNA_V1.md), sem substituir Source,
Claim ou EditorialContract 1.0 dos outros módulos. A ficha editorial é um arquivo
complementar; não deve ser enviada silenciosamente a importadores existentes.

## Início obrigatório

O coordenador lê AGENTS.md, DNA v2.2, `editorial/rules-review.json`, `editorial/reconciliation.json` e esta página em suas versões atuais. Registra na
ficha o caminho e SHA-256 dessas diretrizes. Recupera o ID WordPress existente.
Define gênero, durabilidade, público, pergunta, contribuição esperada e contexto
brasileiro. Não inicia redação final sem uma pergunta útil e uma contribuição.

## Reaproveitamento obrigatório e ficha de decisão

O mapa [editorial/reconciliation.json](../editorial/reconciliation.json) fixa
origem/commit/blob, decisão de precedência, consumidor e lacuna de oito capacidades.
A revisão normativa das 38 famílias está em `editorial/rules-review.json`; a integração técnica continua parcial. Seus campos não ativam
regras antigas nem concedem aprovações. Referências históricas devem ser lidas no
escopo correspondente; divergências seguem o DNA v2.2 e as sucessoras registradas.

Aplicar a decisão antes do texto, recuperada do MDA Comercial, à ficha do artigo:
registrar `editorial_decision` com gênero, necessidade do leitor, critérios,
ordem das seções e justificativa, evidências suficientes, incertezas/divergências,
limites e conclusão pretendida. Ausência de apuração permanece PENDING e em gaps;
não preencher decisão fictícia para passar. Esta etapa é supervisionada: o
verificador de artigo atual não valida semanticamente esses campos.

| Pauta | Aplicação da ficha |
| --- | --- |
| Notícia | Fato/data, afetados, benefício e condições brasileiras; não exige preço ou vídeo universalmente. |
| Guia | Objetivo, plataforma, pré-requisitos, procedimento e limites; distinguir documentação de teste executado. |
| Review/comparativo | Critérios, atribuição das medições, divergências quando encontradas e conclusão condicional; preço presente precisa de evidência datada. |
| Evergreen | Registrar também manutenção e volatilidade; não confundir transporte LLM evergreen.py com política de durabilidade. |

Não criar outro compilador: `policy_prototype/compiler.py` já trata regras,
precedência e locks, mas seus snapshots e aprovações exigem migração antes de uso.
Não importar diretamente a Fase 0 antiga para notícia: ela exige vídeos,
timestamps/preço/divergência de um review. Os validadores legados de forma,
substância e elegância devem ser comparados por gênero, não copiados como pacote.

Para notícia com contrato factual, reutilizar `MKT-RSS`:
`mkt_flow_p0/chatgpt_work_handoff.py:preparar_pacote_completo` e seu protocolo
`docs/CHATGPT_WORK_HANDOFF.md`. A ficha complementar registra contexto e revisão;
não substitui o contrato Source/Claim nem autentica a captura. Integração da ficha
com esse handoff permanece pendente; o artigo 9711 ainda não foi exportado por ele.

O GATE-REUSE-001 existente foi executado para a proposta de ampliar PR #42 com
novo compilador/orquestrador: `editorial/reuse-review.result.json` registra
BLOQUEADO. Não ampliar esse mecanismo até comprovar compatibilidade e consumidores.
A conciliação documental e o uso supervisionado de evidências já autorizados
prosseguem sem criar novo motor ou remover os controles existentes.

O arquivo `editorial/9711.json` demonstra o formato e o estado incompleto real;
copiá-lo exige trocar ID, conteúdo, fontes, hashes e decisões, nunca herdar aceite.

## Execução, com evidência por etapa

1. **Pauta/apuração:** pesquisar a origem primária, perspectivas independentes
   pertinentes e condições brasileiras. Identificar comunicado republicado: dois
   domínios ou duas páginas do mesmo fornecedor não são confirmação independente.
   Não impor número universal de fontes. Quando não houver confirmação, registrar
   busca realizada e lacuna; omitir afirmação não essencial ou limitar a pauta.
2. **Ficha de evidências:** cada alegação central tem id, texto, source_ids,
   trecho/paráfrase de sustentação, essential e PASS/FAIL/UNKNOWN. Registrar URL,
   editor, tipo e data efetiva da consulta. Uma URL sozinha não comprova a alegação.
   Reutilizar IDs Source/Claim quando já houver contrato factual; não migrar enum.
3. **Redação:** usar a ficha e responder à pergunta com explicações próprias,
   situações de uso, limitações e alternativas sustentadas. Distinguir orientação
   editorial, experiência própria e informação de terceiros. Não preencher lacunas
   com suposições. Notícias antigas conservam a data do fato. Evergreen registra
   manutenção, informações voláteis e gatilhos, sem urgência ou data fictícias.
4. **Revisão em contexto separado:** entregar ao revisor diretrizes, texto,
   fontes e ficha; excluir elogios/autodeclarações de qualidade do redator.
   Ele deve conferir sustentação, contribuição, Brasil, gênero, clareza, SEO
   honesto, atribuição, direitos, disclosure e apresentação. Informar arquivos/
   trechos e correção necessária; PASS exige evidência. Outro agente do mesmo
   modelo não é validação humana nem garantia de independência factual.
5. **Correção e verificação:** uma revisão completa e uma rodada de correções são
   o padrão inicial. Reabrir somente problemas materiais ou fatos alterados.
   Persistindo falha essencial, manter incompleto e indicar menor ação útil.
   Após qualquer alteração do payload, recalcular hash e obter revisão/aceite da
   nova versão. Não trocar o hash de uma revisão antiga para fazê-la passar.
6. **Entrega:** executar o verificador abaixo, preservar gates factuais existentes
   e só então declarar situação editorial. Nesta sessão e nas entregas seguintes, rascunhos incompletos não são apresentados
   como entrega nem enviados ao WordPress pelo fluxo normal. Atualizações dos quatro
   rascunhos existentes são correções de remediação, não entrega editorial.
   Conferir campos após escrita. Publicação e agendamento exigem autorização
   específica da versão e conferência pública após execução.

## Instrução reutilizável ao revisor

> Leia as diretrizes indicadas na ficha e confira seus hashes. Revise esta versão
> do texto confrontando as fontes disponíveis, não a autodeclaração do redator.
> Para cada critério de CHECKS em scripts/validate_editorial_package.py, registre
> PASS, FAIL, UNKNOWN ou NA com evidência localizada. NA exige justificativa e
> não serve para fatos, contribuição, atribuição, direitos ou apresentação. Procure especialmente
> resumo disfarçado de artigo, fontes que repetem o mesmo comunicado, promessa
> não atendida e disponibilidade brasileira presumida. Não invente testes nem
> conferência visual. Retorne problemas e correções por prioridade, o SHA-256
> revisado e referência real desta execução. Não publique nem aceite pelo humano.

O coordenador usa subagente quando disponível e autorizado; sem ele, registra
revisão da mesma sessão e mantém pendente a revisão separada. Não simular execução.
Pesquisadores paralelos são opcionais para perguntas independentes; não criar
equipe fixa numerosa nem contratar APIs para aplicar este procedimento.

## Ficha, hashes e verificador

`payload` contém título, corpo Gutenberg, autoria, gênero/durabilidade, resumo,
categoria/slug, pergunta, contribuição, Brasil, fontes, alegações, lacunas,
diretrizes e imagem (origem, licença, crédito, alt, media_id e versão/hash do
arquivo quando disponível). Imagem e apresentação sem conferência são UNKNOWN.
O hash cobre o payload inteiro, em JSON UTF-8 canônico (chaves ordenadas,
ensure_ascii=False, separators=(",", ":")); não é contagem de palavras.
Revisões e aceite ficam fora do payload e apontam para esse hash.

Evergreen usa maintenance com owner, last_checked, next_review, reason, triggers
e volatile_information. A revisão tem prazo justificado; não cria agendamento
automaticamente. Imagem ausente exige decisão humana com justificativa, avaliada
em rights/presentation; nunca inventar aprovação.

```bash
python scripts/validate_editorial_package.py editorial/9711.json
python scripts/validate_editorial_package.py editorial/9711.json --require-ready
python -m unittest discover -s tests -p 'test_editorial_package.py' -v
```

O primeiro comando aceita ficha incompleta válida e enumera pendências. O segundo
retorna 1 quando falta prontidão; JSON/hash inválido retorna 2. READY_RECORD apenas
indica registros completos: não autentica fatos, direitos, identidade ou aceite.
Não envia nada à rede. Este verificador ainda não está conectado aos publicadores
MKT-RSS/CPT ou ao servidor MCP: não alegar bloqueio técnico global. Nesta sessão,
a coordenação deve executá-lo antes de declarar prontidão ou pedir publicação.

## Medição e limites

Registrar tempo real por etapa quando medido, correções factuais, intervenções,
revisões e custos adicionais. Ausência de medição é null, não zero. Não prometer
artigos/dia, Discover ou AdSense. Sem percentual único inventado; mostrar marcos
comprovados. GitHub Actions não é necessário ao procedimento supervisionado.

Inspirações de arquitetura, não dependências instaladas:
- https://github.com/stanford-oval/storm — perguntas/perspectivas antes da redação.
- https://github.com/assafelovic/gpt-researcher/tree/main/multi_agents — papéis separados.
- https://www.anthropic.com/research/building-effective-agents — avaliação e correção.
- https://github.com/publishpress/publishpress-checklists — verificações de requisitos.

Complemento Discover/AdSense/evergreen: ConexoTech_Padrao_Editorial_e_3_Pilotos.md,
Library libfile_0713eb9cf760819180285bf5f97412e1. Houve remediação documental em
30/10; consultar a versão atual antes de reutilizar. Não substitui o DNA canônico
nem demonstra integração automática dos consumidores.




## Controle de entrega — correção de 29/10/2026

Qualidade determina a entrega; urgência e quantidade não dispensam etapas.
Usar editorial-workflow/2. Para apresentar o texto ao humano, executar
`--require-editorial-ready`: dispensa somente aceite humano e requer o restante
do processo concluído, incluindo apresentação no tema em computador e celular.
Para declarar pronto para publicação, executar `--require-ready` com aceite
da versão e autorização pertinente. Não simular aceite para satisfazer o programa.

Cada artigo registra demanda pesquisada (ou ausência de dados), decisão, fontes,
claims, imagens, sete etapas, manutenção evergreen e revisão separada. Dados não
obtidos não se convertem em volume zero nem tendência comprovada. Revisão histórica
é arquivada; mudar payload, imagem, metadados ou diretriz invalida o hash e exige
reconferência. Decisões reconstituídas após um erro são rotuladas como remediação;
nunca backdate como decisão anterior à redação.

O gate protege apenas os caminhos que o invocam. O MCP externo continua aceitando
chamadas diretas; este repositório não controla suas permissões. Não declarar
bloqueio global, implantação ou correção do servidor por alteração deste arquivo.
Autenticação MCP e sessão de navegador são independentes. Sem prévia autenticada,
presentation permanece UNKNOWN e a entrega fica bloqueada.

### Preparação de requisição WordPress com gate

O mesmo verificador oferece `--wordpress-request --wordpress-snapshot PATH`.
Só emite proposta de posts.update com status draft após prontidão editorial v2
e correspondência exata com snapshot fornecido. Não efetua rede nem concede
user_confirmed. Snapshot antigo não é leitura autenticada atual; recuperar antes
da operação e verificar após salvar. Esta preparação não bloqueia chamadas
diretas ao MCP externo. Falha do gate não autoriza contorno para entrega; somente
remediação explicitamente solicitada dos rascunhos existentes é registrada à parte.

## Remediação e evidência localizada — 30/10/2026

Incidente: READY_RECORD nos quatro pacotes não impediu promessa incompleta,
comparação superficial nem links pouco pertinentes. PASS genérico satisfazia o
contrato estrutural; chamadas MCP diretas permaneciam fora dele. O painel também
usou um Android antigo. Ver editorial/remediation-2026-10-30.json.

Antes da liberação, payload.substantive_review usa editorial-substance/1:

- article_format: guia, comparativo, review, noticia, analise ou oferta; conferir coerência com o gênero.
- content_sha256: hash dos bytes UTF-8 exatos do corpo; status PASS somente após revisão.
- checks: promise, reader_outcome, repetition, terminology; procedure em guia,
  comparison em comparativo/review, mechanism_context em notícia/análise.
  Cada critério traz status, reason e excerpt literal no texto normalizado.
  procedure inclui action_excerpt, expected_result_excerpt e
  failure_or_reversal_excerpt. Reversão impossível precisa ser explicada.
- related_articles: exatamente três objetos com url, title, scope internal/external,
  relation específica, target_status published, checked_at, target_evidence e
  status PASS. URL presente no corpo, distinta. A relevância deve ser julgada com
  evidência; o programa não a deduz do domínio nem de uma autodeclaração.

O CLI e a API evaluate aplicam essa conferência por padrão, inclusive na preparação
WordPress. require_substantive=False é auditoria histórica e acrescenta bloqueio
de prontidão; nunca é rota de liberação. Schema v1 requer migração para prontidão. Source/Claim/EditorialContract 1.0 preservados.

Ajuste de título, navegação ou fonte exige revisar o sentido atingido.
“Corpo preservado” não decide se os links são pertinentes. Não trocar hashes de
revisões antigas para fazer a nova versão passar.

Remediação autorizada de texto existente pode ser salva como draft incompleto,
com snapshot anterior, motivo e readback. Não é entrega pronta. Alteração
substancial invalida aceite/agendamento anterior; registrar os horários retirados.
Não reagendar sem aceite da nova versão. Registro operacional fica fora da matéria;
não acrescentar metodologia pública à notícia por padrão.

Painel e fichas guardam hash do corpo, origem e instante da leitura; mudança da
origem exige atualização da cópia ou aviso de desatualização. Painel privado não
publica artigos no WordPress. Três externos não são apresentados como retenção interna.

Limites: servidor MCP/WordPress não recebeu bloqueio novo. Este PR não está
integrado à main nem aos outros publicadores. Documentação não comprova enforcement
global. A revisão semântica permanece uma atividade real, separada do resultado do script.



## Contrato executável atual — 30/10/2026, v2.2

Fichas v2 identificam AGENTS.md, docs/EDITORIAL_DNA_V1.md e
 docs/EDITORIAL_WORKFLOW.md com hashes atuais; outra diretriz isolada não basta.
Revisão e aceite anteriores permanecem históricos quando esses arquivos mudam.
Não renovar apenas seus hashes para obter aprovação: repetir a conferência afetada.

presentation_review é obrigatório: surface wordpress_theme, content_sha256,
 desktop e mobile com status PASS, reference, checked_at e evidence. A revisão de
presentation também exige PASS. Login bloqueado implica pendência. Não inventar
captura, acesso ou recibo. O parser não substitui a conferência visual.

Evidências substantivas não podem ser vazias após normalizar HTML, nem vir de
comentários, script, style, template ou elementos explicitamente ocultos. Leituras
relacionadas precisam de hrefs exatos, distintos, presentes em âncoras do artigo;
URL solta, prefixo ou comentário não contam. CSS externo ainda exige revisão visual.

API pública: wordpress_request(package, snapshot, root) valida o pacote completo
antes de preparar proposta draft. _format_wordpress_request é apenas detalhe
interno; não usar como gate ou transportador. O CLI e essa API não fazem rede.
Consumidores externos ainda precisam integrar o gate; chamadas MCP diretas não
são interceptadas. Até haver integração efetiva, aplicar este procedimento na
coordenação e manter esse limite explícito.

Registros antigos marcados HISTORICAL_SUPERSEDED preservam evidências, sem
revalidar qualidade, agendamento ou apresentação da versão atual. Ver
 docs/EDITORIAL_MECHANISM_FIX_2026-10-30.md e as fichas por ID.


## Prévia técnica controlada — 30/10/2026

A entrada assinada admite intenção stage somente para draft técnico privado,
para eliminar a dependência circular entre criar a prévia e conferir o tema.
Dispensa apenas apresentação e aceite humano; não dispensa fatos, substância,
direitos, imagem ou revisão separada dos demais critérios. A lacuna dispensável
é exclusivamente theme_review_pending. Não contar stage como entrega editorial.
Draft entregue e publicação continuam exigindo os gates completos pertinentes.
Fluxo, limites e impacto do MU-plugin: docs/EDITORIAL_WRITE_ENFORCEMENT_2026-10-30.md.
O código preparado não é bloqueio instalado no WordPress.
