# Tutorial minucioso — conectar o Search Console (OAuth) — 14/12/2026

Antes: era preciso **exportar um arquivo** do Search Console e entregar ao programa.
Agora: o programa **puxa os dados direto**, só para leitura, usando o seu acesso ao
Google Search Console. Ele nunca publica nem altera nada no site.

Tempo estimado: 20 a 30 minutos, uma vez só. Você só precisa fazer as Partes 1 e 2;
a Parte 3 é o uso no dia a dia.

---

## Antes de começar (checklist)

- [ ] Você tem a conta Google que é **dona ou gerente do site** no Search Console.
- [ ] Você consegue entrar em <https://console.cloud.google.com> com essa conta.
- [ ] O projeto **ConexoOS-Memoria** aparece no topo do Google Cloud (o da captura).
- [ ] O projeto MKT-RSS está nesta máquina, em
      `C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS`.
- [ ] Você tem 20 minutos sem pressa.

> O Search Console mede **só o seu site** (impressões e cliques das suas páginas).
> Ele não é volume de busca do mercado e não publica nada.

---

# Parte 1 — Criar a credencial no Google Cloud (uma vez)

A "credencial" é um arquivo que diz ao programa: este é o aplicativo autorizado a
pedir seus dados. É como uma chave de casa: você cria, guarda e pode revogar.

## 1.1 Abrir o Google Cloud

1. No navegador, abra <https://console.cloud.google.com>.
2. Faça login com a conta Google dona do site (a mesma do Search Console).
3. Se aparecer um aviso de cookies, aceite o necessário.

## 1.2 Conferir o projeto selecionado

1. Olhe a barra do topo: deve dizer **ConexoOS-Memoria** ao lado do logo.
2. Se disser outro projeto, clique no nome → escolha **ConexoOS-Memoria** na lista.
   - O número do projeto é `416060876014` e o ID é `conexo-memoria`; se não achar,
     use essa lista de projetos para localizar.

## 1.3 Ativar a API do Search Console

1. Clique no menu **☰** (canto superior esquerdo).
2. Passe o mouse em **APIs e serviços** e clique em **Biblioteca**.
3. Na caixa de pesquisa, digite: `Google Search Console API`.
4. Clique no resultado **Google Search Console API** (ícone azul do Google).
5. Clique no botão azul **Ativar**.
6. Espere a tela mudar para "API ativada". Se pedirem conta de faturamento, **não
   é necessário**: a API do Search Console é gratuita; feche o pedido.

## 1.4 Configurar a tela de consentimento

É a tela que o Google mostra quando você autoriza o programa.

1. Menu **☰** → **APIs e serviços** → **Tela de consentimento OAuth**.
   - Em versões novas do console isso abre a área **Google Auth Platform**.
2. Preencha o **Branding** (identidade do app):
   - **Nome do app**: `Conexo OS Memoria`
   - **E-mail de suporte do usuário**: o seu e-mail
   - **E-mail de contato do desenvolvedor**: o seu e-mail
   - Salve.
3. Abra **Audience** (Público):
   - Tipo de usuário: **Externo**.
   - Em **Usuários de teste**, clique em **+ Add users** e adicione o **seu e-mail**
     (o mesmo que está logado aqui).
   - Isso é essencial enquanto o app não for publicado: só quem está nessa lista
     consegue autorizar.
4. (Opcional, mas recomendado) Abra **Data Access** (Acesso a dados):
   - **Add or remove scopes** → procure `webmasters.readonly` e marque
     `https://www.googleapis.com/auth/webmasters.readonly`.
   - Salve. Esse é o escopo de **somente leitura**.

## 1.5 Criar o ID do cliente OAuth

1. Menu **☰** → **APIs e serviços** → **Credenciais**.
2. Clique em **+ Criar credenciais** → **ID do cliente OAuth**.
3. Se aparecer um resumo da tela de consentimento, clique em **Continuar**.
4. Em **Tipo de aplicativo**, escolha **Aplicativo para computador**
   (Desktop app). Este tipo é o único que funciona com a autorização local.
5. Em **Nome**, escreva `MKT-RSS Search Console`.
6. Clique em **Criar**.
7. Vai abrir uma janela com **ID do cliente** e **Chave secreta do cliente**:
   - Clique em **Baixar JSON** (ou no ícone de download da linha na lista).
   - Feche a janela. Não copie os valores para o chat.

## 1.6 Guardar o arquivo no lugar certo

1. O navegador salva o arquivo em `C:\Users\LIVE2PC\Downloads` com um nome parecido
   com `client_secret_416060876014-abc123.apps.googleusercontent.com.json`.
2. Renomeie para exatamente:

   ```
   client_secret.json
   ```

3. Mova para a pasta (ela já existe):

   ```
   C:\Users\LIVE2PC\.conexo\search-console\
   ```

   O caminho final deve ser:
   `C:\Users\LIVE2PC\.conexo\search-console\client_secret.json`

> O arquivo contém um segredo. Nunca abra e cole o conteúdo no chat, no Git, em
> e-mail ou em documento compartilhado. Se quiser, eu localizo o arquivo baixado
> e movo para essa pasta para você.

---

# Parte 2 — Autorizar no navegador (uma vez)

## 2.1 Rodar o comando

No terminal, dentro da pasta do projeto:

```bash
python research.py search-console --autorizar
```

## 2.2 O que acontece

