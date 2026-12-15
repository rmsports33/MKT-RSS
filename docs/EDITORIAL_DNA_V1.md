# DNA Editorial — seleção reconciliada v2.2

Revisão normativa de 29/10, com correção de mecanismo em 30/10/2026. O nome do arquivo foi preservado para manter
referências existentes. Adoção nesta branch e nesta sessão; merge e migração dos
consumidores são estados separados, sem ativação automática de produção.

## Precedência e uso

O pedido vigente do usuário define escopo/autorização. Este DNA contém a seleção
geral da revisão; instrução histórica não selecionada permanece referência ou
regra especializada, nunca obrigação universal por inferência. Não copiar
exigências de review para notícia nem de escrita acadêmica para guia prático.

Proveniência, decisões de substituição e situação das 38 famílias estão em
[editorial/rules-review.json](../editorial/rules-review.json). O histórico anterior
continua no Git; nenhuma fonte do projeto antigo foi apagada.

Não são 54 etapas para repetir por artigo: são normas de referência, aplicadas
conforme gênero/risco. O roteiro curto é pauta → apuração → ficha → texto → revisão
→ correção → aceite da versão → envio autorizado e confirmação.
O [workflow](EDITORIAL_WORKFLOW.md) orienta a execução; contratos/gates existentes
continuam preservados. Um formulário preenchido não prova que a norma foi cumprida.

## Identidade, apuração e redação

- **ED01 — Utilidade brasileira:** Definir pergunta, público e problema real. Explicar consequência prática no Brasil; requisito, idioma ou disponibilidade desconhecidos devem aparecer como limite, não como fato.
- **ED02 — Contribuição verificável:** Localizar no texto o que acrescenta além do anúncio: orientação, confronto, análise ou método rastreável. Link oficial, número novo e lista de fontes isolados não bastam.
- **ED03 — Decisão antes da versão final:** Após apuração inicial, registrar critérios, ordem justificada, evidências suficientes e conclusão possível. Não redigir para encobrir falta de decisão.
- **ED04 — Fontes e independência:** Buscar origem primária e fontes independentes pertinentes à alegação. Republicações do mesmo comunicado não são confirmações independentes; não impor contagem universal.
- **ED05 — Correspondência factual:** Alegação central ligada a fonte, data e evidência. Separar anúncio, medida de terceiro, experiência própria, inferência e recomendação. UNKNOWN essencial bloqueia liberação.
- **ED06 — Pesquisa com ferramentas:** Pesquisar autonomamente dentro da autorização e das regras de acesso. Evidência pode vir de fonte verificada pelo agente, sem exigir que tudo seja fornecido ou reconfirmado pelo usuário.
- **ED07 — Incerteza e divergência:** Preservar limites, escopo e desacordos reais. Conferir método/região/versão; não inventar divergência nem pedir ao usuário que escolha arbitrariamente qual fato é verdadeiro.
- **ED08 — Experiência e confiança:** Só dizer testado/medido/usado por nós com prova. Análise documental e primeira impressão devem ser identificadas. A–E é anotação opcional, não nota automática de verdade.
- **ED09 — Não invenção:** Não fabricar preços, especificações, entrevistas, fontes, citações, estatísticas, urgência, prova social ou testes. Dados derivados exigem entradas, cálculo e limites explícitos.
- **ED10 — Atribuição e autoria:** Reinaldo Mendes é responsável humano quando assumir e revisar a versão; não presumir aceite por assinar metadado. Atribuir terceiros com precisão, sem repetir ressalva robótica em cada frase.
- **ED11 — Estrutura por gênero:** Notícia: fato/data/afetados; guia: objetivo/passos/limites; comparativo: critérios equivalentes; análise: evidências/inferências; oferta: condições atuais; teste próprio: método real.
- **ED12 — Extensão e estilo:** Comprimento proporcional à pergunta e às evidências. Português brasileiro claro, progressão e parágrafos com função; sem mínimo editorial universal, enchimento, conclusão repetida ou H2-pergunta obrigatório.
- **ED13 — Título e promessa:** Título específico e honesto, cuja promessa o corpo entrega. Não fabricar novidade, data, preço-limite, indignação ou curiosidade por omissão.
- **ED14 — Metadados e semântica:** Título, resumo, slug, entidade e hierarquia coerentes. Limites de caracteres herdados são restrições do consumidor, não mandamentos Google. FAQ/tabelas/schema só quando pertinentes e verdadeiros.

## Atualidade, comércio e direitos

