# Inventário de segredos locais (somente nomes e onde ficam — sem valores)

Regra: segredo nunca vai para o Git. Esta lista diz **onde cada segredo
mora** para recriar o ambiente numa máquina nova e para rotacionar quando
necessário. Valores ficam só nos arquivos locais indicados.

| Segredo / grupo | Onde mora (local, fora do Git) | Como recriar |
|---|---|---|
| Credenciais WordPress do motor (`WP_URL`, `WP_USER`, `WP_APP_PASSWORD`) | `.env` na raiz do MKT-RSS | Gerar nova app-password no WordPress e anotar no cofre |
| Chave do Gate (`CONEXO_EDITORIAL_GATE_KEY`) | `.env` da raiz (e servidor WP) | Rotação coordenada motor↔WP; nunca commitar |
| Chaves de provedores de IA (Groq etc.) | `.env` da raiz | Painel do provedor |
| Turso (`TURSO_DATABASE_URL`, `TURSO_AUTH_TOKEN`) | `.env` da raiz | Painel do Turso |
| SearXNG: `secret_key` | `infra/searxng/settings.yml` (ignorado) | `infra/searxng/bootstrap.ps1` ou `.sh` gera se faltar |
| Langfuse: segredos do stack (banco, ClickHouse, Redis, MinIO, NEXTAUTH, SALT, ENCRYPTION_KEY) | `infra/langfuse/.env` (ignorado) | `infra/langfuse/bootstrap.ps1` ou `.sh` gera se faltar |
| Langfuse: chaves do projeto (`LANGFUSE_PUBLIC_KEY`/`SECRET_KEY`) | `infra/langfuse/.env` (init) + `.env` da raiz (uso do motor) | Bootstrap copia automaticamente |
| C2PA: chave privada + certificado do piloto | `output/c2pa_piloto/` (ignorado) | `python tools/c2pa_piloto.py` regenera via OpenSSL/Docker |
| FTP do site (`FTP_HOST/USER/PASS`) | `~/.conexotech.env` do operador | Cofre de senhas do operador |
| Plugin OpenCode SearXNG | sem segredo (usa env acima) | Carrega de `.opencode/plugins/` ao abrir o OpenCode |

## Rotina

- **Backup mensal** dos volumes do Langfuse: `infra/langfuse/backup.ps1`
  (destino `~/.local/share/conexo/backups/langfuse-AAAAAAAAMMDD/`).
- **Antes de trocar de máquina:** exportar volumes + copiar os `.env`
  locais pelo cofre (nunca por e-mail/Git).
- **Rotação:** ao suspeitar de vazamento, rotacionar na origem (provedor/
  WordPress/Turso), atualizar o `.env` local e restartar os containers.
