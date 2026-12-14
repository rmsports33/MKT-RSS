# Planejamento de ferramentas — Promptfoo, Langfuse, SearXNG, C2PA

Data: 11/12/2026. Regra geral: **uma ferramenta por vez, com critério de
pronto e teto de tempo**. Se passar do teto sem ganho medido, para e volta
para o motor atual. Nada aqui substitui o motor MKT-RSS nem o Gate: são
instrumentos de medição, busca, leitura e prova de origem.

## Fase 1 — Promptfoo (medir qualidade) · teto: 1 dia

**Para que serve, em uma frase:** rodar o mesmo conjunto de pautas em
prompts/modelos diferentes e comparar nota, erro e custo antes de promover
mudança.

- Criar `tools/promptfoo/` com `promptfooconfig.yaml`:
  - conjunto dourado inicial de 10 pautas (reaproveitar
    `data/editorial_golden_set.json` + piloto 9960 manual×canônico);
  - casos com asserções objetivas (contém passos do Android/iPhone,
    cita limites gratuitos, não inventa preço, menciona Brasil com fonte);
  - provedores: o modelo Groq atual + 1 reserva OpenCode, para comparar.
- Uso: `promptfoo eval` local, sem serviço novo. Resultado vira tabela
  versionada no repo (passa/não passa por caso).
- **Pronto quando:** o roteiro reprodutível existir e o 9960 estiver nele
  como caso manual×oficial. Sem instalar nada em produção.

## Fase 2 — SearXNG (achar fontes oficiais) · teto: meio dia

**Para que serve:** buscar páginas oficiais (apps, fabricantes, governo)
sem pagar API de busca, para montar `contexto_complementar` verificado.

- Subir 1 container interno (Docker) só na rede local/privada;
  `settings.yml` com `format: json` habilitado.
- Integrar em `research_candidates`: se `CONEXO_SEARXNG_URL` existir,
  consultar `GET {url}/search?q=...&format=json`; resultados entram como
  **candidatos** (nunca aprovados). Sem a variável, comportamento atual
  (feeds RSS) fica intacto.
- **Pronto quando:** uma pauta real (ex.: app novo) gerar candidatos
  oficiais úteis que virem `contexto_complementar` com revisão humana.
- Risco: instância pública não usar; bloquear SSRF/uso externo da instância.
- **Executado em 11/12/2026:** container local no ar (`infra/searxng/`,
  loopback `127.0.0.1:8888`, `settings.yml` com segredo local ignorado pelo
  git + `settings.example.yml` versionado); integração em
  `research_candidates` atrás de `CONEXO_SEARXNG_URL` (http só em loopback;
  sem a variável, comportamento RSS intacto); busca direta por
  “DroidCam webcam oficial” retornou o site oficial em 1º e a descoberta
  integrada da pauta 9960 gerou 2 candidatos pendentes (TechTudo + vídeo).
  Promover candidato a fonte continua exigindo apuração humana.

## Fase 3 — Langfuse (enxergar custo e qualidade) · teto: 2 dias, só se a Fase 1 doer

**Para que serve:** ver cada chamada de IA (prompt, modelo, tokens, custo,
latência, erro) num painel, em vez de caçar em log de texto.

- Avaliar self-host oficial (Docker Compose) em máquina já existente.
  Langfuse atual é pesado (banco + ClickHouse): se o custo de operação
  passar do benefício, **não adotar** e ficar com o trace estruturado que
  o motor já produz (`editorial_trace` + `qualidade_editorial`).
- Integração mínima: instrumentar `provider_budget.chamar_json` com
  callback opcional por env (`LANGFUSE_*`); sem env, zero mudança.
- **Pronto quando:** uma pauta inteira for rastreável ponta a ponta
  (planejamento, reescritas, revisão) com custo somado.
- **Executado em 11/12/2026:** compose enxuto em `infra/langfuse/`
  (web loopback `127.0.0.1:3100`, segredos só no `.env` local ignorado);
  saúde `200` na v4.97.0; instrumentação opcional em
  `provider_budget._registrar_langfuse` (só contagens, sem conteúdo bruto,
  nunca quebra a geração) com SDK v5 (`start_observation`) — observação
  `chamar_json` confirmada via API. Ajustes que o ambiente exigiu:
  `DATABASE_URL` com a senha do Postgres, cluster ClickHouse desligado e
  e-mail inicial com domínio válido.

