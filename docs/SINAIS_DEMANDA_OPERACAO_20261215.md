# Operação dos sinais de demanda — 15/12/2026

Consolida a auditoria das sessões de 14–15/12 com o que foi implementado.
Regra central: **nenhum sinal aprova pauta ou publicação sozinho**.

## Estado atual (comprovado)

| Peça | Estado |
|---|---|
| Search Console OAuth (API oficial) | **Ativo**; token privado fora do repositório; primeira coleta real 07–13/12 (23 linhas) |
| Search Console por arquivo | Mantido como fallback |
| Histórico de demanda com hash | Implementado (`demand_history`) |
| Evidência de demanda | Implementada para séries do Trends (`demand_evidence`) |
| Ponte sinal → pauta | Implementada (`pauta_signals`) |
| Autocomplete de mercado | Implementado (`market_signals`: Bing, DuckDuckGo, YouTube) |
| Trends | Limitado a 1–5 termos, uma chamada, sem retry; `raw_sha256` registrado |
| Volume absoluto de busca | **Continua `null`**: não existe fonte gratuita confiável no projeto |
| Ferramenta paga (Semrush etc.) | **Não comprada** e não é o próximo passo |

## Primeira execução real (15/12/2026)

- Coleta de 7 dias (07–13/12) com histórico em `output/demand_history`:
  `soundbar com hdmi arc` registrada com direção `SEM_BASE` e hash
  `77cd6af5…b060bc`.
- Observação complementar de 28 dias: 106 linhas, 70 consultas distintas.
- Tentativa de vínculo real com a fila (51 pautas): **0 pares** — nenhuma
  consulta do site corresponde ao termo de uma pauta. O sistema **não forçou**
  o vínculo, como manda a regra de divergência de termo.
- Conclusão honesta: o encanamento está completo e comprovado, mas com o
  tráfego atual ainda não há sinal forte o bastante para indicar pauta. Isso é
  resultado, não falha; as próximas coletas dirão se algum termo se sustenta.

## Segunda execução (16/12/2026)

- Coleta de 7 dias (08–14/12) com histórico: `soundbar com hdmi arc` agora
  **`SUBINDO`** (comparado à semana anterior) e `comparar celulares` entrou como
  `SEM_BASE`, cada uma com hash próprio.
- Novamente **0 pares** entre 72 consultas do site e 51 pautas da fila: o
  vínculo continua não sendo forçado.
- Suíte focada: **85 testes passando** (inclui o ranking `top_produtos`).

### Linha de base para as métricas (janela 17/11–14/12)

| Medida | Valor |
|---|---|
| Linhas do Search Console | 111 |
| Consultas distintas | 72 |
| Consultas com ≥3 dias de dados | 9 |
| Consultas com série de 7 dias verificada | 0 |
| Consultas com pontuação de consistência | 4 |
| Pautas com sinal válido vinculado | 0 |

A meta não é “ter muitos números” e sim mover essas medidas com o tempo;
se não mudarem, o sinal deve ser desligado.

## Reconciliação com o ranking Top 10 (outra sessão)

`mkt_flow_p0/top_produtos.py` (commits `b86ac32`/`5004079`) é **complementar**,
não duplicado: ele ranqueia produtos por segmento usando catálogo, Search
Console e Trends, e explicitamente **não** usa autocomplete na pontuação.
Divisão atual:

- `top_produtos` decide **qual produto** olhar primeiro;
- `pauta_signals` guarda **a proveniência** do sinal e vincula à pauta;
- `market_signals` dá **proxy de mercado** por autocomplete, nunca volume.

## Os quatro sinais nunca se misturam

| Tipo | O que significa | Como pode influenciar |
|---|---|---|
| `sugestao_observada` | autocomplete mostrou o termo | título e texto; **não** é demanda |
| `interesse_relativo` | Trends comparou termos na mesma janela | comparar produtos |
| `audiencia_propria` | Search Console do próprio site | priorizar e atualizar conteúdo |
| `volume_estimado` | provedor pago estimou buscas/mês | só como estimativa separada |

