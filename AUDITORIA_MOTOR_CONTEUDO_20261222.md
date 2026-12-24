# Auditoria do motor de conteúdo — 22/12/2026

Status: **parcial**. Concluído: Gate (`site-conexotech-editorial-gate`).
Em andamento: núcleo (`conexo-os`) e MKT-RSS.

---

## Gate (`site-conexotech-editorial-gate`)

### Pendente
- Homologação real em produção: 2 usuários de serviço autenticados, readback Turso nos dois executores, `HMAC_OK` observado no admin do host e contraprova de bloqueio com rollback. A evidência existente usou chave sintética e mu-plugin efêmero.
- Deploy do Gate V1 “uma caixa” preparado, mas não executado (depende de ordem e acesso autenticados do proprietário).
- Patch de proveniência RC10.5 (validador estrito do marcador) não integrado ao plugin ativo; PR #79 segue draft.
- Artigo #9711 retido para aceite explícito.
- Pendências de segurança/infra: token Hostinger exposto, `RESTIC_PASSWORD`/`SOPS_AGE_KEY`, credenciais Shopee/Amazon, allowlist de UA de IA no WAF, `X-Robots-Tag` no `/go/`.
- Dois testes PHP do Gate falham no checkout atual.

### Obsoleto
- README descreve RC3 (“só publicador MKT-RSS”), mas o plugin é rc10.4 com proprietário administrador.
- README/workflow citam testes e docs inexistentes.
- `includes/=true` (duplicata byte-idêntica) e `includes/teste_upload.txt` (artefato de 8 bytes).
- Filtro “Sem link interno:” sem nenhum produtor da mensagem.
- Lista `PENDENCIAS_CONSOLIDADAS_2026-10-10.md` vencida.
- Dois plugins definem as mesmas funções `cxgna_*`; a ordem de carga decide qual roda.

### Gargalos e bloqueios
- O marcador `cxeg-package:v1` é JSON auto-declarado no corpo; hash sem chave. O Gate não prova quem gerou nem que os módulos rodaram.
- Sidecar ASVE: `sidecar_sha256` sem chave e `contract_sha256` público.
- Aceite humano é registro de banco com `version_sha256 = SHA-256(payload)`, não assinatura criptográfica.
- Rastreabilidade MKT-RSS é auto-declarada pela conta de serviço; sem `_conexo_mkt_rss_run_id` as 11 etapas de máquina são puladas.
- Direitos de imagem por regex de texto, não verificação visual.
- “Fontes externas vinculadas” só confere existência de URL.
- Multiplataforma: devcontainer sem PHP/MySQL/WordPress; instruções centradas em Windows/PowerShell; `chmod` no Windows; chave do Gate em três fontes; versão de PHP não pinada.

### Contradições
- “13 critérios/checks” x núcleo atual exige 1 (`revisao_substantiva`).
- Botão “APROVAR E PUBLICAR” do layout nativo procura campos que o formulário não renderiza; `cxgv1nat_approve()` sem chamador.
- Doc diz que agendamento não existe; a tela abre com agendamento pré-selecionado.
- Inventário declara hashes `MATCH`; o auditor atual acusa `DIVERGENTE`.

---

## MKT-RSS

Fonte: auditoria read-only do checkout em `9233c88` (`feat/revisao-substantiva-pre`). Observação: o clone não está em master; parte dos módulos auditados é de branch não mergeada.

### Pendente
- Rotação de credenciais **não iniciada**: Application Password WP, senha WP, OpenRouter, Turso e tokens GitHub. `docs/CREDENTIAL_ROTATION_CHECKLIST_20261128.md:14-23,41`.
- Gate pós-IA não integrado (`gate_factual_pos_ia_nao_integrado`); Revisor Único sem piloto fim a fim; Gate Editorial inativo. `pipeline_rss.py:680-698`; `docs/REVISOR_QUALIDADE_UNICO_P0.md:5,21-26`.
- Fase 2 planejada: idempotência transacional e orçamento. `docs/CONEXO_INTAKE_V1.md:30-31,78-80`.
- A/B cego de qualidade não gerado; fabricantes no registry sem domínio oficial verificável. `docs/EDITORIAL_QUALITY_ACCEPTANCE.md:37-43`; `data/image-rights-registry.json:243`.
- Verificações humanas de imagem 390/1440, revisão substantiva e aceite da versão.

