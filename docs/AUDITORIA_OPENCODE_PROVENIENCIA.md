# Auditoria de proveniência do OpenCode (`conexo-audit`)

Data: 15/12/2026
Status: implementado e testado (plugin local + verificador Python)
Escopo: complemento do manifesto de versão, nunca substituto

## Por que existe

O MKT-RSS já tem duas provas editoriais fortes:

- o **manifesto do pacote** (`mkt_flow_p0/editorial_provenance.py`), embutido no
  corpo como `<!-- cxeg-package:v1:{...} -->`, que declara `content_sha256`,
  módulos, voz, substância e direitos de imagem;
- o **manifesto de versão** (`mkt_flow_p0/editorial_versioning.py`), com
  `version_sha256` encadeado por `parent_version_sha256` e sem herança de
  aprovação.

Ambos provam o que foi **produzido**. Nenhum deles registra o que o **agente**
fez durante a sessão: qual ferramenta recebeu qual conteúdo, se o conteúdo enviado
ao WordPress confere com a marca aprovada, ou se um prompt trouxe arquivos extras.
O plugin `conexo-audit` fecha essa lacuna no nível da sessão.

## O que o plugin registra

Arquivos JSONL em `output/audit/<sessao>-<AAAAMMDD>.jsonl` (um por sessão por dia):

1. **Chamadas de ferramenta** (`kind: "tool"`), via hook `execute.before`:
   - nome da ferramenta (saneado) e categoria heurística
     (`wp_write`, `wp_read`, `shell`, `github`, `read`, `other`);
   - `input_sha256` do JSON canônico da entrada e a lista de chaves
     (chaves longas/estranhas viram hash);
   - valores de identificadores numéricos (`post_id`, `limit`, ...) e booleanos;
   - **marcadores `cxeg-package`** encontrados em qualquer string da entrada:
     `content_sha256` declarado, hash recalculado do corpo sem a marca e
     `confere: true|false`, além do resumo do manifesto (status dos módulos,
     voz, substância, direitos de imagem). É a checagem "o que foi enviado ao
     WordPress é o que foi aprovado?".
2. **Admissão de prompts** (`kind: "prompt"`), via hook `prompt`:
   tamanho e SHA-256 do texto, quantidade de anexos com URI hasheada, agente,
   modo de entrega e nomes das chaves de metadados. **O texto nunca é gravado.**
3. **Eventos do servidor** (`kind: "event"`, opcional): somente o tipo do evento,
   se `CONEXO_AUDIT_EVENTS` estiver definido. Desligado por padrão.

## Cadeia de integridade

Cada registro contém `schema: "conexo-audit/1"`, `seq`, `prev_chain` e `chain`,
sendo `chain = sha256(canonical(registro sem o campo chain))`. O primeiro
registro usa `prev_chain: "GENESIS"`. A serialização canônica é a mesma dos dois
lados:

- JS: `canonical()` em `audit_core.mjs` (chaves ordenadas por code point,
  separadores `,` e `:`, sem espaços);
- Python: `json.dumps(..., sort_keys=True, separators=(",", ":"), ensure_ascii=False)`.

Qualquer edição de uma linha quebra o `chain` ou o elo com a linha seguinte.
O verificador continua a cadeia ao reabrir o arquivo; se o último registro estiver
corrompido, o plugin passa a gravar em um arquivo novo em vez de apagar evidência.

## Privacidade e redação

- Nunca entram texto de prompt, argumentos de ferramenta como texto bruto, corpo
  de artigo, credenciais ou tokens.
- Strings arbitrárias viram `{ tipo, len, sha256 }`.
- Valores curtos e válidos só permanecem para chaves explicitamente seguras
  (`id`, `status`, `agent`, `model`, `delivery`, ...).
- O manifesto `cxeg-package` é mantido porque já é público no artigo.

## Configuração (ambiente, tudo opcional)

| Variável | Efeito | Padrão |
| --- | --- | --- |
| `CONEXO_AUDIT_DISABLED=1` | desliga o plugin | desligado |
| `CONEXO_AUDIT_DIR` | diretório de saída | `output/audit` |
| `CONEXO_AUDIT_EVENTS` | regex de tipos de evento assinados | não assina |

`output/` já é ignorado pelo Git; a auditoria não entra em commits.

## Como executar e verificar

```sh
# testes do núcleo e do plugin (Node >= 20)
node --test .opencode/plugins/conexo-audit/audit_core.test.mjs
node --test .opencode/plugins/conexo-audit/index.test.mjs

# verificação da auditoria gravada
python scripts/verificar_auditoria_sessao.py
python scripts/verificar_auditoria_sessao.py --session ses_abc --json

# testes do verificador
python -m pytest tests/test_verificar_auditoria_sessao.py -q
```

O verificador sai com `0` quando todas as cadeias conferem, `1` quando há
adulteração/linha inválida e `2` quando não há auditoria no diretório.

## Relação com o Gate (o que não faz)

- Não aprova, não publica e não altera o Gate.
- Não substitui o manifesto do pacote nem o de versão: é evidência da sessão,
  em outro nível.
- Não certifica fatos nem qualidade editorial.
- Não é backup: um log local pode ser perdido junto com a máquina.
- A cadeia prova integridade contra edição ingênua, não contra quem pode
  reescrever o arquivo inteiro (não há âncora externa).
- Categorias de ferramenta são heurísticas por nome, não permissões reais.
- Com `CONEXO_AUDIT_EVENTS` ativo, o fluxo de eventos é do servidor, que pode
  incluir outras localizações; por isso o padrão é não assinar.

## Remoção

Apague o diretório `.opencode/plugins/conexo-audit/` (ou defina
`CONEXO_AUDIT_DISABLED=1`). Os logs ficam em `output/audit/` até serem removidos
pelo proprietário.

## Validação ao vivo (16/12/2026)

O plugin foi descoberto e carregado pelo servidor OpenCode no projeto (log
`~/.local/share/opencode/log/opencode.log`, `msg="loading plugin"
id="...\\.opencode\\plugins\\conexo-audit"`). Os hooks registraram sessões reais
em `output/audit/`: primeira verificação com 10 arquivos, 478 registros e
cadeia íntegra (`python scripts/verificar_auditoria_sessao.py` → `auditoria: OK`).
Falso positivo conhecido: arquivos que contêm o placeholder literal
`cxeg-package:v1:{...}` (ex.: código/testes deste próprio plugin) aparecem como
`manifesto_invalido` na contagem de marcadores; não é adulteração.