Cada registro guarda: fonte, consulta, país, janela, data de coleta, valor bruto,
unidade, método, hash, validade e revisão. `volume_estimado` **nunca** é
convertido em demanda de 7 dias nem somado a impressões do site.

## Rotina semanal (manual, sem cron e sem GitHub Actions)

```bash
# 1. sete dias fechados + histórico privado
python research.py search-console --site "https://conexotech.com.br/" \
    --dias 7 --history-dir output/demand_history

# 2. leitura complementar de 28 dias (não é a série estrita)
python research.py search-console --site "https://conexotech.com.br/" \
    --dias 28 --observacao

# 3. sugestões de mercado (proxy, sem volume)
python research.py mercado "soundbar"

# 4. Trends relativo, no máximo 5 termos, quando houver uma pergunta real
python research.py trends "soundbar" "caixa de som" --history-dir output/demand_history
```

Depois da coleta: revisar as consultas que apareceram, verificar se a consulta
corresponde ao termo da pauta e só então montar o vínculo:

```python
from mkt_flow_p0.pauta_signals import de_consistencia, vincular_pauta
from mkt_flow_p0.pauta_promotion import propor

sinal = de_consistencia(consistencia, fonte="google_search_console_api",
                        janela={"inicio": "2026-12-07", "fim": "2026-12-13"})
vinculo = vincular_pauta(sinal, pauta_id="pauta_001",
                         pauta_url="https://conexotech.com.br/artigo/",
                         consulta_pauta="soundbar com hdmi arc")
proposta = propor(vinculo["candidato"])  # sem confirm = AGUARDA_CONFIRMACAO_HUMANA
```

A promoção real continua exigindo `--confirm --reviewer NOME --reason "..."`.

## Regras de leitura

1. A série estrita de 7 dias é o único caminho para `SINAL_OBSERVADO`.
2. 28 dias é **observação complementar** (`conexo-search-console-observacao/1`):
   nunca vira demanda de 7 dias.
3. Sinal com `expira_em` no passado não pode ser vinculado.
4. Termo divergente da pauta bloqueia; correspondência parcial exige revisão.
5. A fila mostra `prioridade_heuristica: true` e `demanda_medida: false` quando
   não há série completa.
6. Trends: uma tentativa por pauta; em 429, parar. Sem proxy, sem laço.

## Métricas (medir em 14 e 28 dias)

- percentual de pautas com sinal válido e não expirado;
- tempo gasto para escolher a pauta;
- relação entre sinal inicial e impressões reais depois no Search Console;
- custo por pauta decidida (hoje: zero);
- sinais rejeitados por divergência de termo;
- artigos atualizados a partir da demanda própria.

**Critério de desligamento**: se o sinal não melhorar essas medidas, desligar.

## O que não fazer

- Não comprar Semrush agora.
- Não raspar o Google Trends com proxies.
- Não tratar autocomplete como volume.
- Não somar impressões do site com volume estimado.
- Não converter volume mensal em “demanda de 7 dias”.
- Não usar volume global como prova de relevância brasileira.
- Não permitir que sinal aprove pauta ou publicação automaticamente.
- Não criar cron/GitHub Actions só para coletar demanda.
- Não trocar o Search Console implementado por biblioteca externa sem necessidade.

## Volume de mercado: só como piloto, depois

Com os sinais gratuitos ativos, se ainda houver decisões recorrentes que exijam
magnitude de mercado:

1. preferir pagamento por uso (ex.: DataForSEO) a assinatura anual;
2. teto mensal definido **antes** da primeira chamada;
3. testar ~20 produtos reais;
4. comparar a estimativa com Trends e com o Search Console posterior;
5. continuar só se o dado alterar decisões de forma comprovável.

Semrush só entra se o projeto já precisar do pacote completo por outro motivo.
