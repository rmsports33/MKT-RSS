# Memória do Projeto — MKT-RSS / MDA AUTO

## Credencial do Gate — localização verificada em 28/12/2026

- `CONEXO_EDITORIAL_GATE_KEY` está no `.env` da raiz do repositório (64 bytes; arquivo ignorado pelo Git), não em `~/.conexotech.env`, `.env.bak` nem nas variáveis de processo/usuário.
- As CLIs de intake carregam o `.env` da raiz (e o cofre central, se existir) com `override=False`, sem sobrescrever variável já exportada.
- Nunca copiar o valor da chave para documentos, código, logs ou respostas de sessão: registrar apenas que ela existe no `.env` e conferir o tamanho em bytes (≥32).

## Política de economia de execução — decisão do proprietário, 13/11/2026 (precedência alta)

- **GitHub Actions não é executor padrão** de auditorias, testes, provas pontuais, reconciliações ou revisão editorial. A franquia de Actions está pressionada antes de completar o mês: priorizar WordPress MCP, HTTP/Turso existente (somente leitura quando apropriado), navegador em nuvem, execução isolada e documentos no Drive.
- Reutilizar ferramentas já conectadas e não substituir Actions por outras franquias pequenas ou serviços pagos. Não abrir issues-gatilho nem criar workflows para simples testes. Testes completos/CI apenas sob demanda e com justificativa; para pequenas correções, executar testes focados sem Actions.
- Preservar produção, Gate, versões, limites editoriais e segredos. Nunca inventar resultados de testes ou afirmar persistência real sem readback autenticado.
- **Exceções mantidas:** coleta editorial diária MKT-RSS e, no site legado, verificação de frescor dos preços publicados e backup verificável do workspace. Essas agendas só podem ser retiradas após substituto comprovado e avaliação do risco.
- Alterações no código podem continuar versionadas no GitHub quando necessário, agrupadas e sem PRs/merges/testes repetitivos. Desencorajar CI em push/PR rotineiro; evitar Workflows automáticos de suporte e rotinas que se autoencadeiam.
- Quando uma execução indispensável exigir Actions, registrar motivo, escopo, limite e resultado; remover fluxos pontuais depois e não ativar novos agendamentos por padrão.


## Autorização de engenharia e execução proporcional — precedência 12/11/2026

- O proprietário autorizou expressamente enviar os commits 75e6c8f/ad898a2 ao PR97 e concluir as pendências; dispensou novos pedidos rotineiros de aprovação para push, merge e deploy neste trabalho. A origem é a instrução vigente do usuário, não este arquivo.
- Não usar protocolos de coordenação como motivo para interromper correções já autorizadas. Preservar alterações preexistentes, rastreabilidade e recuperação proporcional ao impacto.
- Reutilizar resultados válidos: não repetir suítes, diagnósticos ou chamadas IA sem mudança, falha concreta ou evidência ainda necessária. Após uma correção específica, testar a fronteira afetada; o CI automático conserva seu papel normal.
- Falha de crítica assistida não autoriza publicar nem exige descartar/regenerar o texto. Preservar a versão, registrar código seguro e permitir rascunho pendente pelo caminho existente; nenhuma falha vira PASS.
- Esta autorização de engenharia não inventa revisão factual, licença, observação visual nem aceite de um artigo específico. Não publicar artigos pendentes nem ativar gastos ou serviços por inferência.

## Desenvolvimento substantivo — precedência 10/11/2026

- Online, importar artigo pendente inclui planejamento, adaptação e crítica pelo
  provedor existente automaticamente. `--adapt-editorial` força nova adaptação;
  não é requisito de execução dos módulos. `--offline` preserva o insumo e registra
  as pendências; não inventa redação, voz aplicada ou aprovação.
- RSS prepara briefing quando necessário e critica o texto final, incluindo
  atribuição e links, com até duas redações. Falha de provedor permanece pendente.