- **ED15 — Dados voláteis:** Preço, cupom, disponibilidade, software e políticas recebem origem/data/região e revalidação proporcional ao risco, especialmente antes de publicar/recomendar. Não há validade universal de sete dias.
- **ED16 — Oferta e desconto:** Registrar produto, vendedor, condições, captura e evidência da comparação. Não assumir desconto real do preço de referência da loja nem prometer cupom não confirmado.
- **ED17 — Afiliados e identificação:** Usar somente link legítimo fornecido/autorizado; não inventar ou alterar Link Especial. Identificar conexão comercial de modo claro e visível; conferir renderização, sem presumir que o tema já fez isso. Esta revisão não autoriza extração automatizada do Mercado Livre nem altera restrições de acesso de plataformas.
- **ED18 — Independência editorial:** Comissão, patrocínio, fabricante ou potencial de conversão não determinam nota/veredito. Publicidade identificada fica distinta de recomendação editorial; registrar conflitos e origem de amostra quando existirem.
- **ED19 — Imagem e direitos:** Registrar arquivo/origem/autor/licença/crédito e conferir o ativo. Press-kit e crédito não provam permissão por si. Aceitar fonte própria, oficial ou banco compatível; ilustração não se apresenta como prova.
- **ED20 — Imagem e apresentação:** Verificar pertinência, corte, nitidez e móvel. Para capa visando Discover preferir largura ≥1200px e enquadramento adequado; não exigir três imagens ou ampliar artificialmente. Alt útil no contexto; decorativa pode ter alt vazio.
- **ED21 — Vídeo e transcrição:** Vídeo é opcional conforme pauta. Conteúdo efetivamente usado precisa de acesso autorizado, correspondência com produto/versão, atribuição e timestamp conferido quando aplicável; oEmbed não prova conteúdo.
- **ED22 — Evergreen:** Escolher pergunta recorrente; separar gênero de durabilidade; conferir artigo existente antes de duplicar. Registrar responsável, última conferência, próxima revisão justificada, partes voláteis e gatilhos.
- **ED23 — Datas e correções:** Datas refletem eventos reais. Correção factual material recebe nota visível com o que mudou; atualização não se disfarça de lançamento. Preservar histórico; preço histórico e atual devem ser claramente distinguidos.

## Qualidade, busca e responsabilidade

- **ED24 — Revisão substantiva:** Revisar fatos, contribuição, contexto brasileiro, forma, clareza, atribuição, direitos, disclosure e apresentação. Corrigir por materialidade; falha essencial não é compensada por média/score.
- **ED25 — Revisão separada e humana:** Usar contexto separado quando disponível/autorizado e declarar quem revisou. Outro agente não é outro humano nem certificação independente. Aceite humano vinculado à versão; alterações relevantes invalidam o aceite.
- **ED26 — Automação transparente:** IA pode auxiliar apuração/redação/revisão, com verificação e responsabilidade humana. Explicar o processo quando relevante à confiança; não inventar biografia, experiência ou autoria para parecer humano.
- **ED27 — Discover e AdSense:** Elegibilidade, distribuição, aprovação do site e aceite editorial são estados distintos. Não prometer tráfego ou monetização, nem criar selo aprovado pelo Google a partir de checklist interno.
- **ED28 — SEO e busca por IA:** Aplicar fundamentos técnicos, acesso, conteúdo útil e entidades claras. Não exigir llms.txt, resposta de 40–80 palavras ou artifícios AEO/GEO para Google; conclusões sobre outros serviços exigem evidência própria.
- **ED29 — Sem manipulação em escala:** Não produzir páginas em massa sem valor, links/menções artificiais, prova social falsa ou distribuição invasiva. Nenhum porte de site é declarado automaticamente isento de políticas.
- **ED30 — Direitos e alegações legais:** Não declarar paráfrase automaticamente lícita nem toda IA proibida por lei. Conferir condições e jurisdição quando necessárias; não tratar cláusula histórica como parecer atual. Falta de permissão não é resolvida por crédito.
- **ED31 — Pesquisa de concorrentes:** Usar outros veículos para descobrir perguntas, critérios, alternativas e evidências; retornar às fontes originais pertinentes. Não copiar frases/estrutura distintiva, usar consenso aparente como prova ou assumir teste alheio.
- **ED32 — Revisão proporcional:** Começar com uma revisão completa e correção focada; repetir somente quando persistir problema material. Não exigir auditorias acadêmicas por seção ou número fixo de ciclos para toda notícia.
- **ED33 — Gêneros comerciais e técnicas:** PAS/FAB/AIDA/4Us são opcionais, subordinados ao leitor e à evidência. CTA, notas, prós/contras e rankings não são universais; não inventar defeito ou vantagem para preencher formato.
- **ED34 — Leitura pública e confiança:** Autor, contato, transparência, navegação e dados estruturados coerentes são verificações do site. Identificar lacuna técnica separada da redação; nenhuma pontuação valida o conjunto sozinha.

