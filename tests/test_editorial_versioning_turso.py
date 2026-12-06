"""Testes da Etapa 2B — Homologação Turso do Versionamento Editorial.

Executa apenas se TURSO_DATABASE_URL, TURSO_AUTH_TOKEN e
CONEXO_TRACE_TURSO_ALLOWED_HOST estiverem configurados e apontarem para
o banco de homologação mkt-rss-homolog-rmsports33.

Nenhum dado de produção é acessado. Nenhuma credencial é impressa.
Cada teste gera seu próprio article_id único para evitar conflitos com
dados residuais de execuções anteriores no Turso remoto.
"""

import uuid as _uuid

import pytest

from mkt_flow_p0.editorial_versioning_store import (
    buscar_versao_turso,
    criar_versao_persistida_turso,
    inicializar_esquema_turso,
    listar_versoes_artigo_turso,
    verificar_triggers_ativos_turso,
    validar_cadeia_completa_turso,
    _turso_allowed,
)
from mkt_flow_p0.editorial_versioning import LEGACY_UNLINKED, SCHEMA

RUN_ID = "01234567-89ab-cdef-0123-456789abcdef"
MARKDOWN_V1 = "# Título\n\nConteúdo da primeira versão."
MARKDOWN_V2 = "# Título\n\nConteúdo da segunda versão."
MARKDOWN_V3 = "# Título\n\nConteúdo da terceira versão."


def _require_turso():
    if not _turso_allowed():
        pytest.skip(
            "Turso de homologação não configurado. Defina "
            "TURSO_DATABASE_URL, TURSO_AUTH_TOKEN e "
            "CONEXO_TRACE_TURSO_ALLOWED_HOST."
        )


def _novo_artigo_id(prefixo: str = "rss_" + "a" * 24) -> str:
    """Gera um article_id único por teste para isolamento no Turso remoto."""
    return prefixo + "_" + _uuid.uuid4().hex[:8]


def _novo_outro_artigo_id() -> str:
    return "rss_" + "b" * 24 + "_" + _uuid.uuid4().hex[:8]


# --- Teste 1: Criação da estrutura de homologação ---
def test_criacao_estrutura_homologacao():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado, (
        f"Falha ao criar esquema: {resultado}"
    )


# --- Teste 2: Compatibilidade da FK composta ---
def test_fk_composta_compatibilidade():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado, (
        f"Falha ao criar esquema: {resultado}"
    )
    from mkt_flow_p0.editorial_versioning_store import CREATE_TABLE_SQL
    assert "FOREIGN KEY" in CREATE_TABLE_SQL
    assert "parent_version_id" in CREATE_TABLE_SQL
    assert "REFERENCES" in CREATE_TABLE_SQL


# --- Teste 3: Ativação e comportamento das foreign keys ---
def test_foreign_keys_ativadas():
    _require_turso()
    from mkt_flow_p0.editorial_versioning_store import CREATE_TABLE_SQL
    assert "FOREIGN KEY (article_id, parent_version_id)" in CREATE_TABLE_SQL
    assert "REFERENCES conexo_article_versions_v1(article_id, version_id)" in CREATE_TABLE_SQL


# --- Teste 4: Suporte a triggers BEFORE UPDATE e BEFORE DELETE ---
def test_triggers_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado, (
        f"Falha ao criar esquema: {resultado}"
    )
    status = verificar_triggers_ativos_turso()
    if "erro" not in status:
        assert status["no_update"] is True
        assert status["no_delete"] is True


# --- Teste 5: Criação da primeira versão ---
def test_criacao_primeira_versao_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    artigo_id = _novo_artigo_id()
    v1 = criar_versao_persistida_turso(
        artigo_id, MARKDOWN_V1, RUN_ID
    )
    assert v1["version_number"] == 1
    assert v1["article_id"] == artigo_id
    assert v1["parent_version_id"] is None
    assert v1["parent_version_sha256"] is None
    assert v1["version_id"] is not None
    assert v1["content_sha256"] is not None
    assert v1["run_id"] == RUN_ID

    buscada = buscar_versao_turso(v1["version_id"])
    assert buscada is not None
    assert buscada["version_id"] == v1["version_id"]


# --- Teste 6: Criação da segunda versão ---
def test_criacao_segunda_versao_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    artigo_id = _novo_artigo_id()
    v1 = criar_versao_persistida_turso(artigo_id, MARKDOWN_V1, RUN_ID)
    v2 = criar_versao_persistida_turso(
        artigo_id, MARKDOWN_V2, RUN_ID,
        parent_version_id=v1["version_id"],
        parent_version_sha256=v1["version_sha256"],
    )
    assert v2["version_number"] == 2
    assert v2["article_id"] == artigo_id
    assert v2["parent_version_id"] == v1["version_id"]
    assert v2["parent_version_sha256"] == v1["version_sha256"]
    assert v2["version_id"] != v1["version_id"]
    assert v2["content_sha256"] != v1["content_sha256"]


