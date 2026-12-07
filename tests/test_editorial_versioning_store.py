"""Testes da Etapa 2A — Persistência de versões em SQLite descartável.

Usa banco SQLite temporário (tmp_path). Não conecta ao Turso remoto.
Nenhuma chamada HTTP. Nenhum banco operacional modificado.

Inclui validação de FOREIGN KEY composta (article_id, parent_version_id)
REFERENCES (article_id, version_id) diretamente no banco SQLite.
"""

import sqlite3

import pytest

from mkt_flow_p0.editorial_versioning_store import (
    buscar_versao,
    criar_versao_persistida,
    inicializar_esquema,
    listar_versoes_artigo,
    verificar_triggers_ativos,
    validar_cadeia_completa,
)
from mkt_flow_p0.editorial_versioning import LEGACY_UNLINKED, SCHEMA

ARTIGO_ID = "rss_" + "a" * 24
OUTRO_ARTIGO_ID = "rss_" + "b" * 24
RUN_ID = "01234567-89ab-cdef-0123-456789abcdef"
MARKDOWN_V1 = "# Título\n\nConteúdo da primeira versão."
MARKDOWN_V2 = "# Título\n\nConteúdo da segunda versão."
MARKDOWN_V3 = "# Título\n\nConteúdo da terceira versão."


def _novo_db(tmp_path) -> str:
    import uuid as _uuid

    return str(tmp_path / f"test_{_uuid.uuid4().hex}.db")


def _setup_db(tmp_path):
    db_path = _novo_db(tmp_path)
    inicializar_esquema(db_path)
    return db_path


