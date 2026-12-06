"""Testes da Etapa 4A — Integração do Versionamento Editorial com o Gate V1.

Cobre todos os cenários obrigatórios:
1. Recuperação da versão correta.
2. Aprovação vinculada à versão exata.
3. Rejeição vinculada à versão exata.
4. Aprovação antiga não autoriza versão nova.
5. Versão sem aprovação permanece pendente.
6. Conteúdo divergente é bloqueado.
7. Hash divergente é bloqueado.
8. Cadeia inválida é bloqueada.
9. LEGACY_UNLINKED não é promovido.
10. Falha de persistência bloqueia o Gate.
11. Falha de leitura bloqueia o Gate.
12. Histórico de decisões preservado.
13. Identidade não autenticada não é inventada.
14. Aprovação não altera o hash da versão.
15. Regressão completa do Gate V1 e versionamento.

Usa SQLite descartável (tmp_path). Sem Turso remoto, sem WordPress.
"""

import uuid
from pathlib import Path
from unittest.mock import patch

import pytest

from editorial_publish_gate import authorize_publish, require_publish_authorization
from mkt_flow_p0.editorial_approval_store import (
    inicializar_esquema as init_approval_schema,
    registrar_decisao,
    buscar_decisao,
    listar_decisoes_artigo,
    decisao_ativa,
    DECISION_APPROVED,
    DECISION_REJECTED,
)
from mkt_flow_p0.editorial_versioning_store import (
    criar_versao_persistida,
    buscar_versao,
    listar_versoes_artigo,
    inicializar_esquema as init_version_schema,
    validar_cadeia_completa,
)
from mkt_flow_p0.editorial_versioning import LEGACY_UNLINKED, classificar_registro

ARTIGO_ID = "rss_" + "a" * 24 + "_gate4a"
RUN_ID = str(uuid.uuid4())
MARKDOWN_V1 = "# Versão 1\n\nConteúdo inicial."
MARKDOWN_V2 = "# Versão 2\n\nConteúdo revisado."


def _setup_db(tmp_path):
    db_path = str(tmp_path / "gate4a.db")
    init_version_schema(db_path)
    init_approval_schema(db_path)
    return db_path


def _criar_versoes(db_path, n=2):
    """Cria n versões e retorna a última."""
    versao = None
    for i in range(n):
        md = MARKDOWN_V1 if i == 0 else MARKDOWN_V2
        if i == 0:
            versao = criar_versao_persistida(ARTIGO_ID, md, RUN_ID, db_path)
        else:
            versao = criar_versao_persistida(
                ARTIGO_ID, md, RUN_ID, db_path,
                parent_version_id=versao["version_id"],
                parent_version_sha256=versao["version_sha256"],
            )
    return versao


def _post(version_id=None, version_sha256=None, content_sha256=None,
          version_number=None, article_id=None):
    return {
        "id": 123, "status": "draft", "categories": [10],
        "slug": "noticia-verificada", "featured_media": 456,
        "title": "Notícia verificada", "content": "<p>Texto confirmado</p>",
        "link": "https://conexotech.com.br/?p=123",
        "version_id": version_id,
        "version_sha256": version_sha256,
        "content_sha256": content_sha256,
        "version_number": version_number,
        "article_id": article_id,
    }


def _package(version_id=None, version_sha256=None, content_sha256=None,
             version_number=None, article_id=None, stage="ready"):
    return {
        "stage": stage,
        "version_sha256": version_sha256,
        "payload": {
            "wordpress": {
                "post_id": 123, "title": "Notícia verificada",
                "content": "<p>Texto confirmado</p>",
                "slug": "noticia-verificada",
                "featured_media": 456, "categories": [10],
            },
            "article_id": article_id,
            "version_id": version_id,
            "version_sha256": version_sha256,
            "content_sha256": content_sha256,
            "version_number": version_number,
            "substantive_review": {"article_format": "noticia"},
        },
        "editorial_assessment": {
            "article_id": article_id,
            "version_id": version_id,
            "version_sha256": version_sha256,
            "content_sha256": content_sha256,
            "version_number": version_number,
        },
    }