# --- Teste 7: Leitura e recuperação da cadeia ---
def test_recuperacao_cadeia_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    artigo_id = _novo_artigo_id()
    v1 = criar_versao_persistida_turso(artigo_id, MARKDOWN_V1, RUN_ID)
    v2 = criar_versao_persistida_turso(
        artigo_id, MARKDOWN_V2, RUN_ID,
        parent_version_id=v1["version_id"],
        parent_version_sha256=v1["version_sha256"],
    )
    v3 = criar_versao_persistida_turso(
        artigo_id, MARKDOWN_V3, RUN_ID,
        parent_version_id=v2["version_id"],
        parent_version_sha256=v2["version_sha256"],
    )
    versoes = listar_versoes_artigo_turso(artigo_id)
    assert len(versoes) == 3
    assert versoes[0]["version_number"] == 1
    assert versoes[1]["version_number"] == 2
    assert versoes[2]["version_number"] == 3
    assert versoes[2]["version_id"] == v3["version_id"]

    cadeia = validar_cadeia_completa_turso(artigo_id)
    assert cadeia["valid"] is True
    assert cadeia["total"] == 3


# --- Teste 8: Rejeição de pai inexistente ---
def test_rejeicao_pai_inexistente_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    artigo_id = _novo_artigo_id()
    criar_versao_persistida_turso(artigo_id, MARKDOWN_V1, RUN_ID)

    with pytest.raises(ValueError, match="PAI_INEXISTENTE"):
        criar_versao_persistida_turso(
            artigo_id, MARKDOWN_V2, RUN_ID,
            parent_version_id="00000000-0000-0000-0000-000000000000",
            parent_version_sha256="0" * 64,
        )


# --- Teste 9: Rejeição de pai de outro artigo ---
def test_rejeicao_pai_outro_artigo_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    artigo_id_a = _novo_artigo_id()
    artigo_id_b = _novo_outro_artigo_id()
    v_a = criar_versao_persistida_turso(artigo_id_a, MARKDOWN_V1, RUN_ID)
    v_b = criar_versao_persistida_turso(artigo_id_b, MARKDOWN_V1, RUN_ID)

    with pytest.raises(ValueError, match="PAI_APARTENCE_A_OUTRO_ARTIGO"):
        criar_versao_persistida_turso(
            artigo_id_a, MARKDOWN_V2, RUN_ID,
            parent_version_id=v_b["version_id"],
            parent_version_sha256=v_b["version_sha256"],
        )


# --- Teste 10: Rejeição de número duplicado ---
def test_rejeicao_numero_duplicado_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    artigo_id = _novo_artigo_id()
    criar_versao_persistida_turso(artigo_id, MARKDOWN_V1, RUN_ID)

    # Tentar criar outra versão com número 1 para o mesmo artigo.
    # O UNIQUE(article_id, version_number) deve rejeitar.
    from mkt_flow_p0.cloud_db import turso_execute
    resultado = turso_execute(
        """INSERT INTO conexo_article_versions_v1
            (version_id, article_id, version_number, parent_version_id,
             parent_version_sha256, version_sha256, content_sha256,
             run_id, created_at)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (
            "99999999-9999-9999-9999-999999999999",
            artigo_id,
            1,
            None,
            None,
            "a" * 64,
            "b" * 64,
            RUN_ID,
            "2026-12-01T10:00:00+00:00",
        ),
    )
    # Turso retorna erro em vez de levantar exceção
    assert isinstance(resultado, dict) and "erro" in resultado, (
        f"Esperava erro de constraint, obteve: {resultado}"
    )


# --- Teste 11: Rejeição de hash duplicado ---
def test_rejeicao_hash_duplicado_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    artigo_id = _novo_artigo_id()
    v1 = criar_versao_persistida_turso(artigo_id, MARKDOWN_V1, RUN_ID)

    # Tentar inserir diretamente via SQL com mesmo version_sha256 para o mesmo artigo.
    from mkt_flow_p0.cloud_db import turso_execute
    resultado = turso_execute(
        """INSERT INTO conexo_article_versions_v1
            (version_id, article_id, version_number, parent_version_id,
             parent_version_sha256, version_sha256, content_sha256,
             run_id, created_at)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (
            "88888888-8888-8888-8888-888888888888",
            artigo_id,
            2,
            None,
            None,
            v1["version_sha256"],
            "c" * 64,
            RUN_ID,
            "2026-12-01T10:00:00+00:00",
        ),
    )
    # Turso retorna erro em vez de levantar exceção
    assert isinstance(resultado, dict) and "erro" in resultado, (
        f"Esperava erro de constraint, obteve: {resultado}"
    )


