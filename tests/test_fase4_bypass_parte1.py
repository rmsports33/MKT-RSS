"""Testes da Fase 4B — Proteção contra bypass e readback integrado.

Cenários obrigatórios (primeiro lote):
1. Vínculo inicial post-versão.
2. Várias versões associadas ao mesmo post.
3. Duplicidade da mesma associação bloqueada.
4. Recuperação da versão correta.
5. Conteúdo remoto correspondente.
6. Alteração manual detectada.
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
    buscar_vinculo_wp_por_post,
    listar_vinculos_wp_por_artigo,
    listar_vinculos_wp_por_versao,
    listar_vinculos_wp_por_post,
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


def test_fase4_vinculo_inicial_post_versao(tmp_path):
    """1. Vínculo inicial post-versão."""
    db_path = _setup_db(tmp_path, "fase4_v1")
    versao = _criar_versao_aprovada(db_path, "art_v1", "# Título\n\nConteúdo.")

    registrar_vinculo_wp_versao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_sha256=versao["version_sha256"],
        post_id=101,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    vinculo = buscar_vinculo_wp_por_post(db_path, 101)
    assert vinculo is not None
    assert vinculo["article_id"] == versao["article_id"]
    assert vinculo["version_id"] == versao["version_id"]
    assert vinculo["version_sha256"] == versao["version_sha256"]
    assert vinculo["post_id"] == 101


def test_fase4_varias_versoes_mesmo_post(tmp_path):
    """2. Várias versões associadas ao mesmo post."""
    db_path = _setup_db(tmp_path, "fase4_v2")
    v1 = _criar_versao_aprovada(db_path, "art_v2", "# V1\n\nConteúdo 1.")
    v2 = criar_versao_persistida(
        "art_v2", "# V2\n\nConteúdo 2.", str(uuid.uuid4()), db_path,
        parent_version_id=v1["version_id"],
        parent_version_sha256=v1["version_sha256"],
    )
    registrar_decisao(
        db_path,
        article_id=v2["article_id"],
        version_id=v2["version_id"],
        version_number=v2["version_number"],
        version_sha256=v2["version_sha256"],
        content_sha256=v2["content_sha256"],
        decision=DECISION_APPROVED,
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    registrar_vinculo_wp_versao(
        db_path,
        article_id=v1["article_id"],
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        post_id=202,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )
    registrar_vinculo_wp_versao(
        db_path,
        article_id=v2["article_id"],
        version_id=v2["version_id"],
        version_sha256=v2["version_sha256"],
        post_id=202,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    vinculos = listar_vinculos_wp_por_post(db_path, 202)
    # O mais recente vem primeiro
    assert len(vinculos) == 2
    ids = {v["version_id"] for v in vinculos}
    assert ids == {v1["version_id"], v2["version_id"]}


def test_fase4_duplicidade_bloqueada(tmp_path):
    """3. Duplicidade da mesma associação bloqueada."""
    db_path = _setup_db(tmp_path, "fase4_v3")
    versao = _criar_versao_aprovada(db_path, "art_v3", "# Título\n\nConteúdo.")

    registrar_vinculo_wp_versao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_sha256=versao["version_sha256"],
        post_id=303,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    # Mesma associação (mesmo post + versão + hash) deve falhar por índice único
    with pytest.raises(Exception):
        registrar_vinculo_wp_versao(
            db_path,
            article_id=versao["article_id"],
            version_id=versao["version_id"],
            version_sha256=versao["version_sha256"],
            post_id=303,
            wp_status="publish",
            operator_id="operador_01",
            operator_name="Reinaldo Mendes",
        )


def test_fase4_recuperacao_versao_correta(tmp_path):
    """4. Recuperação da versão correta."""
    db_path = _setup_db(tmp_path, "fase4_v4")
    versao = _criar_versao_aprovada(db_path, "art_v4", "# Título\n\nConteúdo.")

    registrar_vinculo_wp_versao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_sha256=versao["version_sha256"],
        post_id=404,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    vinculo = buscar_vinculo_wp_por_post(db_path, 404)
    assert vinculo["version_id"] == versao["version_id"]
    assert vinculo["article_id"] == "art_v4"


def test_fase4_conteudo_remoto_correspondente(tmp_path):
    """5. Conteúdo remoto correspondente."""
    db_path = _setup_db(tmp_path, "fase4_v5")
    versao = _criar_versao_aprovada(db_path, "art_v5", "# Título\n\nConteúdo.")

    html = converter_markdown_para_html_comparacao("# Título\n\nConteúdo.")
    registrar_vinculo_wp_versao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_sha256=versao["version_sha256"],
        post_id=505,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    resposta_wp = {"content": {"rendered": html}, "id": 505, "status": "publish"}
    resultado = verificar_readback_wp_completo(
        db_path=db_path,
        post_id=505,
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
    assert resultado["valido"] is True


def test_fase4_alteracao_manual_detectada(tmp_path):
    """6. Alteração manual detectada."""
    db_path = _setup_db(tmp_path, "fase4_v6")
    versao = _criar_versao_aprovada(db_path, "art_v6", "# Título\n\nConteúdo original.")

    html = converter_markdown_para_html_comparacao("# Título\n\nConteúdo original.")
    registrar_vinculo_wp_versao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_sha256=versao["version_sha256"],
        post_id=606,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    # Primeiro readback estabelece linha de base
    resp_base = {"content": {"rendered": html}, "id": 606, "status": "publish"}
    r_base = verificar_readback_wp_completo(
        db_path=db_path, post_id=606,
        article_id=versao["article_id"], version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        resposta_wp=resp_base, wp_status="publish",
        operator_id="operador_01", operator_name="Reinaldo Mendes",
    )
    assert r_base["valido"] is True

    # Segundo readback com conteúdo alterado
    resp_alt = {"content": {"rendered": "<p>Conteúdo alterado!</p>"}, "id": 606, "status": "publish"}
    r_alt = verificar_readback_wp_completo(
        db_path=db_path, post_id=606,
        article_id=versao["article_id"], version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        resposta_wp=resp_alt, wp_status="publish",
        operator_id="operador_01", operator_name="Reinaldo Mendes",
    )
    assert r_alt["valido"] is False
    assert "WP_CONTENT_SHA256_DIVERGENTE" in r_alt["bloqueios"]
