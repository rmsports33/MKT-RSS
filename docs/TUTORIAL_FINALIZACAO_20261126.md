# TUTORIAL — O QUE FALTA PARA PUBLICAR DE VERDADE

**Estado atual:** o sistema está instalado, protegido e testado. Nada foi publicado.
**Objetivo:** chegar à primeira publicação real com segurança.

---

## PASSO 1 — Colocar a chave de verificação no servidor

### O que é
Existem **duas chaves diferentes**:

| Chave | Onde está hoje | Para que serve |
|-------|----------------|----------------|
| Chave do certificado | ✅ No seu computador (`.env`) e no servidor | Assinar o certificado do artigo |
| Chave de verificação do registro | ✅ No seu computador (`.env`) | Conferir a assinatura do parecer humano |

A segunda precisa também **estar no servidor WordPress**, porque o Gate é quem assina o parecer.

### O que fazer
1. Abra o arquivo `.env` do seu computador:
   ```
   C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS\.env
   ```
2. **Copie apenas o valor** da linha `CONEXO_REVIEW_REGISTRY_KEY=...`
3. No Hostinger (hPanel → Gerenciador de Arquivos), abra:
   ```
   wp-content/plugins/conexo-editorial-gate/
   ```
   e crie/edite um arquivo de config fora da pasta pública, **ou** use o painel de variáveis de ambiente do site.
4. Cole o valor lá.
5. **Nunca** cole esse valor no chat, no GitHub ou em arquivo versionado.

### Como confirmar sem mostrar o valor
Execute no seu computador:

```bash
python -c "import sys; sys.path.insert(0,'.'); from mkt_flow_p0 import review_keys as k; print(k.keys_status())"
```

Deve mostrar `True` em tudo. Isso é só booleano — não mostra a chave.

---

## PASSO 2 — Escolher um artigo e revisar no Gate

### Onde
Abra no navegador (precisa estar logado como proprietário):

```
https://conexotech.com.br/wp-admin/tools.php?page=conexo-owner-review&post_id=9906
```

### O que fazer
1. Veja o artigo (#9906 — guia de TV 65 polegadas).
2. Confira os **13 critérios** na tela do Gate:
   - versão e texto completos
   - título fiel ao texto
   - categoria correta
   - imagem apropriada
   - licença e origem da imagem
   - fontes abertas e conferidas
   - alegações conferidas
   - links internos
   - SEO
   - estrutura e legibilidade
   - revisão substantiva
   - conferência visual 390 px
   - conferência visual 1440 px
3. Marque cada um que conferiu e escreva **uma evidência curta** em cada campo.
4. No final, marque o aceite como proprietário.
5. Escolha o destino:
   - **"Aprovar e manter em espera"** — recomendado para o primeiro teste (não publica)
   - "Publicar imediatamente" — só quando quiser publicar de fato

### Atenção
- Não marque os critérios sem conferir. A evidência precisa ser real.
- Se o texto estiver ruim, use **"Não aprovar"** e escreva o motivo.

---

## PASSO 3 — Eu valido a guarda com dados reais

Depois que você aprovou, me avise. Eu executo (somente leitura):

1. GET autenticado na rota nova do registro
2. Conferência da assinatura HMAC com a chave separada
3. Comparação do `draft_sha256` com o `draft_digest()` do Python
4. Verificação de que o parecer é vigente e independente
5. Resultado: `safe_for_publication`

**Nada é publicado nessa etapa.**

---

## PASSO 4 — Publicação (só com sua autorização)

Se tudo passou:

1. Você me diz: **"pode publicar o #9906"**
2. Eu executo a publicação pelo caminho do broker, com:
   - destino validado
   - guarda do Revisor Único
   - E1 e E2 conferidos
   - readback depois da escrita
   - recibo verificável
3. Você confere o artigo no ar.

---

## O que NÃO fazer

| Não faça | Por quê |
|----------|---------|
| Colar chave no chat | Segurança |
| Publicar sem parecer humano | O Gate bloqueia |
| Marcar os 13 critérios sem conferir | É fabricar evidência |
| Desativar o Gate para publicar | Quebra a proteção |
| Executar Actions manualmente | Política do projeto |

---

## Ordem resumida

```
1. Chave no servidor
2. Revisar e aprovar no Gate
3. Eu valido a guarda (leitura)
4. Você autoriza
5. Eu publico com readback
```

**A produção continua intacta até o passo 5.**

Quer começar pelo passo 1 ou 2?
