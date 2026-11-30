# Relatório de correções pré-produção — A/B cego — 29/11/2026

Autorização executada: **preparação técnica local**. Nenhum provedor foi chamado, nenhum artigo ou variante foi gerado, nenhuma nota foi criada, a chave A/B não foi reescrita nem reaberta, briefings e protocolo permanecem inalterados, repositório, WordPress, Turso e produção não foram modificados.

Referência: `RELATORIO_PREFLIGHT_LOCAL_AB_CEGO_20261129.md`.

## 1. Classificação dos dez itens

| # | Item | Classe | Evidência / pendência |
|---:|---|---|---|
| 1 | Wrapper privado em diretório isolado | **PASS** | `private/wrapper_ab.py`; nenhuma escrita no repositório |
| 2 | Braço A com `diagnostico=None` | **PASS** | `revisao_a()`; teste confirma campo `None` e ausência no `INPUT_JSON` |
| 3 | Braço B com diagnóstico SEO/GEO/AEO | **PASS** | `revisao_b()` calcula e anexa; teste confirma igualdade com o calculado |
| 4 | Nenhuma outra variável alterada | **PASS** | `verificar_delta_unico()` compara instrução, `INPUT_JSON`, campos e hashes; 7/7 testes |
| 5 | Parâmetros fixados e documentados | **REVIEW** | `10_PARAMETROS_E_CONDICOES_REVISAO.md` e JSON; mas `reescrever_materia()` não expõe `voice_variant`, então a base `control` exige caminho privado na A3 |
| 6 | Registro das condições de revisão | **PASS** | `condicoes_revisao()` + `PARAMETROS_E_REVISAO_CONGELADOS.json` |
| 7 | Adaptador de gêneros em memória | **PASS** | `private/adaptador_generos.py`; 12/12 convertidos, nada gravado |
| 8 | 12 briefings testados contra o contrato | **PASS** | `normalize_brief` aceitou os 12; briefings não editados |
| 9 | Testes locais sem provedor | **PASS** | 7/7 no wrapper; na suíte do repositório, 36 aprovados + 5 subtests, 3 falhas apenas por bits POSIX no Windows (observação em REVIEW) |
| 10 | Chave inacessível ao produtor e avaliadores | **BLOCKED** | OpenCode já leu a chave nesta sessão; D1 o designa produtor, o que fere a regra "produção não vê a chave" |

Resumo: **7 PASS, 1 REVIEW, 1 BLOCKED**, mais a observação de item 9. Nenhum item foi marcado PASS por inferência.

## 2. Critério para avançar

| Critério | Situação |
|---|---|
| A e B executáveis com diferença exclusivamente no tratamento | **Parcial.** Na revisão, sim; na geração, não — a base `control` não é alcançável por `reescrever_materia()` |
| Parâmetros congelados | **Sim, como proposta para A3**; disponibilidade real do modelo ainda não confirmada |
| 12 briefings validados | **Sim** |
| Cegamento tecnicamente protegido | **Não** — item 10 bloqueado |
| Rastreabilidade funcionando | **Sim** — hashes de DNA, prompt, mensagens, condições e instrumentos |

## 3. Requisitos restantes para solicitar A1

1. Autorização expressa para capturar o texto integral das **15 URLs** dos briefings, em modo somente leitura.
2. Registro de data/hora, HTTP final, tamanho e hash SHA-256 de cada texto capturado.
3. Armazenamento em pasta privada, nunca em repositório público, sem inclusão de manuscrito em registro versionado.
4. Nenhuma fonte nova, nenhuma alteração de briefing e nenhuma substituição silenciosa de fonte indisponível.
5. Nenhuma geração de imagem, nenhuma escrita remota, nenhuma publicação.

A1 **não foi executada**.

## 4. Requisitos restantes para solicitar A3

| # | Requisito | Por quê |
|---:|---|---|
| 1 | Resolver a governança D1 | OpenCode foi designado produtor, mas precisa ser coordenador para não ser produtor cego; escolha do proprietário |
| 2 | Resolver o cegamento da chave | Manter coordenação separada, ou gerar chave nova por parte sem acesso do produtor; a chave antiga deve ser declarada nula |
| 3 | Caminho privado de geração com base `control` | `reescrever_materia()` fixa `mda` internamente; o wrapper já constrói as mensagens, mas não as envia |
| 4 | Confirmar modelo e parâmetros no momento da execução | Congelados como proposta; disponibilidade não verificada |
| 5 | Executar A1 | Sem texto integral das fontes não há insumo comum rastreável |
| 6 | Registrar hash do rascunho-base por pauta e as 24 condições de revisão | Necessário para provar que A e B divergem só no tratamento |
| 7 | Manter fora do escopo: WordPress, Turso, notas, publicação, merge e deploy | Restrição vigente |
| 8 | Critério de parada | Qualquer divergência não registrada classifica o par como CONFUNDIDO e o exclui da média |

A3 **não foi autorizada e não foi executada**.

## 5. Arquivos entregues nesta etapa

- `private/wrapper_ab.py`, `private/adaptador_generos.py`, `private/test_wrapper_ab.py`
- `PARAMETROS_E_REVISAO_CONGELADOS.json`
- `10_PARAMETROS_E_CONDICOES_REVISAO.md`
- `11_ADAPTADOR_GENEROS_MEMORIA.md`
- `12_CEGAMENTO_CHAVE_PRODUTOR_AVALIADOR.md`
- `RELATORIO_CORRECOES_PRE_PRODUCAO_AB_20261129.md`

## 6. Estado final

| Item | Situação |
|---|---|
| A2/preparação técnica | Concluída |
| Bloqueio do orquestrador | Resolvido no nível da revisão por wrapper privado |
| Base `control` na geração | Preparada, não executável pelo caminho atual |
| Chave A/B | Fechada; cegamento do produtor comprometido e documentado |
| 24 artigos | Não gerados |
| 72 avaliações | Não iniciadas |
| Repositório, WordPress, Turso, produção | Inalterados |

Fim do relatório.