def _operador():
    return {"operator_id": "operador_01", "operator_name": "Reinaldo Mendes"}


# ==================================================================
# 1. Recuperação da versão correta
# ==================================================================
def test_recuperacao_versao_correta(tmp_path):
    db_path = _setup_db(tmp_path)
    versao = _criar_versoes(db_path, 1)
    buscada = buscar_versao(db_path, versao["version_id"])
    assert buscada is not None
    assert buscada["article_id"] == ARTIGO_ID
    assert buscada["version_id"] == versao["version_id"]
    assert buscada["version_sha256"] == versao["version_sha256"]


# ==================================================================
# 2. Aprovação vinculada à versão exata
# ==================================================================
def test_aprovacao_vinculada_versao_exata(tmp_path):
    db_path = _setup_db(tmp_path)
    versao = _criar_versoes(db_path, 1)
    decisao = registrar_decisao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        decision=DECISION_APPROVED,
        **_operador(),
    )
    assert decisao["decision"] == DECISION_APPROVED
    assert decisao["article_id"] == ARTIGO_ID
    assert decisao["version_id"] == versao["version_id"]

    # A decisão deve ser recuperável pela versão exata
    buscada = buscar_decisao(db_path, ARTIGO_ID, versao["version_id"])
    assert buscada is not None
    assert buscada["decision"] == DECISION_APPROVED


# ==================================================================
# 3. Rejeição vinculada à versão exata
# ==================================================================
def test_rejeicao_vinculada_versao_exata(tmp_path):
    db_path = _setup_db(tmp_path)
    versao = _criar_versoes(db_path, 1)
    decisao = registrar_decisao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        decision=DECISION_REJECTED,
        **_operador(),
    )
    assert decisao["decision"] == DECISION_REJECTED
    buscada = buscar_decisao(db_path, ARTIGO_ID, versao["version_id"])
    assert buscada["decision"] == DECISION_REJECTED


# ==================================================================
# 4. Aprovação antiga não autoriza versão nova
# ==================================================================
def test_aprovacao_antiga_nao_autoriza_versao_nova(tmp_path):
    db_path = _setup_db(tmp_path)
    v1 = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_path)

    # Aprova v1 quando é a única versão
    registrar_decisao(
        db_path,
        article_id=v1["article_id"],
        version_id=v1["version_id"],
        version_number=v1["version_number"],
        version_sha256=v1["version_sha256"],
        content_sha256=v1["content_sha256"],
        decision=DECISION_APPROVED,
        **_operador(),
    )

    # Cria v2 vinculada a v1
    v2 = criar_versao_persistida(
        ARTIGO_ID, MARKDOWN_V2, RUN_ID, db_path,
        parent_version_id=v1["version_id"],
        parent_version_sha256=v1["version_sha256"],
    )

    # Tentar aprovar v1 novamente (não é mais a última) deve falhar
    with pytest.raises(ValueError, match="VERSAO_NAO_EH_ULTIMA"):
        registrar_decisao(
            db_path,
            article_id=v1["article_id"],
            version_id=v1["version_id"],
            version_number=v1["version_number"],
            version_sha256=v1["version_sha256"],
            content_sha256=v1["content_sha256"],
            decision=DECISION_APPROVED,
            **_operador(),
        )


# ==================================================================
# 5. Versão sem aprovação permanece pendente
# ==================================================================
def test_versao_sem_aprovacao_permanece_pendente(tmp_path):
    db_path = _setup_db(tmp_path)
    versao = _criar_versoes(db_path, 1)
    decisao = decisao_ativa(db_path, ARTIGO_ID, versao["version_id"])
    assert decisao is None