## Operação e continuidade

- **OP01 — Reuso e fonte canônica:** Consultar inventário, branches e consumidores antes de novo mecanismo. Reusar GATE-REUSE e componentes existentes; regras do registro são a seleção geral para consumidores desta revisão.
- **OP02 — Escopos e precedência:** Solicitação vigente e segurança aplicável prevalecem; DNA e decisões desta revisão orientam conteúdo geral. Legado tem valor histórico/especializado, sem reativação por palavra permanente.
- **OP03 — Evidência de execução:** Distinguir documento, código, teste, integração e operação. Não transformar enum, existência de arquivo, PASS/SEM_ALERTAS ou relatório histórico em execução atual.
- **OP04 — Autorizações:** Continuar trabalho seguro já autorizado; não pedir a mesma aprovação novamente. Merge, deploy, escrita remota/publicação e custos dependem do escopo autorizado. Draft criado não é aceite de publicação.
- **OP05 — Publicação e duplicação:** Reutilizar ID; após timeout verificar antes de reenviar. Consultar campos/status após salvar e conferir página após publicar. Notícia/post e comparativo/CPT mantêm contratos próprios.
- **OP06 — Nuvem e custo:** Priorizar nuvem, ferramentas disponíveis e ausência de gastos adicionais. Limite gratuito não é garantia permanente; Windows, servidor ou nova API não são pressupostos de produção.
- **OP07 — Segredos e transporte:** Usar mecanismos autorizados sem expor valores. Autenticação WordPress MCP existente não exige senha de aplicativo por inferência. Transporte seguro é obrigatório quando necessário; não restaurar FTP simples do legado.
- **OP08 — Segurança e recuperação:** Ler antes de editar, preservar alterações alheias e histórico, prever recuperação. Dry-run não aplica efeitos. Não sobrescrever produção automaticamente só por divergência de hash; verificar causa e autorização.
- **OP09 — Memória e continuidade:** GitHub registra código/tarefas; Drive V3 mantém seu papel documental. Índice/resumo não recupera por si os 349 documentos. Checkpoints compactos por marco, sem supor memória automática entre sessões.
- **OP10 — Concorrência:** Paralelismo depende de autorização e isolamento de arquivos/tarefas; uma sessão única não é regra universal. Timestamps reais e responsabilidade identificada, sem inventar outro revisor.
- **OP11 — Testes proporcionais:** Testar alteração executável relevante com casos positivos/negativos, especialmente falsos sucessos. Não testar só contador nem repetir suíte sem mudança/risco; revisão documental não certifica fatos.
- **OP12 — Medição real:** Medir tempo até artigo aprovado, retrabalho, falhas e intervenções quando observados. Metas de CTR/conversão/volume não são resultados nem requisitos para liberar artigo.
- **OP13 — Cache e frescor:** Reusar pesquisa identificada com origem/data/escopo; prazo de cache segue volatilidade. Cache de 24h não serve como confirmação automática de oferta atual.
- **OP14 — Isolamento de módulos:** Acadêmico, protótipo, worker sintético, painel simulado e laboratório não viram produção editorial por nome. Manter legado até decisão sobre consumidores; não ativar tudo para concluir a revisão.

## Produção editorial supervisionada

Fatos, contribuição, Brasil, gênero, clareza, SEO honesto, atribuição, direitos,
disclosure e apresentação são os dez eixos de revisão. Marcar não aplicável só
com justificativa; não usar score para encobrir falha essencial.

Rascunho criado, pronto editorialmente e publicado são estados distintos.
`READY_RECORD` e hashes conferem registros, não autenticidade ou aceite humano.
O artigo 9711 continua incompleto. Esta revisão de regras não é aceite editorial
do artigo nem autorização de publicação. Trabalho de apuração já autorizado pode prosseguir.

O [registro de revisão](REGRAS_REVISADAS_2026-10-29.md) explica a seleção e as
referências externas consultadas. Não promete Discover, AdSense ou volume diário.

## Complemento vinculante de entrega — 29/10/2026