- Briefing define leitor, necessidade, recorte, contribuição e limites. Avaliação
  substantiva exige justificativa e trechos literais vinculados ao texto e briefing;
  PROMPT_APPLIED isolado não aprova qualidade. Crítica pode usar o mesmo modelo:
  declarar revisão assistida, nunca independência ou aceite humano inexistentes.
- Adaptação feita por Codex/ChatGPT pode usar ASSISTED_ADAPTED com hash do conteúdo;
  nunca usar HUMAN_ADAPTED para personificar o proprietário nem alegar chamada de
  system prompt externo que não ocorreu. Edição invalida a avaliação textual.
- Aplicar links internos somente quando acrescentarem contexto real e estiverem
  publicados; não existe quota mínima ou máxima. Links presentes sem verificação
  continuam pendentes.
- No workflow manual, github.sha fixa o código da própria execução e evita rodar
  um snapshot antigo depois de corrigir o motor. Não ativa cron nem publicação.
- Critério técnico não certifica fatos nem padrão acima da média. Artigo final e
  recibo da versão continuam necessários para revisão do proprietário.

## Gate editorial obrigatorio — 10/11/2026

- Toda rota de geração/importação passa pelo mesmo módulo de prontidão. Aplicar a identidade não pode ser inferido do nome da marca nos metadados.
- O gerador MKT-RSS registra hashes do DNA e do prompt. Importações aceitam prova verificável de outro provedor ou atestado humano vinculado ao hash do Markdown; sem prova, recebem `persona_editorial_nao_aplicada` e não podem ser declaradas completas para revisão.
- Toda execução produz lista de módulos, manifesto por versão e status de conclusão. `EXECUTED` não significa `PASS`; mudanças no conteúdo invalidam o recibo anterior.
- Apresentar ao proprietário o artigo completo e o manifesto correspondente; nunca perguntar se os módulos devem ser usados. A revisão humana do conteúdo e a autorização de publicação continuam separadas.
- Detalhes: `docs/EDITORIAL_ORCHESTRATION_GATE_20261110.md`.

## Contexto brasileiro em pauta global - 08/12/2026

- Em todo artigo sobre assunto sem vertente brasileira direta, procurar temas semelhantes já cobertos no Brasil ou prognósticos/dados sobre o tema para o Brasil, sempre com fonte rastreável; nunca inventar contexto local.
- Se não houver material brasileiro, justificar explicitamente o recorte global. A prontidão editorial registra `contexto_brasileiro_nao_avaliado` quando o texto não menciona o Brasil.
- A pesquisa complementar por RSS (`CONEXO_RSS_RESEARCH_FEEDS=1`) fornece candidatos de outras fontes; candidatos continuam não verificados e exigem apuração.

## Contrato de gênero Review v1 - 11/12/2026

- Reviews seguem `conexo-os/docs/CONTRATO_REVIEW_V1.md`, aceito pelo proprietário em 11/12/2026: análise documental (ficha oficial do fabricante + vídeo-review aprovado por humano), frase de método no topo, nota pública 0-10, índice interno de prontidão 0-100 (nunca exibido), até 3 links internos relevantes, MKT-RSS como executor canônico e proveniência completa por versão.
- Sem ficha oficial ou sem vídeo aprovado, o artigo não se chama review: é ficha técnica ou guia.
- Critério do proprietário (11/12/2026): quando houver mais de um vídeo-review candidato aprovado, usar sempre o de **maior número de visualizações** para o produto.

## Precedencia do usuario - 08/11/2026

MKT-RSS e o motor completo e unico publicador do fluxo RSS. ChatGPT e apoio opcional: nao exigir conversa, sessao Work ou servico Conexo OS em execucao para operar. O validador Conexo OS fixado por hash continua dependencia de codigo, nao outro publicador. Uma identidade WordPress de editor de servico MKT-RSS basta; revisao e aprovacao humanas continuam independentes e vinculadas a versao. Contrato preparado: `docs/MKT_PRIMARY_PUBLISHER_20261108.md`. Instalacao/configuracao real e aprovacao de artigo sao etapas distintas da integracao de codigo.

