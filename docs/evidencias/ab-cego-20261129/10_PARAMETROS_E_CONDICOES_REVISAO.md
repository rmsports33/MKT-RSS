# Parâmetros de geração e condições de revisão — congelados para A3

Data: 29/11/2026

Arquivo novo. Não altera repositório, briefings, protocolo, chave A/B, WordPress, Turso ou produção. Registro derivado do código: `PARAMETROS_E_REVISAO_CONGELADOS.json`.

## 1. Parâmetros de geração

| Parâmetro | Valor congelado | Origem |
|---|---|---|
| Modelo | `llama-3.3-70b-versatile` | `mkt_flow_p0/rewriter.py:_modelo()`, variável `GROQ_MODEL` |
| Temperatura | `0,0` | escolha do experimento (padrão do motor é 0,5) |
| `max_tokens` | `3000` | escolha do experimento (padrão do motor é 2500) |
| Timeout | `60 s` | padrão de `reescrever_materia` |
| Semente | não informada / não suportada explicitamente | registrar como ausente, não inventar |
| Base de voz | `control`, sem lente MDA | decisão D3 |
| Rascunho-base | um por pauta, compartilhado por A e B | decisão D4 |
| DNA editorial | idêntico nos dois braços | `06_DNA_EDITORIAL_CONEXOTECH.md` |

Disponibilidade real do modelo e do provedor deve ser confirmada no momento de A3. Se o provedor devolver outro modelo, a execução para e o fato é registrado — não há substituição silenciosa.

## 2. Bloqueio estrutural para a base `control`

`reescrever_materia()` **não expõe** parâmetro `voice_variant`. Internamente ele chama `prepare_editorial_prompt(...)` e `montar_prompt(...)` com o padrão `mda`. Portanto o caminho de produção atual não consegue gerar com base `control`.

O wrapper privado `private/wrapper_ab.py::construir_mensagens_base_control` constrói as duas mensagens com `voice_variant="control"` e calcula o hash, sem chamar provedor. Para executar a geração em A3 será necessário um caminho privado de geração que consuma essas mensagens, ou uma alteração autorizada no repositório. Nenhuma das duas foi feita nesta etapa.

## 3. Condições equivalentes de revisão

| Campo | Braço A | Braço B |
|---|---|---|
| Texto revisado | o mesmo rascunho-base | o mesmo rascunho-base |
| Parecer principal | idêntico | idêntico |
| Dossiê de evidências | idêntico | idêntico |
| Páginas internas publicadas | idênticas | idênticas |
| `run_id` | idêntico | idêntico |
| Revisor | Revisor Único + ASVE | Revisor Único + ASVE |
| Diagnóstico SEO/GEO/AEO | `None` | calculado e anexado |
| Decisão de publicação | nenhuma | nenhuma |

A asserção `verificar_delta_unico` falha se qualquer campo divergir além de `editorial_diagnostics`. Nos 7 testes locais do wrapper, ela passou.

## 4. Regras de congelamento

- Mudança de qualquer parâmetro após a geração invalida o par A/B.
- O hash das mensagens do rascunho-base é registrado por pauta antes da geração.
- O diagnóstico é calculado uma vez por pauta e reutilizado no braço B; o braço A nunca o recebe.
- Nenhuma nota, aprovação ou publicação decorre destes registros.

Fim do documento.
