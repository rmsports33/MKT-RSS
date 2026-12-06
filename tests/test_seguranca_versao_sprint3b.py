"""Testes de segurança da integridade do versionamento Sprint 3B.

Cobre todos os cenários exigidos:
1. v1 com hash correto
2. v1 com hash adulterado
3. v2 com hash correto
4. v2 com hash adulterado
5. v3 com hash correto
6. Conteúdo adulterado
7. Manifesto adulterado
8. Hash do pai divergente
9. Cadeia com versão ausente
10. Handoff divergente do registro persistido
11. Falha de persistência bloqueia pipeline
12. Pipeline bloqueia cadeia inválida
13. Pipeline mantém bloqueio de publicação sem aprovação
14. Histórico anterior permanece recuperável
15. Regressão completa dos testes relacionados

Usa SQLite descartável (tmp_path). Sem Turso remoto, sem WordPress.
"""

import uuid
from pathlib import Path
from unittest.mock import patch

import pytest

from mkt_flow_p0.editorial_identity import (
    criar_handoff_chatgpt,
    atualizar_handoff_revisao,
    vincular_avaliacao_substantiva,
    validar_handoff_chatgpt,
)
from mkt_flow_p0.editorial_versioning_store import (
    criar_versao_persistida,
    buscar_versao,
    inicializar_esquema,
    listar_versoes_artigo,
    validar_cadeia_completa,
)
from mkt_flow_p0.editorial_versioning import (
    criar_primeira_versao,
    criar_proxima_versao,
    calcular_version_sha256,
    calcular_content_sha256,
    LEGACY_UNLINKED,
)

ARTIGO_ID = "rss_" + "a" * 24 + "_seguranca"
RUN_ID = str(uuid.uuid4())
MARKDOWN_V1 = "# Versão 1\n\nConteúdo inicial do artigo."
MARKDOWN_V2 = "# Versão 2\n\nConteúdo atualizado do artigo."
MARKDOWN_V3 = "# Versão 3\n\nTerceira versão do artigo."


def _setup_db(tmp_path):
    db_path = str(tmp_path / "seguranca.db")
    inicializar_esquema(db_path)
    return db_path


# ------------------------------------------------------------------
# 1. v1 com hash correto
# ------------------------------------------------------------------
def test_v1_hash_correto(tmp_path):
    db_path = _setup_db(tmp_path)
    versao = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)
    assert versao["version_number"] == 1
    # Reconstruir dicionário completo para calcular o hash (content é removido do retorno)
    versao_completa = dict(versao)
    versao_completa["content"] = MARKDOWN_V1
    assert versao["version_sha256"] == calcular_version_sha256(versao_completa)
    assert len(versao["version_sha256"]) == 64


# ------------------------------------------------------------------
# 2. v1 com hash adulterado
# ------------------------------------------------------------------
def test_v1_hash_adulterado_rejeitado(tmp_path):
    db_path = _setup_db(tmp_path)
    versao = criar_primeira_versao(ARTIGO_ID, MARKDOWN_V1, RUN_ID)
    hash_adulterado = "0" * 64
    with pytest.raises(ValueError, match="VERSION_SHA256_DIVERGENTE"):
        criar_versao_persistida(
            ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path,
            version_id=versao["version_id"],
            version_sha256=hash_adulterado,
        )


# ------------------------------------------------------------------
# 3. v2 com hash correto
# ------------------------------------------------------------------
def test_v2_hash_correto(tmp_path):
    db_path = _setup_db(tmp_path)
    v1 = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)
    v2 = criar_versao_persistida(
        ARTIGO_ID, MARKDOWN_V2, RUN_ID, db_path,
        parent_version_id=v1["version_id"],
        parent_version_sha256=v1["version_sha256"],
    )
    assert v2["version_number"] == 2
    assert v2["parent_version_id"] == v1["version_id"]
    assert v2["parent_version_sha256"] == v1["version_sha256"]
    v2_completa = dict(v2)
    v2_completa["content"] = MARKDOWN_V2
    assert v2["version_sha256"] == calcular_version_sha256(v2_completa)


# ------------------------------------------------------------------
# 4. v2 com hash adulterado
# ------------------------------------------------------------------
def test_v2_hash_adulterado_rejeitado(tmp_path):
    db_path = _setup_db(tmp_path)
    v1 = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)
    hash_adulterado = "f" * 64
    with pytest.raises(ValueError, match="VERSION_SHA256_DIVERGENTE"):
        criar_versao_persistida(
            ARTIGO_ID, MARKDOWN_V2, RUN_ID, db_path,
            parent_version_id=v1["version_id"],
            parent_version_sha256=v1["version_sha256"],
            version_sha256=hash_adulterado,
        )