### Obsoleto
- Código/estados mortos: `_FACTUAL`, `_resolucao_429`, `DRAFT_PLANNED`, `insert_figures` (não chamado em `run()`), `chat_with_fallback` só em teste.
- Listas estáticas de modelos e quotas (cascata com 20+ modelos fixos, `MODELOS_FALLBACK`, premissa de 8000 TPM da Groq gratuita). `opencode_fallback.py:28-55`; `provider_budget.py:25,29`.
- `--import-article` retorna BLOQUEADO e `--adapt-editorial` depende dele: função documentada como vigente está morta. `pipeline_rss.py:873-877,896-897`.
- Duas pilhas de LLM: `llm_client` no intake e `provider_budget` + `opencode_fallback` no pipeline legado.
- Docs retratando estado antigo: o clone auditado está em branch não mergeada e o Revisor Único tem itens marcados com “resultados por conferir”.

### Gargalos e bloqueios
- **MCP só stdio**: ChatGPT e Muse hospedados não alcançam o servidor; só ferramenta local que inicie processo (OpenCode) usa. `mkt_flow_p0/intake_mcp.py:1-8`.
- **SQLite sem WAL, lock ou timeout**: `criar_job` faz SELECT e depois INSERT; a geração checa o ledger antes da chamada e anexa depois. Duas ferramentas podem duplicar job ou dar “database is locked”. `intake_jobs.py:40-84`; `intake_generation.py:251-274`.
- **Caminhos relativos ao cwd**: cada ferramenta iniciada em outro diretório vê outra fila. `intake_jobs.py:27-31`; `docs/MCP_INTAKE.md:28-29`.
- **Dependências de máquina**: CLI `opencode` no PATH, checkout do núcleo Conexo OS com hashes pinados, LanguageTool/Vale. Fora desta máquina viram `unavailable`.
- **Múltiplas rotas de escrita**: transporte assinado, checklist de release, gate pós-IA e REST cru (`_criar_rascunho_pendente`). Três noções de “Gate”.
- **Credencial no ambiente muda o comportamento**: a mera presença de `WP_URL`/`WP_USER`/`WP_APP_PASSWORD` ativa escrita de rascunho. `pipeline_rss.py:547-554`.
- **Custo não medido**: auditoria e correção não entram no ledger nem no orçamento.
- **Sem chave HMAC** (`CONEXO_EDITORIAL_GATE_KEY`) o rascunho canônico não sai. `editorial_transport.py:299-301`.

### Contradições
- Links internos: AGENTS diz “sem quota mínima ou máxima” em duas passagens e “até 3” no contrato Review; o linter fixa 3. `AGENTS.md:36-37,60,183`.
- Rascunho privado “não depende de staging/HMAC” x transporte exige `core_root`, `actor_id` e chave. `AGENTS.md:73-74,82`.
- Origem gravada sempre como `RSS_LIVE` e `generation_status=PASS`, mesmo em review de produto; `wp_draft_staging` converte qualquer kind para `RSS_LIVE`. `intake_wordpress.py:83-85`; `wp_draft_staging.py:213-220`.
- Pacote sempre em `stage="draft"`, embora o montador documente `research` quando faltam insumos humanos. `intake_wordpress.py:136`.
- `brief.question`, `brief.contribution` e `brief.brazil_context` são lidos pelo intake, mas não existem no contrato/schema: caem sempre em “não informado”.
- `media.position` e `media.image_url` não existem em `MEDIA_FIELDS`; `insert_figures` é função morta.
- Corretor exclui BLOCKERs `intake.*` das duas listas e pode devolver `gate_ready=True` com bloqueador de pacote; o histórico só registra contagem de linhas do diff. `intake_corrector.py:21-26,43-46`.
- “Auditor de provedor diferente” é preferência: o CLI não exige e o corretor aceita `--allow-same`. `docs/PRE_GATE_CORRETOR.md:6-7`.
- O checklist de release local não reconhece `manufacturer_nominative` nem `own_work` (a regra `own_work` foi adicionada no plugin do Gate, não neste módulo).
- Staging é aceito em `wp_draft_staging` e rejeitado em `publish_package`.

### Regras duras verificadas
Contrato intake (nada publica, sem fonte sem afirmação, direitos de mídia, piso D5, schema rígido), validação da geração (refs/URLs/marcador), staging WP com readback, transporte assinado com HMAC e site exato, linter pré-Gate, corretor com teto de 2 ciclos e corretor gramatical que não muda número/URL/ref.