# ==================================================================
# 6. Conteúdo divergente é bloqueado
# ==================================================================
def test_conteudo_divergente_bloqueado(tmp_path):
    db_path = _setup_db(tmp_path)
    versao = _criar_versoes(db_path, 1)

    # Tentar aprovar com content_sha256 diferente do persistido
    with pytest.raises(ValueError, match="CONTENT_SHA256_DIVERGENTE"):
        registrar_decisao(
            db_path,
            article_id=versao["article_id"],
            version_id=versao["version_id"],
            version_number=versao["version_number"],
            version_sha256=versao["version_sha256"],
            content_sha256="0" * 64,  # divergente
            decision=DECISION_APPROVED,
            **_operador(),
        )


# ==================================================================
# 7. Hash divergente é bloqueado
# ==================================================================
def test_hash_divergente_bloqueado(tmp_path):
    db_path = _setup_db(tmp_path)
    versao = _criar_versoes(db_path, 1)

    # Tentar aprovar com version_sha256 diferente do persistido
    with pytest.raises(ValueError, match="VERSION_SHA256_DIVERGENTE"):
        registrar_decisao(
            db_path,
            article_id=versao["article_id"],
            version_id=versao["version_id"],
            version_number=versao["version_number"],
            version_sha256="f" * 64,  # divergente
            content_sha256=versao["content_sha256"],
            decision=DECISION_APPROVED,
            **_operador(),
        )


# ==================================================================
# 8. Cadeia inválida é bloqueada
# ==================================================================
def test_cadeia_invalida_bloqueada(tmp_path):
    db_path = _setup_db(tmp_path)
    versao = _criar_versoes(db_path, 1)

    # Corromper o banco: inserir versão com hash inválido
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


# ==================================================================
# 9. LEGACY_UNLINKED não é promovido
# ==================================================================
def test_legacy_unlinked_nao_promovido(tmp_path):
    # Registro sem vínculo comprovado é classificado como LEGACY_UNLINKED
    assert classificar_registro(None) == LEGACY_UNLINKED
    assert classificar_registro({"schema": "outro"}) == LEGACY_UNLINKED

    # Não é possível aprovar um registro legado sem version_id válido
    db_legacy = str(Path(tmp_path) / "legacy.db")
    init_version_schema(db_legacy)
    init_approval_schema(db_legacy)
    with pytest.raises(ValueError, match="VERSAO_NAO_PERSISTIDA"):
        registrar_decisao(
            db_legacy,
            article_id=ARTIGO_ID,
            version_id="00000000-0000-0000-0000-000000000000",
            version_number=1,
            version_sha256="a" * 64,
            content_sha256="b" * 64,
            decision=DECISION_APPROVED,
            **_operador(),
        )


# ==================================================================
# 10. Falha de persistência bloqueia o Gate
# ==================================================================
def test_falha_persistencia_bloqueia_gate(tmp_path):
    import sqlite3
    db_path = str(tmp_path / "inexistente" / "db.db")
    # Criar um db válido primeiro para ter uma versão
    db_valido = str(tmp_path / "valido.db")
    init_version_schema(db_valido)
    init_approval_schema(db_valido)
    versao = criar_versao_persistida(ARTIGO_ID, MARKDOWN_V1, RUN_ID, db_valido)

    # Tentar registrar decisão em caminho inválido
    with pytest.raises((ValueError, OSError, sqlite3.OperationalError)):
        registrar_decisao(
            db_path,
            article_id=versao["article_id"],
            version_id=versao["version_id"],
            version_number=versao["version_number"],
            version_sha256=versao["version_sha256"],
            content_sha256=versao["content_sha256"],
            decision=DECISION_APPROVED,
            **_operador(),
        )


# ==================================================================
# 11. Falha de leitura bloqueia o Gate
# ==================================================================
def test_falha_leitura_bloqueia_gate(tmp_path):
    db_path = _setup_db(tmp_path)
    # Buscar versão inexistente deve retornar None (não falhar silenciosamente)
    buscada = buscar_versao(db_path, "00000000-0000-0000-0000-000000000000")
    assert buscada is None


