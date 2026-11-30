# Cegamento da chave A/B — produtor e avaliadores

Data: 29/11/2026

## 1. Regra do protocolo

O protocolo congelado estabelece:

- Produção: gera A e B com o mesmo briefing; **não vê a chave, não pontua**.
- Avaliadores: pontuam às cegas; **não conhecem grupo, `run_id` nem notas do sistema**.
- A chave `05_CHAVE_AB_SEPARADA.md` só pode ser aberta após as 72 notas.

## 2. Fato que precisa ser registrado com transparência

Nesta mesma sessão, em uma etapa anterior de inspeção do pacote, o OpenCode **leu e exibiu o conteúdo completo da chave** — os 24 códigos `ART-001`…`ART-024` com suas pautas e grupos. Isso está registrado na conversa.

Portanto, se o OpenCode for designado produtor (D1), ele **não satisfaz** a regra "produção não vê a chave". Não é possível afirmar que ele está cego: o conhecimento já existe e não pode ser apagado.

Este documento não alega cegamento que não ocorreu.

## 3. Classificação

| Item | Classe | Motivo |
|---|---|---|
| Chave fisicamente separada do pacote do avaliador | PASS | `05_CHAVE_AB_SEPARADA.md` está fora dos pacotes cegos |
| Avaliadores não receberem a chave | PASS (a aplicar) | O procedimento em `09_PROCEDIMENTO_AVALIACAO_POSTERIOR.md` exclui chave, grupo, `run_id` e hashes |
| Produtor não ter visto a chave | **BLOCKED** | OpenCode já leu a chave nesta sessão |
| Coordenação separada da produção | **REVIEW** | Com D1, OpenCode passa a produzir; a coordenação precisa ser reassigned |

## 4. Correções possíveis — exigem decisão do proprietário

1. **Manter OpenCode como coordenador** (como estava antes) e designar como produtor uma parte que nunca leu a chave. É a opção mais limpa.
2. **Manter OpenCode como produtor** e gerar uma **chave nova**, com nova semente, por parte que não tenha acesso do produtor. A chave antiga deve ser declarada nula e nunca usada. Ainda assim, o conhecimento prévio permanece na transcrição — o risco residual deve ser aceito explicitamente ou a opção 1 preferida.
3. **Isolamento técnico**: mover a chave paralocal com controle de acesso separado, entregar ao produtor apenas pacotes cegos, e registrar quem tem acesso. Isso protege operações futuras, mas não desfaz a leitura anterior.

Nenhuma dessas correções foi executada. Nenhuma chave foi reescrita, movida ou aberta nesta etapa.

## 5. Proteção dos avaliadores

Quando os pacotes forem montados (após A3), cada um conterá apenas:

- texto completo da variante;
- briefing comum da pauta;
- instruções e escala 0–4.

Não conterá: chave, grupo A/B, `run_id`, hashes de prompt, diagnóstico aplicado, identidade do produtor nem notas do Revisor Único/ASVE.

O proprietário é o avaliador principal e avaliará quando tiver disponibilidade; a chave só será aberta depois que as 72 notas estiverem fechadas. Nenhuma nota foi criada nesta etapa.

Fim do documento.