### Regras só de conselho
Cada seção citar claim, limiar só com número literal na claim, versão de protocolo, checklist sem número, limites honestos, atribuição “medido por [canal]” (WARN), relevância de link interno, nota declarada sem `--expected-score`.

---

## Núcleo (`conexo-os`)

Fonte: checkout em `fed68057` (`feat/editorial-quality-contract-20261126`).

### Estado crítico
- Artefatos centrais **não commitados**: `scripts/validate_editorial_package.py`, `scripts/editorial_write.py`, `docs/EDITORIAL_WORKFLOW.md`, `tools/` e `tests/test_conexo_validate.py` estão untracked; `AGENTS.md`, `docs/EDITORIAL_DNA_V1.md` e o mapa operacional estão modificados. Não existe SHA de commit que fixe o Gate editorial.

### Cláusulas pétreas (duras)
- Não inventar; cada alegação central amarrada a fonte/data/evidência (ED05/ED09).
- `version_sha256` = hash canônico do payload; revisão e aceite presos a ele; diretrizes hasheadas.
- Apresentação no tema WordPress real (desktop e mobile) e prova visual de imagem.
- Exatamente três artigos relacionados.
- Revisão separada + aceite humano da versão; nada publica automaticamente.
- Escrita WordPress só como claim assinado (HMAC 32+, nonce, 300 s, snapshot exato).
- Manifesto do Gate estrito (`cxeg-package:v1`, seis campos).

### Pendente
- Contratos de qualidade e Review **não homologados**; JSON do contrato ainda `canonical_draft` com escala `confirmed: false`.
- Artigo 9711 incompleto; mecanismo de reuso BLOQUEADO.
- Handoff automático entre agentes não implementado.
- **Nenhum teste ou CI** referencia `validate_editorial_package` ou `editorial_write` neste repositório.
- Gate v1 não consome o sidecar; integração exige evolução versionada + homologação.

### Obsoleto
- Leitura obrigatória aponta para `editorial/rules-review.json` e `editorial/reconciliation.json`, que não existem no checkout.
- Referências quebradas: `docs/REGRAS_REVISADAS_2026-10-29.md`, `EDITORIAL_WRITE_ENFORCEMENT`, `CHATGPT_WORK_HANDOFF.md`, `tests/test_editorial_package.py`, `mkt_flow_p0/chatgpt_work_handoff.py`, entre outras.
- Texto normativo duplicado em `AGENTS.md`, `EDITORIAL_DNA_V1.md` e `EDITORIAL_WORKFLOW.md`.
- Documento histórico mantém regra superada ao lado da vigente.
- Módulos esperados (`editorial_readiness.py`, `editorial_substance.py`, `editorial_identity.py`) não existem: só o validador monolítico.

### Gargalos multiplataforma
- `subprocess.run(text=True)` sem `encoding="utf-8"` e `print(ensure_ascii=False)` sem reconfigurar stdout: quebra em console cp1252 do Windows.
- Layout fixo de oito repositórios irmãos, incluindo `-site-conexotech`; não roda em checkout isolado.
- PHP chamado como binário nu; Gate/WordPress fora do repositório.
- `sync_editorial_contract.py` assume workspace irmão e escreve em outros checkouts, sem dry-run.
- Único E2E real de WordPress é Linux/Docker preso a branches remotas.
- Documentação só com comandos bash, em máquina Windows.
- Nenhuma versão de Python ou dependência declarada.

### Contradições
- Links internos: quatro regras incompatíveis (mínimo 3, até 3, sem quota, exatamente 3 no validador).
- O validador não segue o DNA nem a política de evidência (bloqueia qualquer claim não-PASS; vocabulários de claim/fonte incompatíveis).
- 13 checks humanos no contrato x 10 no validador, sem mapeamento.
- HMAC exigido pelo código até para `stage/draft`; documentos dizem que rascunho privado não exige.
- Contrato de qualidade aprovado no MD, mas JSON não confirmado.
- Pesquisa de palavra-chave obrigatória para todo gênero no código; só produto na diretriz.
- Exceção de staging documentada, mas inalcançável pela CLI.
- Contrato declara blockers que o validador não verifica.
- Aceite humano exige `actor == payload.author`, o que impede outro responsável humano de aceitar.