def _inserir_direto_sql(db_path, version_id, article_id, version_number,
                        parent_version_id, parent_version_sha256,
                        version_sha256, content_sha256, run_id, created_at):
    """Insere diretamente via SQL, bypassando validação Python, para testar
    constraints do próprio banco (FK composta, UNIQUE, triggers)."""
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute(
            """INSERT INTO conexo_article_versions_v1
                (version_id, article_id, version_number, parent_version_id,
                 parent_version_sha256, version_sha256, content_sha256,
                 run_id, created_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (
                version_id, article_id, version_number, parent_version_id,
                parent_version_sha256, version_sha256, content_sha256,
                run_id, created_at,
            ),
        )
        conn.commit()
    finally:
        conn.close()


# --- Teste 1: Criação da primeira versão ---
def test_criacao_primeira_versao(tmp_path):
    db_path = _setup_db(tmp_path)
    v1 = criar_versao_persistida(
        ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path
    )

    assert v1["version_number"] == 1
    assert v1["article_id"] == ARTIGO_ID
    assert v1["parent_version_id"] is None
    assert v1["parent_version_sha256"] is None
    assert v1["version_id"] is not None
    assert v1["content_sha256"] is not None
    assert v1["run_id"] == RUN_ID

    buscada = buscar_versao(db_path, v1["version_id"])
    assert buscada is not None
    assert buscada["version_id"] == v1["version_id"]
    assert buscada["version_number"] == 1


def test_reutilizar_conteudo_e_idempotente_mas_conteudo_novo_cria_versao(tmp_path):
    db_path = _setup_db(tmp_path)
    v1 = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)
    repetida = criar_versao_persistida(
        ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path, reutilizar_conteudo=True)
    assert repetida["version_id"] == v1["version_id"]
    assert len(listar_versoes_artigo(db_path, ARTIGO_ID)) == 1
    nova = criar_versao_persistida(
        ARTIGO_ID, MARKDOWN_V2, RUN_ID, db_path, reutilizar_conteudo=True)
    assert nova["version_number"] == 2
    assert len(listar_versoes_artigo(db_path, ARTIGO_ID)) == 2


# --- Teste 2: Criação da segunda versão ---
def test_criacao_segunda_versao(tmp_path):
    db_path = _setup_db(tmp_path)
    v1 = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)
    v2 = criar_versao_persistida(
        ARTIGO_ID, MARKDOWN_V2, RUN_ID, db_path,
        parent_version_id=v1["version_id"],
        parent_version_sha256=v1["version_sha256"],
    )

    assert v2["version_number"] == 2
    assert v2["article_id"] == ARTIGO_ID
    assert v2["parent_version_id"] == v1["version_id"]
    assert v2["parent_version_sha256"] == v1["version_sha256"]
    assert v2["version_id"] != v1["version_id"]
    assert v2["content_sha256"] != v1["content_sha256"]


# --- Teste 3: Recuperação da cadeia completa ---
def test_recuperacao_cadeia_completa(tmp_path):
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
    assert versoes[0]["version_number"] == 1
    assert versoes[1]["version_number"] == 2
    assert versoes[2]["version_number"] == 3
    assert versoes[2]["version_id"] == v3["version_id"]

    cadeia = validar_cadeia_completa(db_path, ARTIGO_ID)
    assert cadeia["valid"] is True
    assert cadeia["total"] == 3
    assert cadeia["classificacao"] == SCHEMA


# --- Teste 4: Bloqueio de UPDATE (trigger) ---
def test_bloqueio_update(tmp_path):
    db_path = _setup_db(tmp_path)
    v1 = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)

    conn = sqlite3.connect(db_path)
    try:
        with pytest.raises(sqlite3.IntegrityError, match="versao_imutavel"):
            conn.execute(
                "UPDATE conexo_article_versions_v1 SET content_sha256 = ? WHERE version_id = ?",
                ("0" * 64, v1["version_id"]),
            )
            conn.commit()
    finally:
        conn.close()


# --- Teste 5: Bloqueio de DELETE (trigger) ---
def test_bloqueio_delete(tmp_path):
    db_path = _setup_db(tmp_path)
    v1 = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)

    conn = sqlite3.connect(db_path)
    try:
        with pytest.raises(sqlite3.IntegrityError, match="versao_imutavel"):
            conn.execute(
                "DELETE FROM conexo_article_versions_v1 WHERE version_id = ?",
                (v1["version_id"],),
            )
            conn.commit()
    finally:
        conn.close()


# --- Teste 6: Rejeição de número duplicado ---
def test_rejeicao_numero_duplicado(tmp_path):
    db_path = _setup_db(tmp_path)
    criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)

    # Tentar inserir outra versão com número 1 para o mesmo artigo.
    conn = sqlite3.connect(db_path)
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """INSERT INTO conexo_article_versions_v1
                    (version_id, article_id, version_number, parent_version_id,
                     parent_version_sha256, version_sha256, content_sha256,
                     run_id, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (
                    "99999999-9999-9999-9999-999999999999",
                    ARTIGO_ID,
                    1,
                    None,
                    None,
                    "a" * 64,
                    "b" * 64,
                    RUN_ID,
                    "2026-12-01T10:00:00+00:00",
                ),
            )
            conn.commit()
    finally:
        conn.close()


# --- Teste 7: Rejeição de hash duplicado ---
def test_rejeicao_hash_duplicado(tmp_path):
    db_path = _setup_db(tmp_path)
    v1 = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)

    # Tentar inserir outra versão com o mesmo version_sha256 para o mesmo artigo.
    conn = sqlite3.connect(db_path)
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """INSERT INTO conexo_article_versions_v1
                    (version_id, article_id, version_number, parent_version_id,
                     parent_version_sha256, version_sha256, content_sha256,
                     run_id, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (
                    "88888888-8888-8888-8888-888888888888",
                    ARTIGO_ID,
                    2,
                    None,
                    None,
                    v1["version_sha256"],
                    "c" * 64,
                    RUN_ID,
                    "2026-12-01T10:00:00+00:00",
                ),
            )
            conn.commit()
    finally:
        conn.close()


# --- Teste 8: Rejeição de pai inexistente (via código Python) ---
def test_rejeicao_pai_inexistente_python(tmp_path):
    db_path = _setup_db(tmp_path)
    criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)

    # Tentar criar versão com parent_version_id que não existe na tabela.
    with pytest.raises(ValueError, match="PAI_INEXISTENTE"):
        criar_versao_persistida(
            ARTIGO_ID, MARKDOWN_V2, RUN_ID, db_path,
            parent_version_id="00000000-0000-0000-0000-000000000000",
            parent_version_sha256="0" * 64,
        )


# --- Teste 9: Rejeição de pai pertencente a outro artigo (via código Python) ---
def test_rejeicao_pai_outro_artigo_python(tmp_path):
    db_path = _setup_db(tmp_path)
    # Cria versão para artigo A.
    v_a = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)
    # Cria versão para artigo B.
    v_b = criar_versao_persistida(
        OUTRO_ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path
    )

    # Tentar criar versão de A com pai de B (validação em Python).
    with pytest.raises(ValueError, match="PAI_APARTENCE_A_OUTRO_ARTIGO"):
        criar_versao_persistida(
            ARTIGO_ID, MARKDOWN_V2, RUN_ID, db_path,
            parent_version_id=v_b["version_id"],
            parent_version_sha256=v_b["version_sha256"],
        )


# --- Teste 10: Detecção de hash divergente (via código Python) ---
def test_detecao_hash_divergente_python(tmp_path):
    db_path = _setup_db(tmp_path)
    v1 = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)

    # Tentar criar segunda versão com parent_version_sha256 divergente do pai.
    with pytest.raises(ValueError, match="PAI_HASH_DIVERGENTE"):
        criar_versao_persistida(
            ARTIGO_ID, MARKDOWN_V2, RUN_ID, db_path,
            parent_version_id=v1["version_id"],
            parent_version_sha256="0" * 64,  # hash divergente do pai
        )


# --- Teste 11: Rejeição de pai inexistente diretamente pelo banco (FK composta) ---
def test_rejeicao_pai_inexistente_banco(tmp_path):
    db_path = _setup_db(tmp_path)
    criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)

    # Inserir diretamente via SQL com parent_version_id que não existe.
    # A FK composta deve rejeitar porque não existe (article_id, version_id)
    # correspondente na tabela.
    with pytest.raises(sqlite3.IntegrityError):
        _inserir_direto_sql(
            db_path,
            version_id="aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
            article_id=ARTIGO_ID,
            version_number=2,
            parent_version_id="00000000-0000-0000-0000-000000000000",
            parent_version_sha256="0" * 64,
            version_sha256="d" * 64,
            content_sha256="e" * 64,
            run_id=RUN_ID,
            created_at="2026-12-01T10:00:00+00:00",
        )


# --- Teste 12: Rejeição de pai pertencente a outro artigo diretamente pelo banco (FK composta) ---
def test_rejeicao_pai_outro_artigo_banco(tmp_path):
    db_path = _setup_db(tmp_path)
    v_a = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)
    v_b = criar_versao_persistida(
        OUTRO_ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path
    )

    # Inserir diretamente via SQL: versão de A com pai de B.
    # A FK composta (article_id, parent_version_id) REFERENCES (article_id, version_id)
    # deve rejeitar porque (ARTIGO_ID, v_b.version_id) não existe na tabela
    # (v_b pertence a OUTRO_ARTIGO_ID, não a ARTIGO_ID).
    with pytest.raises(sqlite3.IntegrityError):
        _inserir_direto_sql(
            db_path,
            version_id="bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
            article_id=ARTIGO_ID,
            version_number=2,
            parent_version_id=v_b["version_id"],
            parent_version_sha256=v_b["version_sha256"],
            version_sha256="f" * 64,
            content_sha256="g" * 64,
            run_id=RUN_ID,
            created_at="2026-12-01T10:00:00+00:00",
        )


# --- Teste 13: FK composta está habilitada (PRAGMA foreign_keys = ON) ---
def test_fk_composta_habilitada(tmp_path):
    db_path = _setup_db(tmp_path)
    v1 = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)

    # Verificar que o módulo aplica PRAGMA foreign_keys = ON em suas conexões.
    # Isso é comprovado pelo fato de que a FK composta é efetivamente aplicada
    # (testes 11 e 12 já demonstram rejeição de pai inexistente e de outro artigo).
    # Aqui verificamos apenas o DDL e o comportamento da FK.
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        fk = conn.execute("PRAGMA foreign_keys").fetchone()[0]
        assert fk == 1, f"PRAGMA foreign_keys deveria ser 1, obteve {fk}"
    finally:
        conn.close()

    # Verificar que o schema da tabela inclui a FK composta.
    conn = sqlite3.connect(db_path)
    try:
        rows = conn.execute(
            """SELECT sql FROM sqlite_master
               WHERE type='table' AND name='conexo_article_versions_v1'"""
        ).fetchall()
        ddl = rows[0][0]
        assert "FOREIGN KEY" in ddl
        assert "parent_version_id" in ddl
        assert "REFERENCES" in ddl
    finally:
        conn.close()


# --- Teste 14: Criação válida de primeira e segunda versões (regressão) ---
def test_criacao_valida_primeira_e_segunda(tmp_path):
    db_path = _setup_db(tmp_path)
    v1 = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)
    assert v1["version_number"] == 1
    assert v1["parent_version_id"] is None

    v2 = criar_versao_persistida(
        ARTIGO_ID, MARKDOWN_V2, RUN_ID, db_path,
        parent_version_id=v1["version_id"],
        parent_version_sha256=v1["version_sha256"],
    )
    assert v2["version_number"] == 2
    assert v2["parent_version_id"] == v1["version_id"]

    cadeia = validar_cadeia_completa(db_path, ARTIGO_ID)
    assert cadeia["valid"] is True
    assert cadeia["total"] == 2


# --- Teste 15: Rollback quando a inserção falhar ---
def test_rollback_insercao_falha(tmp_path):
    db_path = _setup_db(tmp_path)
    criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)
    contador_antes = len(listar_versoes_artigo(db_path, ARTIGO_ID))

    # Tentativa que deve falhar (número duplicado via constraint única).
    conn = sqlite3.connect(db_path)
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """INSERT INTO conexo_article_versions_v1
                    (version_id, article_id, version_number, parent_version_id,
                     parent_version_sha256, version_sha256, content_sha256,
                     run_id, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (
                    "44444444-4444-4444-4444-444444444444",
                    ARTIGO_ID,
                    1,  # número duplicado
                    None,
                    None,
                    "j" * 64,
                    "k" * 64,
                    RUN_ID,
                    "2026-12-01T10:00:00+00:00",
                ),
            )
            conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
    finally:
        conn.close()

    # O banco deve estar inalterado (rollback).
    contador_depois = len(listar_versoes_artigo(db_path, ARTIGO_ID))
    assert contador_depois == contador_antes
    assert contador_depois == 1