`--handoff-only --handoff-dir` bloqueia escrita remota mesmo com flags de rascunho ativas. Pacotes mantem revisao humana pendente; `--research-context` nao aprova conteudo. Preservar pesquisa gratuita de imagens, proveniencia e validacao de direitos; imagem extraida do RSS nao autoriza reutilizacao.

## Decisões vigentes e precedência — 05–06/11/2026

- **MKT-RSS é motor editorial completo**, não mero alimentador RSS: preservar coleta, filtros, pesquisa/insumos de fontes complementares, redação Groq Free ou outro provedor autorizado, DNA ConexoTech, SEO, mídias com direitos verificados, pacote com hash, links relacionados e criação de rascunhos privados. ChatGPT-first é o colaborador de apuração/revisão, não o substituto obrigatório do MKT-RSS. O WordPress REST/MCP também pode operar diretamente uma pauta sem exigir que Python esteja ativo.
- **Um só fluxo de evidências e publicação**, com o MKT-RSS como executor canônico e publicador; ChatGPT/Work e OpenCode são apoio/prévia e nunca publicam direto (D4, Fase 0). Um escritor por artigo/versão, idempotência e readback. Proibição de publicar automaticamente sem aprovação factual/substantiva e aceite explícito; `PENDING_HUMAN_REVIEW` jamais é autorização.
- **Funcionamento antes de burocracia desnecessária:** rascunhos privados e edição supervisionada não dependem de staging, SFTP, HMAC, migração Native SEO nem novo hosting. Respeitar Gate realmente ativo. Segurança mínima (credenciais, duplicidade, direitos de mídia, revisão humana para publicação) permanece inegociável. Rank Math vigente até homologação de substituição.
- **Produtividade:** reutilizar ferramentas testadas, desenvolver só pendências, demonstrar uma funcionalidade antes de ampliar; cloud-first, sem PowerShell obrigatório, sem cartão/custos extras. Não abrir novos executores ou auditorias extensas sem necessidade concreta.
- **Situação comprovada em 06/11:** RSS real → Groq Free → pacote → draft WordPress #9769 com readback, mas artigo ainda superficial, sem imagem/links internos e com uma fonte. A branch `feat/editorial-dna-multisource-20261105` contém avaliação de prontidão, pesquisa multifonte via contexto identificado e seleção opcional de links publicados do WP. **Esta branch não foi mesclada à master**; workflow manual pinado a SHA auditado e coleta diária `daily.yml` opera somente `--queue-only`, sem Groq nem WP.
- A nota editorial é proporcional ao gênero, não uma contagem fixa universal. Rascunhos podem seguir como candidatos pendentes; somente artigos com fatos verificados, direitos de mídia, revisão e autorização da versão entram na publicação. Expor somente manifesto seguro no Actions público; nunca artigo não revisado, credenciais ou claims.
- Fonte central: `rmsports33/conexo-os:main/AGENTS.md` (padrão unificado) e `docs/EDITORIAL_DNA_V1.md`. Corrigir regras antigas divergentes em vez de criar duas arquiteturas.

## Regra durável de execução editorial — 03/11/2026

**ChatGPT-first com WordPress REST/MCP é uma via supervisionada preferencial, não um executor exclusivo.** O MKT-RSS permanece o motor completo da automação RSS. O WordPress autenticado cria/edita rascunhos e publica/agenda artigos supervisionados. NÃO pedir executor Python permanente, Windows/PowerShell, OpenCode, GitHub Actions, Vercel, novo hosting ou Hostinger MCP como pré-requisito. O Python deste repositório é componente opcional de RSS/transformação/teste; a flag `CONEXO_RSS_DRAFT_STAGING=1` preparada no PR #39 não define a arquitetura operacional.

**Operação supervisionada ≠ automação estrita:** rascunho não precisa certificação de publicação; publicação exige revisão factual e substantiva, fontes, imagem autorizada, aceite específico da versão e confirmação no WordPress. Gate assinado e SEO nativo v0.5.2 permanecem iniciativa de automação futura, sem bloquear artigos supervisionados enquanto Gate está inativo e Rank Math segue ativo. Não desativar as proteções próprias do transporte assinado para publicar sem revisão.

