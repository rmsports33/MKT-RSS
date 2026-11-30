# Adaptador de gêneros em memória — formalização

Data: 29/11/2026

Nenhum briefing congelado foi alterado. O adaptador existe somente em memória durante a preparação das mensagens.

## 1. Problema

Os briefings congelados usam `informativa`, `resposta_direta` e `entidades_fontes`. O contrato `normalize_brief` do motor aceita apenas `noticia`, `guia`, `analise`, `comparativo`, `review` e `nota_breve`, e exige exatamente seis campos.

## 2. Mapeamento formalizado

| Gênero congelado | Gênero do motor | Critério |
|---|---|---|
| `informativa` | `noticia` | fatos primeiro |
| `resposta_direta` | `guia` | necessidade concreta do leitor |
| `entidades_fontes` | `analise` | contexto, proveniência e limites |

## 3. Conversão dos campos

| Campo do motor | Origem literal no briefing congelado |
|---|---|
| `reader` | `Público` |
| `need` | `Pergunta central` |
| `angle` | `Objetivo` |
| `contribution` | lista `Fatos essenciais`, unida por ` | ` |
| `limits` | lista `Restrições`, unida por ` | ` |
| `genre` | valor mapeado na tabela acima |

Nenhum valor é inventado: são extrações literais. Nada é gravado em disco.

## 4. Validação

- 12/12 briefings convertidos e aceitos por `normalize_brief`.
- O mesmo briefing convertido serve para os braços A e B da mesma pauta.
- A conversão é determinística: repeti-la produz o mesmo resultado.

Implementação: `private/adaptador_generos.py`. Teste: `private/test_wrapper_ab.py::test_adaptador_converte_12_briefings`.

## 5. Limites

O mapeamento é uma decisão metodológica, não uma verificação de qualidade. Se o proprietário alterar o mapeamento, todos os 12 pares devem ser reconstruídos com o mesmo valor — nunca apenas parte deles.

Fim do documento.