Qualidade é o critério de conclusão, antes de prazo e volume. Apresentar texto
para aceite somente após processo editorial completo e conferência visual real.
Registrar remediação como remediação; não inventar cumprimento anterior. Exigir
ao menos uma foto pertinente por artigo conforme determinação do usuário.
Versão editorial-workflow/2 separa prontidão para apresentação de aceite humano
e autorização de publicação. Toda mudança relevante invalida registros anteriores.

## Correção de qualidade — 30/10/2026

Complemento novo solicitado após os textos genéricos. Não é cumprimento retroativo
de revisões anteriores. Aplica-se também à redação direta no Work.

- **ED35 — Promessa no corpo:** apontar o trecho que entrega título e subtítulos.
  Consultar manual exige indicar qual campo procurar e como a resposta muda a decisão.
- **ED36 — Procedimento utilizável:** localizar ação, resultado esperado e próximo
  passo na falha ou reversão pertinente. Exemplo hipotético deve ser identificado.
  Nunca inventar teste, menu, medição ou reversibilidade de exclusão.
- **ED37 — Comparação e mecanismo:** aplicar critérios às alternativas em comparativos;
  explicar acontecimento, mecanismo e consequência em notícia/análise, com fonte.
  Definições soltas e lista de nomes não bastam; tabela não é obrigação universal.
- **ED38 — Densidade e termos:** cada parágrafo acrescenta informação ou ação.
  Reunir ressalvas repetidas sem omitir limites materiais. Explicar siglas e
  dimensões necessárias à decisão. Não impor mínimo universal de palavras.
- **ED39 — Leituras pertinentes:** três destinos com relação individual justificada,
  acesso e título conferidos. Priorizar internos publicados; externo identificado
  não comprova retenção interna. Não preencher quota com lista padrão ou tema
  apenas vagamente tecnológico. Destino em rascunho bloqueia liberação; falta de
  três destinos pertinentes deve aparecer como lacuna.
- **ED40 — Identidade e versão:** ID WordPress/Library/Site e hash do corpo definem
  a versão. Painel mostra origem e data do snapshot; título parecido não comprova
  atualidade. Não usar Android antigo para julgar ou exibir o atual.

PASS substantivo exige decisão, motivo e trecho localizável. O verificador
confere correspondência e registros; não decide verdade, qualidade ou relevância
sozinho. Revisão separada real e aceite humano continuam necessários. O complemento
reduz o risco quando aplicado; não promete impossibilidade de recorrência.



## Aplicação do mecanismo — v2.2, 30/10/2026

ED24/ED25: apresentação é obrigatória para entrega, nunca NA. A ficha v2 inclui
presentation_review com surface wordpress_theme, hash do corpo e recibos desktop
 e mobile (status, reference, checked_at, evidence). Painel ou HTML isolado não
substitui o tema. Recibo declarado não autentica execução; o revisor deve conferi-lo.

ED19/ED20: a foto pertinente continua obrigatória por pedido do usuário. Elemento
secundário decorativo pode ter role decorative e alt vazio; isso não dispensa foto,
licença ou inspeção, nem torna decorativa uma imagem que comunica informação.

OP02/OP03: relatórios antigos valem apenas para seus hashes e instantes. Se marcados
HISTORICAL_SUPERSEDED, não servem como prontidão nem autorização atual. Registros
atuais estão nas fichas por ID e no relatório de mecanismo de 30/10.

O schema editorial-workflow/1 fica restrito à migração/auditoria. API e CLI usam
conferência substantiva por padrão; desativá-la bloqueia prontidão. A preparação
WordPress pública recebe pacote completo e aplica os gates. Função interna de
formatação não é ponto de liberação. Nenhuma dessas mudanças instala bloqueio no
servidor MCP ou autoriza contorno direto para entregar artigo incompleto.


## Prévia técnica controlada — 30/10/2026

A entrada assinada admite intenção stage somente para draft técnico privado,
para eliminar a dependência circular entre criar a prévia e conferir o tema.
Dispensa apenas apresentação e aceite humano; não dispensa fatos, substância,
direitos, imagem ou revisão separada dos demais critérios. A lacuna dispensável
é exclusivamente theme_review_pending. Não contar stage como entrega editorial.
Draft entregue e publicação continuam exigindo os gates completos pertinentes.
Fluxo, limites e impacto do MU-plugin: docs/EDITORIAL_WRITE_ENFORCEMENT_2026-10-30.md.
O código preparado não é bloqueio instalado no WordPress.