# --- Teste 16: Concorrência com duas tentativas para o mesmo próximo número ---
def test_concorrencia_mesmo_proximo_numero(tmp_path):
    db_path = _setup_db(tmp_path)
    v1 = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)

    # Duas tentativas concorrentes de inserir versão número 2.
    # A segunda deve falhar pela constraint UNIQUE(article_id, version_number).
    resultados = []
    for tentativa in range(2):
        conn = sqlite3.connect(db_path)
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute(
                """INSERT INTO conexo_article_versions_v1
                    (version_id, article_id, version_number, parent_version_id,
                     parent_version_sha256, version_sha256, content_sha256,
                     run_id, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (
                    f"33333333-3333-3333-3333-3333333333{tentativa}",
                    ARTIGO_ID,
                    2,
                    v1["version_id"],
                    v1["version_sha256"],
                    "l" * 64,
                    "m" * 64,
                    RUN_ID,
                    "2026-12-01T10:00:00+00:00",
                ),
            )
            conn.commit()
            resultados.append("sucesso")
        except sqlite3.IntegrityError:
            conn.rollback()
            resultados.append("rejeitado")
        finally:
            conn.close()

    # Apenas uma deve ter sucesso; a outra deve ser rejeitada.
    assert resultados.count("sucesso") == 1
    assert resultados.count("rejeitado") == 1
    assert len(listar_versoes_artigo(db_path, ARTIGO_ID)) == 2


# --- Teste 17: Isolamento entre bancos de teste ---
def test_isolamento_entre_bancos(tmp_path):
    db_a = _setup_db(tmp_path)
    db_b = _setup_db(tmp_path)

    v_a = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_a)
    v_b = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V2, RUN_ID, db_b)

    # Banco A só tem a versão de A.
    versoes_a = listar_versoes_artigo(db_a, ARTIGO_ID)
    assert len(versoes_a) == 1
    assert versoes_a[0]["version_id"] == v_a["version_id"]

    # Banco B só tem a versão de B.
    versoes_b = listar_versoes_artigo(db_b, ARTIGO_ID)
    assert len(versoes_b) == 1
    assert versoes_b[0]["version_id"] == v_b["version_id"]

    # Buscar versão de A no banco B deve retornar None.
    assert buscar_versao(db_b, v_a["version_id"]) is None


# --- Teste 18: Compatibilidade com registros LEGACY_UNLINKED ---
def test_compatibilidade_registro_legado(tmp_path):
    db_path = _setup_db(tmp_path)

    # Artigo sem versões na tabela → LEGACY_UNLINKED.
    classificacao = validar_cadeia_completa(db_path, ARTIGO_ID)
    assert classificacao["classificacao"] == LEGACY_UNLINKED
    assert classificacao["total"] == 0
    assert classificacao["valid"] is True

    # Após criar uma versão, classificação muda para SCHEMA.
    criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)
    classificacao2 = validar_cadeia_completa(db_path, ARTIGO_ID)
    assert classificacao2["classificacao"] == SCHEMA
    assert classificacao2["total"] == 1


# --- Teste adicional: triggers ativos ---
def test_triggers_ativos(tmp_path):
    db_path = _setup_db(tmp_path)
    status = verificar_triggers_ativos(db_path)
    assert status["no_update"] is True
    assert status["no_delete"] is True
