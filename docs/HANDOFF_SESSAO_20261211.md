# Handoff da sessão — 08 a 11/12/2026

Registro do trabalho feito no checkout `MKT-RSS`, branch `fix/windows-portabilidade-20261207`.
Nenhum deploy, merge, publicação ou GitHub Actions foi executado.

## Concluído

- **Gate V2 investigado.** É um núcleo isolado (58 arquivos PHP, ~5 mil linhas), sem integração com os plugins legados. O PR #87 está fechado sem merge desde 27/11/2026 e não deve ser reativado. A unificação dos plugins é outro esforço (PR #86, ainda aberto).
- **Conversa do artigo Muse Charm analisada.** Duas origens incompatíveis para o mesmo texto e atribuição de dados do G1 à página da Meta. O artigo #9942 continua em outra sessão.
- **Higiene local do MKT-RSS:** de 54 branches para 9 e de 31 worktrees para 1. Dezesseis worktrees temporários de outros repositórios foram removidos. Diretórios temporários quebrados foram apagados após provar que os commits existiam no GitHub.
- **`seo.py`:** removido o aviso `menos_de_tres_links_internos`, que contrariava o contrato v1.1 (links internos sem quota). A contagem segue informativa.
- **Suíte de testes:** de 79 falhas para `2019 passed, 8 skipped, 0 failed`. Causas corrigidas: vazamento de token Turso entre testes, fixtures sem procedência MKT-RSS, `meta_description` ausente na simulação do reescritor, hashes Turso de teste não hexadecimais, INTEGER retornado como texto pelo Turso, evento de readback sem versão existente e env do replay store sem isolamento.
- **Limpeza:** 24 backups `.bak_` rastreados removidos, `*.bak_*` no `.gitignore`, scripts `test_debug*.py`, `test_readback_debug.py` e `test_readback_simple.py` movidos para `tools/debug/`.

## Commits desta sessão

`efcc670`, `6f5173e`, `51856ac`, `4482b85`, `77a3139`, `308b59d`, `875c706`, `f1f5c8f`, `b1ec1a3`.
Parte já está no remoto; os mais recentes estavam à frente de `origin/fix/windows-portabilidade-20261207`.

## Atenção: sessões paralelas

O mesmo checkout foi usado por outras sessões, que criaram commits adicionais (Shopee, pacote canônico #9960, Muse #9942, contrato de gênero Review). Não fazer rebase, reset, revert nem push desses commits. O working tree estava limpo na última verificação.

## Pendências

- Decisões do proprietário: rotação de credenciais, A/B cego, pareceres humanos (#9925 e A/B), limiar do score 0–100, merges e provisionamento do serviço Windows de identidade.
- Prova real com chave HMAC e WordPress: escrita atômica e bloqueio de bypass REST (hoje os testes usam dublês).
- Triagem dos PRs abertos (#141, #133, #130, #129 e antigos) e issues #121, #114, #111.
- Árvores sujas em seis repositórios: trabalho real preservado, aguardando commit por tema.
- Publicação, deploy e ativação de rota: não autorizados.

## Regras para a próxima sessão

- Não reativar o Gate V2.
- Não tocar em alterações não commitadas de outras sessões.
- Não usar GitHub Actions como executor padrão.
- Não publicar sem revisão humana e aceite explícito da versão.