1. O terminal mostra uma mensagem de espera.
2. O navegador abre sozinho na tela de escolha de conta do Google.
3. Escolha a conta dona do site.
4. Pode aparecer **“O Google não verificou este app”**:
   - Clique em **Avançado** → **Acessar Conexo OS Memoria (não seguro)**.
   - Isso é normal: o app é seu, está em modo de teste e não foi enviado para
     revisão do Google.
5. A tela seguinte pede permissão para **“Consultar dados do Google Search
   Console”** (ou texto parecido):
   - Marque **Permitir**.
6. O navegador mostra “Autorização recebida. Você já pode fechar esta aba.”
7. No terminal aparece algo como:

   ```json
   {
     "schema": "conexo-search-console-oauth/1",
     "status": "AUTORIZADO",
     "token_arquivo": "C:\\Users\\LIVE2PC\\.conexo\\search-console\\token.json",
     "escopo": "somente leitura",
     "publication_authorized": false
   }
   ```

Pronto: o token privado foi salvo em
`C:\Users\LIVE2PC\.conexo\search-console\token.json`.

## 2.3 Conferir se deu certo

```bash
python research.py search-console --listar-sites
```

Deve aparecer uma lista com os sites que a sua conta enxerga, por exemplo:

```json
{"sites": [{"site": "https://conexotech.com.br/", "nivel": "siteOwner"}], ...}
```

Copie a URL **exatamente** como aparece nessa lista: é ela que você vai usar nos
próximos comandos (com `https://` e, em geral, com a barra final).

---

# Parte 3 — Usar no dia a dia

```bash
# resumo dos últimos 7 dias fechados (a API tem ~2 dias de atraso)
python research.py search-console --site "https://conexotech.com.br/" --dias 7

# demanda de uma consulta específica
python research.py search-console --site "https://conexotech.com.br/" \
    --dias 7 --query "galaxy s26 fe" --json

# alimentar o radar de produto direto da API
python research.py produto "Samsung Galaxy S26 FE" \
    --search-console-site "https://conexotech.com.br/"

# período exato, se quiser
python research.py search-console --site "https://conexotech.com.br/" \
    --inicio 2026-12-01 --fim 2026-12-07
```

Para uma propriedade de **domínio** (sem `https://`), use `sc-domain:seusite.com`.

---

# Problemas comuns (mensagem → causa → solução)

| Mensagem | Causa provável | O que fazer |
|---|---|---|
| `CREDENCIAL_AUSENTE` | O `client_secret.json` não está no caminho | Baixe o JSON de novo e salve em `C:\Users\LIVE2PC\.conexo\search-console\client_secret.json` |
| `CREDENCIAL_INVALIDA` | JSON errado ou incompleto | Baixe novamente pelo botão **Baixar JSON**; não edite o arquivo |
| `TOKEN_AUSENTE` | A autorização nunca foi feita | Rode `python research.py search-console --autorizar` |
| `AUTORIZACAO_EXPIRADA` | O navegador não respondeu em 180 s | Rode de novo e conclua a tela do Google |
| `SEM_REFRESH_TOKEN` | Autorização antiga sem token permanente | Revogue em <https://myaccount.google.com> → Segurança → Apps de terceiros e rode `--autorizar` de novo |
| `STATE_INVALIDO` | A resposta não veio desta execução | Feche a aba antiga e rode `--autorizar` de novo |
| Erro `403: access_denied` no navegador | Seu e-mail não está em **Usuários de teste** | Volte à Parte 1.4 e adicione o e-mail (Audience) |
| `redirect_uri_mismatch` | A credencial foi criada como “Aplicativo da Web” | Crie um novo ID do cliente do tipo **Aplicativo para computador** |
| `NAVEGADOR_NAO_ABRIU` | O navegador padrão não abriu | Copie o link mostrado na mensagem e abra manualmente |
| `TOKEN_RECUSADO_HTTP_401` | O acesso foi revogado ou expirou | Rode `--autorizar` de novo |
| `SEM_PERMISSAO_HTTP_403` | A conta não tem o site ou a URL está diferente | Rode `--listar-sites` e use a URL exata; confira se a conta é dona do site |
| `LIMITE_DE_REQUISICOES_HTTP_429` | Muitas consultas em pouco tempo | Espere alguns minutos e tente de novo |
| Lista vazia nos últimos dias | A API só entrega dados fechados (atraso de ~2 dias) | Use `--dias 7` (o padrão já termina 2 dias atrás) |
| Precisa autorizar toda semana | App em modo **Testing**: o Google expira o acesso em 7 dias | Em **Google Auth Platform → Audience**, clique em **Publicar app**. Fica “em produção” não verificado: o aviso no navegador continua, mas o acesso dura. Ou rode `--autorizar` de novo. |

---

# Segurança

- O escopo é **somente leitura** (`webmasters.readonly`): o programa não publica,
  não apaga e não altera nada.
- `client_secret.json` e `token.json` ficam **fora do repositório**, na sua pasta
  de usuário. Nunca os versione, cole no chat ou compartilhe.
- Para revogar o acesso: <https://myaccount.google.com> → **Segurança** → **Apps
  de terceiros** (ou apague o `token.json`).
- Se o token vazar, revogue e rode `--autorizar` de novo: o antigo deixa de valer.

# Checklist final

- [ ] API **Google Search Console API** ativada no projeto ConexoOS-Memoria.
- [ ] Tela de consentimento com o seu e-mail em **Usuários de teste**.
- [ ] `client_secret.json` em `C:\Users\LIVE2PC\.conexo\search-console\`.
- [ ] `python research.py search-console --autorizar` concluído.
- [ ] `python research.py search-console --listar-sites` mostra o site.
- [ ] `python research.py search-console --site "URL" --dias 7` traz dados.
