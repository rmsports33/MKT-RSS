"""Testes da Fase 4B — Proteção contra bypass (parte 2).

Cenários:
7. Post inexistente.
8. Post associado ao artigo errado.
9. version_id divergente.
10. version_sha256 divergente.
11. content_sha256 divergente.
12. wp_content_sha256 divergente.
"""

import uuid
from pathlib import Path
import os

import pytest

from mkt_flow_p0.editorial_versioning_store import (
    inicializar_esquema,
    inicializar_esquema_wp_link,
    criar_versao_persistida,
    registrar_vinculo_wp_versao,
)
from mkt_flow_p0.editorial_approval_store import (
    inicializar_esquema as init_approval_schema,
    registrar_decisao,
    DECISION_APPROVED,
)
from mkt_flow_p0.editorial_wp_normalize import converter_markdown_para_html_comparacao
from editorial_publish_transition import verificar_readback_wp_completo


def _setup_db(tmp_path, nome):
    db_path = str(tmp_path / f"{nome}.db")
    if os.path.exists(db_path):
        os.remove(db_path)
    inicializar_esquema(db_path)
    inicializar_esquema_wp_link(db_path)
    init_approval_schema(db_path)
    return db_path


def _criar_versao_aprovada(db_path, artigo_id, markdown):
    versao = criar_versao_persistida(
        artigo_id, markdown, str(uuid.uuid4()), db_path
    )
    registrar_decisao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        decision=DECISION_APPROVED,
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )
    return versao


def _registrar_vinculo(db_path, versao, post_id):
    html = converter_markdown_para_html_comparacao(
        versao.get("markdown_original", "# Título\n\nConteúdo.")
    )
    registrar_vinculo_wp_versao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_sha256=versao["version_sha256"],
        post_id=post_id,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )


def test_fase4_post_inexistente(tmp_path):
    """7. Post inexistente."""
    db_path = _setup_db(tmp_path, "fase4_v7")
    versao = _criar_versao_aprovada(db_path, "art_v7", "# Título\n\nConteúdo.")

    resposta_wp = {"content": {"rendered": "<p>Qualquer coisa</p>"}, "id": 9999, "status": "publish"}
    resultado = verificar_readback_wp_completo(
        db_path=db_path,
        post_id=9999,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        resposta_wp=resposta_wp,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )
    assert resultado["valido"] is False
    assert "POST_NAO_VINCULADO" in resultado["bloqueios"]


def test_fase4_post_artigo_errado(tmp_path):
    """8. Post associado ao artigo errado."""
    db_path = _setup_db(tmp_path, "fase4_v8")
    versao = _criar_versao_aprovada(db_path, "art_correto", "# Título\n\nConteúdo.")

    registrar_vinculo_wp_versao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_sha256=versao["version_sha256"],
        post_id=808,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    # Tentar readback com article_id diferente
    resposta_wp = {"content": {"rendered": "<p>Qualquer coisa</p>"}, "id": 808, "status": "publish"}
    resultado = verificar_readback_wp_completo(
        db_path=db_path,
        post_id=808,
        article_id="art_errado",
        version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        resposta_wp=resposta_wp,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )
    assert resultado["valido"] is False
    assert "ARTIGO_ID_DIVERGENTE" in resultado["bloqueios"]


def test_fase4_version_id_divergente(tmp_path):
    """9. version_id divergente."""
    db_path = _setup_db(tmp_path, "fase4_v9")
    versao = _criar_versao_aprovada(db_path, "art_v9", "# Título\n\nConteúdo.")

    registrar_vinculo_wp_versao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_sha256=versao["version_sha256"],
        post_id=909,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    # Tentar readback com version_id diferente
    resposta_wp = {"content": {"rendered": "<p>Qualquer coisa</p>"}, "id": 909, "status": "publish"}
    resultado = verificar_readback_wp_completo(
        db_path=db_path,
        post_id=909,
        article_id=versao["article_id"],
        version_id="00000000-0000-0000-0000-000000000000",
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        resposta_wp=resposta_wp,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )
    assert resultado["valido"] is False
    assert "VERSION_ID_DIVERGENTE" in resultado["bloqueios"]


def test_fase4_version_sha256_divergente(tmp_path):
    """10. version_sha256 divergente."""
    db_path = _setup_db(tmp_path, "fase4_v10")
    versao = _criar_versao_aprovada(db_path, "art_v10", "# Título\n\nConteúdo.")

    registrar_vinculo_wp_versao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_sha256=versao["version_sha256"],
        post_id=1010,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    # Tentar readback com version_sha256 diferente
    resposta_wp = {"content": {"rendered": "<p>Qualquer coisa</p>"}, "id": 1010, "status": "publish"}
    resultado = verificar_readback_wp_completo(
        db_path=db_path,
        post_id=1010,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256="f" * 64,
        content_sha256=versao["content_sha256"],
        resposta_wp=resposta_wp,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )
    assert resultado["valido"] is False
    assert "VERSION_SHA256_DIVERGENTE" in resultado["bloqueios"]


def test_fase4_content_sha256_divergente(tmp_path):
    """11. content_sha256 divergente."""
    db_path = _setup_db(tmp_path, "fase4_v11")
    versao = _criar_versao_aprovada(db_path, "art_v11", "# Título\n\nConteúdo.")

    registrar_vinculo_wp_versao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_sha256=versao["version_sha256"],
        post_id=1111,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    # Tentar readback com content_sha256 diferente
    resposta_wp = {"content": {"rendered": "<p>Qualquer coisa</p>"}, "id": 1111, "status": "publish"}
    resultado = verificar_readback_wp_completo(
        db_path=db_path,
        post_id=1111,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256="a" * 64,
        resposta_wp=resposta_wp,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )
    assert resultado["valido"] is False
    assert "CONTENT_SHA256_DIVERGENTE" in resultado["bloqueios"]


def test_fase4_wp_content_sha256_divergente(tmp_path):
    """12. wp_content_sha256 divergente (conteúdo remoto alterado)."""
    db_path = _setup_db(tmp_path, "fase4_v12")
    versao = _criar_versao_aprovada(db_path, "art_v12", "# Título\n\nConteúdo original.")

    html = converter_markdown_para_html_comparacao("# Título\n\nConteúdo original.")
    registrar_vinculo_wp_versao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_sha256=versao["version_sha256"],
        post_id=1212,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    # Primeiro readback estabelece linha de base
    resp_base = {"content": {"rendered": html}, "id": 1212, "status": "publish"}
    r_base = verificar_readback_wp_completo(
        db_path=db_path, post_id=1212,
        article_id=versao["article_id"], version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        resposta_wp=resp_base, wp_status="publish",
        operator_id="operador_01", operator_name="Reinaldo Mendes",
    )
    assert r_base["valido"] is True

    # Segundo readback com conteúdo alterado (wp_content_sha256 divergente)
    resp_alt = {"content": {"rendered": "<p>Conteúdo alterado!</p>"}, "id": 1212, "status": "publish"}
    r_alt = verificar_readback_wp_completo(
        db_path=db_path, post_id=1212,
        article_id=versao["article_id"], version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        resposta_wp=resp_alt, wp_status="publish",
        operator_id="operador_01", operator_name="Reinaldo Mendes",
    )
    assert r_alt["valido"] is False
    assert "WP_CONTENT_SHA256_DIVERGENTE" in r_alt["bloqueios"]