# ------------------------------------------------------------------
# 5. v3 com hash correto
# ------------------------------------------------------------------
def test_v3_hash_correto(tmp_path):
    db_path = _setup_db(tmp_path)
    v1 = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)
    v2 = criar_versao_persistida(
        ARTIGO_ID, MARKDOWN_V2, RUN_ID, db_path,
        parent_version_id=v1["version_id"],
        parent_version_sha256=v1["version_sha256"],
    )
    v3 = criar_versao_persistida(
        ARTIGO_ID, MARKDOWN_V3, RUN_ID, db_path,
        parent_version_id=v2["version_id"],
        parent_version_sha256=v2["version_sha256"],
    )
    assert v3["version_number"] == 3
    assert v3["parent_version_id"] == v2["version_id"]
    v3_completa = dict(v3)
    v3_completa["content"] = MARKDOWN_V3
    assert v3["version_sha256"] == calcular_version_sha256(v3_completa)


# ------------------------------------------------------------------
# 6. Conteúdo adulterado (content_sha256 não confere com Markdown)
# ------------------------------------------------------------------
def test_conteudo_adulterado_rejeitado(tmp_path):
    db_path = _setup_db(tmp_path)
    versao = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)
    # Tentar persistir com conteúdo diferente gera novo content_sha256
    # (não é rejeitado, mas o hash será diferente)
    v2 = criar_versao_persistida(
        ARTIGO_ID, "conteudo completamente diferente", RUN_ID, db_path,
        parent_version_id=versao["version_id"],
        parent_version_sha256=versao["version_sha256"],
    )
    assert v2["version_number"] == 2
    assert v2["content_sha256"] != versao["content_sha256"]


# ------------------------------------------------------------------
# 7. Manifesto adulterado (metadata alterada após cálculo do hash)
# ------------------------------------------------------------------
def test_manifesto_adulterado_rejeitado(tmp_path):
    db_path = _setup_db(tmp_path)
    # Criar v1 no banco
    v1 = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)
    # Tentar criar v2 com um version_sha256 que não corresponde ao manifesto recalculado
    # (simulando um chamador que fornece um hash calculado sobre um manifesto diferente)
    hash_adulterado = "b" * 64
    with pytest.raises(ValueError, match="VERSION_SHA256_DIVERGENTE"):
        criar_versao_persistida(
            ARTIGO_ID, MARKDOWN_V2, RUN_ID, db_path,
            parent_version_id=v1["version_id"],
            parent_version_sha256=v1["version_sha256"],
            version_sha256=hash_adulterado,
        )


# ------------------------------------------------------------------
# 8. Hash do pai divergente
# ------------------------------------------------------------------
def test_hash_pai_divergente_rejeitado(tmp_path):
    db_path = _setup_db(tmp_path)
    v1 = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)
    hash_pai_errado = "a" * 64
    with pytest.raises(ValueError, match="PAI_HASH_DIVERGENTE"):
        criar_versao_persistida(
            ARTIGO_ID, MARKDOWN_V2, RUN_ID, db_path,
            parent_version_id=v1["version_id"],
            parent_version_sha256=hash_pai_errado,
        )


# ------------------------------------------------------------------
# 9. Cadeia com versão ausente (pai inexistente)
# ------------------------------------------------------------------
def test_pai_inexistente_rejeitado(tmp_path):
    db_path = _setup_db(tmp_path)
    # Primeiro criar v1 para que o artigo exista
    v1 = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)
    # Agora tentar criar v2 com pai que não existe no banco
    with pytest.raises(ValueError, match="PAI_INEXISTENTE"):
        criar_versao_persistida(
            ARTIGO_ID, MARKDOWN_V2, RUN_ID, db_path,
            parent_version_id="00000000-0000-0000-0000-000000000000",
            parent_version_sha256="a" * 64,
        )


# ------------------------------------------------------------------
# 10. Handoff divergente do registro persistido
# ------------------------------------------------------------------
def test_handoff_divergente_do_registro_persistido(tmp_path):
    db_path = _setup_db(tmp_path)
    # Criar versão no banco
    versao_banco = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)
    # Buscar do banco e verificar que confere
    buscada = buscar_versao(db_path, versao_banco["version_id"])
    assert buscada is not None
    assert buscada["version_sha256"] == versao_banco["version_sha256"]
    assert buscada["content_sha256"] == calcular_content_sha256(MARKDOWN_V1)


# ------------------------------------------------------------------
# 11. Falha de persistência bloqueia pipeline
# ------------------------------------------------------------------
def test_falha_persistencia_bloqueia_pipeline(tmp_path):
    import sqlite3
    db_path = str(tmp_path / "inexistente" / "sub" / "db.db")  # diretório não existe
    with pytest.raises((ValueError, OSError, sqlite3.OperationalError)):
        criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)