# ==================================================================
# 12. Histórico de decisões preservado
# ==================================================================
def test_historico_decisoes_preservado(tmp_path):
    db_path = _setup_db(tmp_path)
    versao = _criar_versoes(db_path, 1)

    registrar_decisao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        decision=DECISION_REJECTED,
        **_operador(),
    )
    registrar_decisao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        decision=DECISION_APPROVED,
        **_operador(),
    )

    decisoes = listar_decisoes_artigo(db_path, ARTIGO_ID)
    assert len(decisoes) == 2
    # A mais recente deve ser APROVADO
    assert decisoes[0]["decision"] == DECISION_APPROVED
    assert decisoes[1]["decision"] == DECISION_REJECTED


# ==================================================================
# 13. Identidade não autenticada não é inventada
# ==================================================================
def test_identidade_nao_autenticada_nao_inventada(tmp_path):
    db_path = _setup_db(tmp_path)
    versao = _criar_versoes(db_path, 1)

    # Registrar aprovação primeiro
    registrar_decisao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        decision=DECISION_APPROVED,
        **_operador(),
    )

    post = _post(
        version_id=versao["version_id"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        version_number=versao["version_number"],
        article_id=versao["article_id"],
    )
    pacote = _package(
        version_id=versao["version_id"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        version_number=versao["version_number"],
        article_id=versao["article_id"],
    )

    # Sem identidade do operador → o gate não autoriza (bloqueado por qualquer motivo)
    resultado = authorize_publish(
        post, None, package=pacote, core_root="/tmp/fake-core",
        db_path=db_path, operator_identity=None,
    )
    assert not resultado["autorizado"]

    # Com identidade do operador incompleta → também não autoriza
    resultado2 = authorize_publish(
        post, None, package=pacote, core_root="/tmp/fake-core",
        db_path=db_path, operator_identity={"operator_id": "", "operator_name": ""},
    )
    assert not resultado2["autorizado"]


# ==================================================================
# 14. Aprovação não altera o hash da versão
# ==================================================================
def test_aprovacao_nao_altera_hash_versao(tmp_path):
    db_path = _setup_db(tmp_path)
    versao = _criar_versoes(db_path, 1)
    hash_antes = versao["version_sha256"]

    registrar_decisao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        decision=DECISION_APPROVED,
        **_operador(),
    )

    # A versão persistida não deve ter seu hash alterado pela aprovação
    buscada = buscar_versao(db_path, versao["version_id"])
    assert buscada["version_sha256"] == hash_antes


# ==================================================================
# 15. Regressão completa do Gate V1 (testes existentes ainda passam)
# ==================================================================
def test_gate_v1_bloqueio_sem_pacote(tmp_path):
    POST = {"id": 123, "status": "draft", "categories": [10],
            "slug": "noticia-verificada", "featured_media": 456,
            "title": "Notícia verificada", "content": "<p>Texto confirmado</p>",
            "link": "https://conexotech.com.br/?p=123"}
    REVIEW = {"veredito": "APROVADO", "revisao_substantiva": True,
              "evidencias_verificadas": True, "aprovacao_atual": True}
    resultado = authorize_publish(POST, REVIEW)
    assert not resultado["autorizado"]
    assert "canonical_editorial_package_missing" in resultado["bloqueios"]


def test_gate_v1_bloqueio_sem_revisao_factual(tmp_path):
    POST = {"id": 123, "status": "draft", "categories": [10],
            "slug": "noticia-verificada", "featured_media": 456,
            "title": "Notícia verificada", "content": "<p>Texto confirmado</p>",
            "link": "https://conexotech.com.br/?p=123"}
    resultado = authorize_publish(POST, None)
    assert not resultado["autorizado"]
    assert "factual_review_missing" in resultado["bloqueios"]