## Fase 4 — C2PA (provar origem de imagem) · teto: 2 dias, futuro

**Para que serve:** assinar a imagem da capa com manifesto de origem
(quem criou, de onde veio, quando), verificável criptograficamente.

- Piloto isolado: assinar **uma** imagem já documentada (ex.: capa Pexels
  do 9960) com o SDK `contentauth/c2pa-python`/`c2pa-rs`, guardar o
  manifesto ao lado do arquivo e registrar o hash na ficha da mídia.
- Gate continua aceitando o caminho atual (Commons/Pexels documentado);
  C2PA entra como **evidência adicional**, nunca como única prova, até
  haver ecossistema/verificação madura no WordPress.
- **Pronto quando:** o manifesto for gerado, verificado por ferramenta
  independente e arquivado com a mídia. Sem isso, não prometer nada ao leitor.
- **Piloto executado em 11/12/2026:** `tools/c2pa_piloto.py` assina uma cópia
  da capa do 9960 com `c2patool` v0.27.23 (binário oficial, tag
  `c2patool-v0.27.23-x86_64-pc-windows-msvc.zip`). Cadeia própria
  **OpenSSL** (raiz+folha RSA, ps256) produz assinatura **válida** —
  verificação falha só por `signingCredential.untrusted`, esperado de CA
  de piloto autoassinada; hashes dos dados conferem. Cadeias geradas via
  biblioteca `cryptography` produziram `claimSignature.mismatch` (EC e
  RSA) — por isso o piloto gera a cadeia via OpenSSL (CLI ou Docker
  Alpine) e mantém o par de amostra oficial só como fallback documentado.
  Artefatos em `output/c2pa_piloto/` (fora do Git, chaves inclusive).
  Confiança pública real continua exigindo certificado de CA reconhecida.

## Fora de escopo agora (reavaliar só com dor medida)

- Dify/AutoGen/CrewAI/LangGraph como troca de orquestrador: complexidade
  sem ganho provado para operação de uma pessoa.
- Trafilatura como extrator padrão: benchmark no Tecnoblog empatou
  (807 vs 808 palavras). Reavaliar só se aparecer fonte onde o atual falhar.

## Ordem e orçamento total

| Fase | Ferramenta | Teto | Ganho esperado |
|---|---|---|---|
| 1 | Promptfoo | 1 dia | saber se mudança melhora ou piora |
| 2 | SearXNG | meio dia | fontes oficiais com custo zero |
| 3 | Langfuse | 2 dias (opcional) | custo/qualidade visíveis |
| 4 | C2PA | 2 dias (futuro) | prova de origem de imagem |

Total máximo: ~5 dias de trabalho, sempre com o motor atual funcionando.
Cada fase só abre a próxima se a anterior tiver ganho medido.

## Saúde do projeto — recomendações (12/12/2026)

1. **Branches vivas curtas:** fundir `fix/windows-portabilidade-20261207`
   na master quando o lote estiver estável (evita divergência grande e
   conflitos com sessões paralelas). Mesma disciplina no repo do site:
   uma branch por frente, merge ao concluir.
2. **Um escritor por artigo/versão:** artefatos em `output/` são locais
   por padrão (ignorados no Git); relatório que deve persistir entra
   como arquivo nomeado por decisão, não por acidente.
3. **Conjunto dourado vivo:** ao publicar artigo novo, adicionar o caso
   ao Promptfoo na mesma semana (o 10003 entra na próxima rodada).
4. **Backup dos volumes do Langfuse** já feito em 12/12/2026
   (`~/.local/share/conexo/backups/langfuse-20261212/`, ~118 MB);
   repetir mensalmente ou antes de trocar de máquina. Segredos locais
   (`.env`, `settings.yml`, chaves C2PA) ficam fora do Git por desenho —
   guardar a lista do que existe num cofre de senhas.
5. **C2PA:** confiança pública só com certificado de CA reconhecida
   (custo/decisão futura). Até lá, piloto com assinatura válida e cadeia
   não confiável — nunca apresentar como selo verificado ao leitor.
6. **Anti-perfeccionismo:** orçamento por artigo (tentativas, tokens,
   tempo) já registrado no desenvolvimento do pacote; defeito novo vira
   caso no conjunto dourado, não loop infinito de correção.