A divisão Work (operação) / Codex Cloud (engenharia) é temporária para desbloquear a geração e publicação; não é arquitetura permanente de dois sistemas. Não confundir autorização genérica para corrigir com aprovação de artigo. Fonte central: Conexo OS `AGENTS.md` em `main` e plano de unificação PR #46. Registrar mudanças e evidências sem inferir deploy por CI.

## Diretrizes operacionais

- Consultar o [Contrato Operacional](https://github.com/rmsports33/conexo-os/blob/ec190d6b6c62df3235905499ee84eeb75ad9507d/docs/CONTRATO_OPERACIONAL.md), a política de execução e o protocolo de tarefas do núcleo.
- Priorizar entregas do ConexoTech, reaproveitar componentes e evidências e registrar escopo, branch/SHA, critérios, testes, bloqueios e próxima ação na issue/PR.
- Pesquisa de ferramentas é condicional a uma lacuna real. Antes de nova dependência, comparar capacidades existentes e consumidores; não repetir pesquisa em toda tarefa.
- Aplicar o [DNA reconciliado](https://github.com/rmsports33/conexo-os/blob/ec190d6b6c62df3235905499ee84eeb75ad9507d/docs/EDITORIAL_DNA_V1.md): voz inteligente e acessível, estrutura por gênero, fontes rastreáveis e contribuição verificável.
- Reinaldo Mendes é o autor humano; Conexo Insight é voz interna. Não inventar testes, números, preços ou experiências próprias.
- SEM_ALERTAS não comprova factualidade. Preservar o bloqueio de escrita quando o gate factual não estiver integrado.
- Trabalhar em branch isolada, validar proporcionalmente e preservar mudanças preexistentes. Merge, deploy, publicação e custos dependem do escopo autorizado.
- Drive V3 continua oficial; memória não concede autorização. Não ativar publicação ou agendamentos ao aplicar estas diretrizes.

## Precedencia expressa do proprietario - 08/11/2026

O usuario autorizou "Autorizar aprovacao pelo proprietario" para resolver a publicacao do artigo #9768 sem trocar sua autoria nem criar terceiro usuario. RC5 permite o aceite humano explicito do proprietario verificado ID3, vinculado ao snapshot, SEO e evidencias de qualidade. O publicador tecnico MKT-RSS ID4 permanece impedido de aprovar e continua sendo o unico publicador desse fluxo.

Esse modo se registra como review_mode=owner e nao representa revisao independente por outra pessoa. Nao fabricar conferencia visual, fatos, aceite ou assinatura. A tela administrativa exige verificacao humana; texto alterado invalida a aprovacao. HMAC privada, Turso, leitura de confirmacao, reserva por versao e SEO assinado continuam obrigatorios no publicador MKT-RSS do modo owner. A politica anterior de impedir autor=aprovador continua para o modo independent; a excecao autorizada e restrita ao proprietario e exige papel administrativo vigente.

MKT-RSS e o motor prioritario e o publicador; ChatGPT e apoio opcional. Fluxo e evidencias: docs/OWNER_APPROVAL_20261108.md. Nunca transformar um teste verde em aprovacao editorial ou desativar o Gate para publicar.

## Integração MDA AUTO — voz adaptativa, 10/11/2026

- Reutilizar somente os princípios do acervo documental MDA AUTO: função do trecho, progressão, interpretação, contenção da evidência, voz decorrente do argumento, ritmo proporcional e revisão cirúrgica. O sistema acadêmico permanece separado; não criar executor ou personalidade fictícia.
- O adaptador leve mkt_flow_p0/editorial_voice_adapter.py usa os seis campos existentes de briefing sem alterar contrato/hash ou o DNA ConexoTech. writing_instruction injeta uma lente por gênero na geração habitual; o revisor existente avalia progressão e qualidade sem nova chamada. Pode aumentar tokens no prompt já usado.
- Sinais superficiais de estilo são apenas alertas de revisão: não concedem PASS, não certificam fatos e não autorizam publicar. Continuam obrigatórios direitos de imagens, fonte verificada, aprovação humana da versão e Gate Editorial.
- Homologar qualquer ganho real por comparação A/B de artigos completos com fontes idênticas e avaliador humano cego; evitar declarar qualidade acima da média apenas por CI ou avaliação do próprio modelo. Detalhes: docs/EDITORIAL_MDA_ADAPTIVE_VOICE_20261110.md.

## Qualidade MDA: protocolo A/B controlado (10/11/2026)

- Comparar controle (sem instrução adicional MDA) e tratamento (com MDA), mantendo mesmas fontes/briefing/modelo/parâmetros, sem substituir o redator e sem nova chamada obrigatória. O fluxo normal continua com MDA.
- Scripts opcionais de preparação e empacotamento A/B são locais, sem rede; materiais completos não podem ser versionados em GitHub público. Chave A/B fica separada do pacote do avaliador humano.
- Um preflight verde não comprova execução Groq, qualidade nem consentimento de publicação. O avaliador independente deve examinar textos completos, e as falhas factuais não podem ser maquiadas por estilo. Protocolo: docs/EDITORIAL_MDA_AB_CONTROLLED_20261110.md.

## Referência externa de qualidade editorial — 10/11/2026

- O proprietário indicou a análise Canaltech sobre Galaxy S26 FE (04/11/2026) como possível exemplo de boa escrita. Aprendizado: tese explícita, evidência rastreável, consequência prática de cada especificação, trade-offs, perfis de leitor e veredito condicionado aos fatos — **não** reproduzir estrutura ou texto de terceiros nem impor template a todo gênero.
- Não alegar testes, preço atual ou experiência pessoal do ConexoTech sem evidência própria; atribuir medições de terceiros e contextualizar preços por data/mercado/variante. A preferência anterior do proprietário por versões B é observação subjetiva separada do parecer A/B cego e não revela qual foi gerada com MDA.
- Referência e critérios de aplicação: `docs/EDITORIAL_REFERENCE_CANALTECH_S26FE_20261110.md`. Não alterar o Gate, integrar nova persona, criar chamada IA nem homologar qualidade com base apenas nesta preferência.

## Busca de pauta no banco de pautas — precedência Conexo OS

Quando o usuário solicitar busca de pauta no banco de pautas, considerar **todas as possibilidades dentro do Conexo OS**:

1. **Local** — tabela `rss_pautas` no SQLite local (`mkt_flow_p0.db`), gerenciada por `mkt_flow_p0/fila_pautas.py` (estados: DESCOBERTA, SELECIONADA, EM_PRODUCAO, EM_REVISAO, CONCLUIDA, REJEITADA, BLOQUEADA).
2. **Remoto** — tabela `rss_pautas` no Turso remoto via HTTP (quando `TURSO_DATABASE_URL` e `TURSO_AUTH_TOKEN` estão configurados).

Sempre verificar ambas as fontes (local e remoto) antes de afirmar que não há pauta disponível. Não afirmar existência ou ausência de pauta com base em apenas uma das fontes.

## CLÁUSULA PÉTREA — Cadeia completa do MKT-RTS é obrigatória para todo artigo

Todo artigo apresentado como rascunho para o site ConexoTech ou para qualquer rede social futura do Conexo OS **deve ser gerado pelo motor MKT-RSS** para ser considerado um "produto do projeto". Isso significa que deve passar integralmente pela cadeia:

**RSS → extrato de conteúdo → reescritor (Groq/provedor autorizado) → Gate V1 → public_package (intent="stage") → readback WordPress → vínculo WP registrado → readback editorial completo.**

Origem autoral (Fase 1, Contrato Review v1): pauta estruturada → briefing → pacote autoral com proveniência → (Fase 2: review gerado) → Gate V1 → public_package → readback.

**É expressamente proibido:**
- Apresentar como produto do MKT-RSS artigo escrito manualmente, copiado de outra fonte, gerado por outra IA, ou produzido por qualquer caminho que não seja o MKT-RSS.
- Enviar ao WordPress artigo que não carregue a marca de procedência `producer=mkt_rss` e `origin.kind=RSS_LIVE`, `QUEUED_RSS`, `ORIGINAL_TOPIC` ou `PRODUCT_DATA`, com `content_sha256` vinculado ao texto.
- Pular qualquer etapa do Gate V1 (revisão substantiva, recebimentos humanos, aprovação do proprietário).

**Quando o conteúdo for gerado por forma diversa, o agente deve informar explicitamente ao proprietário antes de qualquer decisão**, para que o proprietário saiba lidar com cada caso adequadamente.

Qualquer exceção a esta cláusula requer comunicação prévia e expressa ao proprietário.

## Fase 1 — Origem autoral (Contrato Review v1, decisões D1–D5, 10/12/2026)

- Dois `origin_kind` novos: `ORIGINAL_TOPIC` (tema, sem produto) e `PRODUCT_DATA` (produto, com piso D5: ficha oficial + vídeo-review aprovado por humano + preço datado ou "não divulgado").
- A origem autoral produz pacote + proveniência com `review_status=PENDING_HUMAN_REVIEW` e nunca escreve no WordPress; o review gerado é Fase 2.
- Método documental (D1), nota pública 0–10 (D2), links internos até 3 e só relevantes (D3), MKT-RSS executor canônico (D4).

## Fase 2 — Review gerado pelo motor (Contrato Review v1, 10/12/2026)

- `mkt_flow_p0/review_contract.py`: template + validador de coerência do review (ficha só do fabricante, preço só com data, vídeo só aprovado por humano com "medido por [canal]", nota 0–10 coerente com veredito de 1 frase, disclosure de afiliado). Abaixo do piso D5 o artigo sai como ficha, nunca como review.
- `mkt_flow_p0/review_flow.py`: liga a pauta autoral ao review, anexa o texto ao pacote da Fase 1 e revalida o hash (`article_sha256`); o transporte continua bloqueando stage/publish sem artigo. Nunca escreve no WordPress, nunca toca no Gate.
- Golden set (lote piloto, issue #102): 0 reviews gerados — nenhum dos 4 tem vídeo aprovado, preço datado ou (para 3 deles) imagem com direitos confirmados; ViewFinity saiu como ficha, com 10/10 specs coincidentes com o protótipo. Relatório em `output/fase2_golden/RELATORIO_GOLDEN_SET_FASE2.md`.
- Tema (`-site-conexotech`, branch `fase2-review-campos`): campo de data de captura no buybox (`_conexo_loja_*_data`) e selo condicional (`_conexo_metodo`: documental → "NÃO TESTADO EM MÃOS • FICHA OFICIAL").

## Fase 3 — Posts sociais (Norma de Posts Sociais v1, 10/12/2026)

- Norma canônica: `conexo-os/docs/SOCIAL_POSTS_NORM_V1.md`. Regra central: post só a partir de artigo publicado, nunca com fato novo. Onda 1: Instagram + Pinterest; onda 2 (TikTok, X, YouTube, WhatsApp, LinkedIn) sem gerador nesta fase. Post sem artigo publicado não existe (decisão pendente P1 registrada na norma).
- `mkt_flow_p0/social_post.py`: gerador + validador de posts (só trechos literais do artigo publicado; preço só datado; nota só 0–10 e igual à do artigo; disclosure `#publicidade` na primeira linha quando há afiliado; "link na bio" no Instagram, URL no corpo no Pinterest; imagem só com direitos confirmados — Instagram exige imagem). Post nasce com `PENDING_HUMAN_REVIEW`. Reutiliza `scheduler.py` + `vault.py` para agendar; agendar ≠ publicar e exige autorização explícita + revisão humana por versão. Nenhum publicador social criado nesta fase.
- Golden set: 2 posts gerados (A57 e TCL 50P7L → Pinterest) e 6 bloqueios/recusas registrados; relatório em `output/fase3_golden/RELATORIO_GOLDEN_SET_FASE3.md`. Texto-fonte: resumos da homepage (corpo integral do artigo não lido — falha de rede, não repetida); URL da TCL não verificada (post usa a homepage como link); preço da TCL de 29/09/2026 datado mas desatualizado.
- Testes: 29 novos em `tests/test_social_post.py`; suíte exigida (social + authorial_origin + review_contract + review_flow + broker_transport + core_offline) com 125 passed.

## Imagens de produto e artigos de oferta — 11/12/2026, reconciliado 21/12/2026

- Política canônica única: `docs/POLITICA_MIDIA_V1.md`. Em conflito, ela prevalece sobre documentos de mídia anteriores; regra nova entra lá primeiro, como emenda datada, e só depois no código.
- Hierarquia de fontes de imagem: (1) foto própria/arte própria ou banco licenciado; (2) imagem oficial do fabricante na página do produto, com legenda padrão `Imagem: <Fabricante>/Divulgação`, origem registrada e domínio oficial em `manufacturer_sources` (`data/image-rights-registry.json`) — exceção documentada do Gate, uso editorial nominativo, espelhada em `validar_imagem_fabricante`; (3) imagem gerada por IA só após busca gratuita sem opção adequada, com proveniência completa e consentimento do proprietário por lote; (4) imagem de afiliado só como figura interna com disclosure, nunca capa (Amazon não adotado, decisão de 21/12/2026); (5) nunca foto de vendedor/marketplace, de concorrente ou extraída de RSS sem origem conhecida.
- Nunca cite nome próprio de vendedor/loja vendedora em texto, legenda ou fonte visível; use "vendedor" genérico ou omita.
- Oferta/afiliado: sempre em retângulo (caixa com borda) com a imagem do produto ao lado do link de afiliado em botão retangular e disclosure visível; nunca link solto em lista.
- Foto do fabricante não é licença livre: a exceção é de uso nominativo editorial com crédito, e não dispensa o Gate nem a assinatura do proprietário.
- `capa` e `licenca_imagem` são bloqueadores de publicação (não de rascunho privado). Quem verifica direitos é humano identificado (`verified_by: {name, role}`); agente não verifica nem aprova imagem.

<!-- CONEXO_QUALITY_CONTRACT:START schema=conexo-editorial-quality-contract/1.1 hash=6b55c87c15b004169a77a73d3064fb02072c1cc370e7c9be68bee20e9abde9f7
**Identidade editorial:** O objetivo é fazer do ConexoTech uma publicação que não apenas acompanha os acontecimentos tecnológicos, mas ajuda o leitor a compreender como eles se conectam.
**Contrato canônico:** `conexo-os/docs/EDITORIAL_QUALITY_CONTRACT.md` / `conexo-os/contracts/editorial-quality-v1.json`. Fontes por afirmação; domínio/TLD não prova fato. Temas globais: panorama mundial, diferenças regionais relevantes e implicações brasileiras sustentadas. H1/H2/H3 específicos, abertura com problema e narrativa fluida. Links internos apenas quando acrescentam contexto, sem quota mínima ou máxima. **ASVE:** segunda leitura independente, até cinco apontamentos P0/P1/P2, zero permitido, sem reescrita, sem links inventados e sem autorização de publicação. A nota assistida é diagnóstica; Gate e aceite humano continuam separados.
<!-- CONEXO_QUALITY_CONTRACT:END -->

## Regra permanente
Sempre que for trabalhar neste projeto, verificar na internet quais outras
ferramentas online parecidas existem, com funções que o nosso projeto ainda
não tem, que possam agregar valor ao projeto. Registrar as descobertas e
avaliar se vale incorporar.

## Política de trabalho editorial
Seguir `docs/POLITICA_DESBUROCRATIZACAO.md` (22/12/2026): linter bloqueia só
invenção, metadado interno e fonte ausente (estilo/limiar/placeholder = WARN);
um PR por entrega; auditoria única de provedor diferente com teto de 2
correções; Gate com assinatura na versão exata; preço datado e revalidado;
relatório curto (resultado, limite honesto, próximo passo). Antes de criar
qualquer trava: que dano ao leitor ela evita e quanto custa em tempo? Dano
hipotético + custo real = não criar.