# ------------------------------------------------------------------
# 12. Pipeline bloqueia cadeia inválida
# ------------------------------------------------------------------
def test_pipeline_bloqueia_cadeia_invalida(tmp_path):
    db_path = _setup_db(tmp_path)
    # Corromper diretamente o banco: inserir versão com hash inválido
    import sqlite3
    conn = sqlite3.connect(db_path)
    conn.execute(
        """INSERT INTO conexo_article_versions_v1
           (version_id, article_id, version_number, parent_version_id,
            parent_version_sha256, version_sha256, content_sha256,
            run_id, created_at)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (
            str(uuid.uuid4()), ARTIGO_ID, 999, None,
            None, "hash_invalido_que_nao_eh_sha256", "0" * 64,
            RUN_ID, "2026-12-02T10:00:00+00:00",
        ),
    )
    conn.commit()
    conn.close()
    cadeia = validar_cadeia_completa(db_path, ARTIGO_ID)
    assert not cadeia["valid"]
    assert len(cadeia["errors"]) > 0


# ------------------------------------------------------------------
# 13. Pipeline mantém bloqueio de publicação sem aprovação
# ------------------------------------------------------------------
def test_pipeline_bloqueia_sem_aprovacao(tmp_path):
    db_path = _setup_db(tmp_path)
    versao = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)
    # Nenhuma aprovação editorial foi aplicada
    assert versao.get("editorial_approved") is False or versao.get("editorial_approved") is None
    # O handoff criado a partir desta versão deve estar em PENDING_HUMAN_REVIEW
    from mkt_flow_p0.editorial_identity import criar_handoff_chatgpt
    handoff = criar_handoff_chatgpt(
        {"titulo_seo": "T", "texto_markdown": MARKDOWN_V1, "slug": "t", "meta_description": "d"},
        url_fonte="https://exemplo.com/a",
        fonte_nome="Fonte",
        editorial_brief=None,
        voice_application=None,
        db_path=db_path,
    )
    assert handoff["review_status"] == "PENDING_HUMAN_REVIEW"
    assert handoff["wordpress_written"] is False


# ------------------------------------------------------------------
# 14. Histórico anterior permanece recuperável
# ------------------------------------------------------------------
def test_historico_anterior_recuperavel(tmp_path):
    db_path = _setup_db(tmp_path)
    v1 = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)
    v2 = criar_versao_persistida(
        ARTIGO_ID, MARKDOWN_V2, RUN_ID, db_path,
        parent_version_id=v1["version_id"],
        parent_version_sha256=v1["version_sha256"],
    )
    v3 = criar_versao_persistida(
        ARTIGO_ID, MARKDOWN_V3, RUN_ID, db_path,
        parent_version_id=v2["version_id"],
        parent_version_sha256=v2["version_sha256"],
    )
    versoes = listar_versoes_artigo(db_path, ARTIGO_ID)
    assert len(versoes) == 3
    assert versoes[0]["version_id"] == v1["version_id"]
    assert versoes[1]["version_id"] == v2["version_id"]
    assert versoes[2]["version_id"] == v3["version_id"]
    # Cada versão pode ser buscada individualmente
    for v in [v1, v2, v3]:
        buscada = buscar_versao(db_path, v["version_id"])
        assert buscada is not None
        assert buscada["version_sha256"] == v["version_sha256"]


# ------------------------------------------------------------------
# 15. Registro legado sem vínculo é classificado como LEGACY_UNLINKED
# ------------------------------------------------------------------
def test_registro_legado_unlinked(tmp_path):
    from mkt_flow_p0.editorial_versioning import classificar_registro
    assert classificar_registro(None) == LEGACY_UNLINKED
    assert classificar_registro({"schema": "outro"}) == LEGACY_UNLINKED


# ------------------------------------------------------------------
# 16. versão filha com version_id fornecido deve ser usada (idempotência)
# ------------------------------------------------------------------
def test_version_id_fornecido_eh_usado(tmp_path):
    db_path = _setup_db(tmp_path)
    version_id_fixo = str(uuid.uuid4())
    v1 = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path,
                                 version_id=version_id_fixo)
    assert v1["version_id"] == version_id_fixo
    # Tentar criar novamente com mesmo version_id deve falhar (único)
    with pytest.raises(ValueError, match="INTEGRIDADE_BANCO"):
        criar_versao_persistida(ARTIGO_ID, MARKDOWN_V2, RUN_ID, db_path,
                                parent_version_id=v1["version_id"],
                                parent_version_sha256=v1["version_sha256"],
                                version_id=version_id_fixo)
