# Chave rotacionada e governança — A/B cego

Data: 29/11/2026

## 1. Chave antiga

`05_CHAVE_AB_SEPARADA.md` (códigos `ART-001`…`ART-024`) é considerada **comprometida para fins de cegamento**: foi lida e exibida pelo OpenCode nesta sessão. Não foi apagada nem alterada — permanece apenas como registro histórico. Não deve ser usada na produção.

## 2. Nova chave

| Item | Valor |
|---|---|
| Códigos | `AB2-001` … `AB2-024` |
| Método | `secrets.SystemRandom.shuffle` sobre 12 pautas × 2 grupos |
| Local | `C:\Users\LIVE2PC\AppData\Local\Temp\opencode\ab-cego-20261129-custodia\CHAVE_NOVA_AB2.private.json` |
| SHA-256 do arquivo | `600b16c1d2e923212bd913eed56188dffa9a871734fad0cd4e2b668bf016e34e` |
| Dentro do pacote do produtor | **Não** — diretório irmão, fora de `ab-cego-20261129` |
| ACL | herdada removida; concessão apenas à conta `desktop-9c70r0k\live2pc` |
| Aberta ao produtor | **Não** |
| Abertura permitida | somente após 72 avaliações fechadas |

O conteúdo da nova chave não é reproduzido neste documento nem no relatório final.

## 3. Papéis

| Função | Responsável | Estado |
|---|---|---|
| Coordenador | OpenCode | Definido — guarda protocolo, chave, hashes e consolidação; **não produz, não pontua** |
| Produtor | Novo agente independente | **A designar pelo proprietário** — sem acesso à chave |
| Avaliador principal | Proprietário do ConexoTech | Definido; avaliação adiada |
| Avaliadores auxiliares | Dois participantes | A confirmar |
| Custódia da chave | Processo separado | Diretório isolado com ACL |
| Gate V1 | Fora do experimento | Não participa |

## 4. Separação de acesso

| Material | Coordenador | Produtor | Avaliadores |
|---|---|---|---|
| Nova chave | Sim | **Não** | **Não** até o fechamento |
| Briefings congelados | Sim | Sim | Sim, no pacote cego |
| DNA e adaptador de gêneros | Sim | Sim | Não necessário |
| Parâmetros congelados | Sim | Sim | Não |
| Rascunho-base e artigos | Hash e registro | Texto | Somente texto cego após A4 |
| Notas | Consolida após fechamento | **Não** | Sim, às cegas |

Planilha complementar: `03_EXECUCAO_REGISTRO_AB2_TEMPLATE.csv` — 24 linhas, **sem coluna de grupo**. O grupo existe apenas na custódia.

## 5. Isolamento testado

`private/test_isolamento_e_parametros.py` verifica: diretório de custódia fora do pacote, arquivo da chave presente lá, lista de materiais permitidos ao produtor sem a chave antiga, e `voice_variant=control`. Resultado: **10/10 testes aprovados**.

## 6. Limitação honesta

A ACL protege contra outras **contas do sistema operacional**. Se o produtor futuro rodar sob a **mesma conta Windows** (`live2pc`), ele poderá ler o arquivo — a segregação por pasta não é, por si só, isolamento real entre agentes.

Para isolamento verdadeiro é necessário: conta/processo separado para o produtor, ou sandbox com montagem seletiva de arquivos. Isso ainda **não foi implementado** e depende de decisão do proprietário.

Nenhum produtor foi designado até agora; portanto não é possível afirmar que ele está cego.

Fim do documento.