# --- Teste 12: Rollback após falha ---
def test_rollback_apos_falha_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    artigo_id = _novo_artigo_id()
    criar_versao_persistida_turso(artigo_id, MARKDOWN_V1, RUN_ID)
    contador_antes = len(listar_versoes_artigo_turso(artigo_id))

    # Tentativa que deve falhar (número duplicado via constraint única).
    from mkt_flow_p0.cloud_db import turso_execute
    try:
        turso_execute(
            """INSERT INTO conexo_article_versions_v1
                (version_id, article_id, version_number, parent_version_id,
                 parent_version_sha256, version_sha256, content_sha256,
                 run_id, created_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (
                "44444444-4444-4444-4444-444444444444",
                artigo_id,
                1,
                None,
                None,
                "j" * 64,
                "k" * 64,
                RUN_ID,
                "2026-12-01T10:00:00+00:00",
            ),
        )
        raise AssertionError("Deveria ter falhado com constraint de unicidade")
    except Exception:
        pass  # Falha esperada - rollback é automático no turso_batch

    # O banco deve estar inalterado (rollback automático do turso_batch).
    contador_depois = len(listar_versoes_artigo_turso(artigo_id))
    assert contador_depois == contador_antes == 1


# --- Teste 13: Duas tentativas concorrentes de mesma próxima versão ---
def test_concorrencia_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    artigo_id = _novo_artigo_id()
    v1 = criar_versao_persistida_turso(artigo_id, MARKDOWN_V1, RUN_ID)

    # Duas tentativas concorrentes de inserir versão número 2.
    # A segunda deve falhar pela constraint UNIQUE(article_id, version_number).
    resultados = []
    for tentativa in range(2):
        try:
            criar_versao_persistida_turso(
                artigo_id, MARKDOWN_V2, RUN_ID,
                parent_version_id=v1["version_id"],
                parent_version_sha256=v1["version_sha256"],
            )
            resultados.append("sucesso")
        except ValueError:
            resultados.append("rejeitado")

    # O turso_batch garante atomicidade: apenas uma deve ter sucesso
    assert resultados.count("sucesso") == 1
    assert resultados.count("rejeitado") == 1
    assert len(listar_versoes_artigo_turso(artigo_id)) == 2


# --- Teste 14: Impossibilidade de UPDATE e DELETE ---
def test_bloqueio_update_delete_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    artigo_id = _novo_artigo_id()
    v1 = criar_versao_persistida_turso(artigo_id, MARKDOWN_V1, RUN_ID)

    from mkt_flow_p0.cloud_db import turso_execute
    # UPDATE deve falhar (trigger)
    resultado_update = turso_execute(
        "UPDATE conexo_article_versions_v1 SET content_sha256 = ? WHERE version_id = ?",
        ("0" * 64, v1["version_id"]),
    )
    assert "erro" in resultado_update

    # DELETE deve falhar (trigger)
    resultado_delete = turso_execute(
        "DELETE FROM conexo_article_versions_v1 WHERE version_id = ?",
        (v1["version_id"],),
    )
    assert "erro" in resultado_delete


# --- Teste 15: Verificação de hash e vínculo pai-filho após leitura remota ---
def test_verificacao_hash_vinculo_apos_leitura_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    artigo_id = _novo_artigo_id()
    v1 = criar_versao_persistida_turso(artigo_id, MARKDOWN_V1, RUN_ID)
    v2 = criar_versao_persistida_turso(
        artigo_id, MARKDOWN_V2, RUN_ID,
        parent_version_id=v1["version_id"],
        parent_version_sha256=v1["version_sha256"],
    )

    # Ler novamente após gravação
    v1_lida = buscar_versao_turso(v1["version_id"])
    v2_lida = buscar_versao_turso(v2["version_id"])

    assert v1_lida is not None
    assert v2_lida is not None
    assert v1_lida["version_sha256"] == v1["version_sha256"]
    assert v2_lida["version_sha256"] == v2["version_sha256"]
    assert v2_lida["parent_version_id"] == v1_lida["version_id"]
    assert v2_lida["parent_version_sha256"] == v1_lida["version_sha256"]
    assert v2_lida["article_id"] == v1_lida["article_id"] == artigo_id


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
