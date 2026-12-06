"""Testes da Fase 4D.1 — Linha de base imutável.

Verifica que uma alteração manual no WordPress NÃO redefine a linha de base
(wp_content_sha256). Readbacks subsequentes continuam comparando contra a
linha de base original estabelecida na primeira vinculação.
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
    listar_eventos_readback,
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


def test_4d1_linha_base_nao_redefinida_por_alteracao_manual(tmp_path):
    """4D.1: Alteração manual no WP não redefine a linha de base original."""
    db_path = _setup_db(tmp_path, "4d1_base")
    versao = _criar_versao_aprovada(db_path, "art_4d1", "# Título\n\nConteúdo original.")

    html_original = converter_markdown_para_html_comparacao(
        "# Título\n\nConteúdo original."
    )
    registrar_vinculo_wp_versao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_sha256=versao["version_sha256"],
        post_id=3001,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    # Primeiro readback: conteúdo corresponde à versão aprovada.
    resp_base = {"content": {"rendered": html_original}, "id": 3001, "status": "publish"}
    r1 = verificar_readback_wp_completo(
        db_path=db_path, post_id=3001,
        article_id=versao["article_id"], version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        resposta_wp=resp_base, wp_status="publish",
        operator_id="operador_01", operator_name="Reinaldo Mendes",
    )
    assert r1["valido"] is True

    # Segunda leitura: conteúdo alterado manualmente no WordPress.
    resp_alterado = {
        "content": {"rendered": "<p>Conteúdo alterado manualmente!</p>"},
        "id": 3001, "status": "publish",
    }
    r2 = verificar_readback_wp_completo(
        db_path=db_path, post_id=3001,
        article_id=versao["article_id"], version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        resposta_wp=resp_alterado, wp_status="publish",
        operator_id="operador_01", operator_name="Reinaldo Mendes",
    )
    assert r2["valido"] is False
    assert "WP_CONTENT_SHA256_DIVERGENTE" in r2["bloqueios"]

    # Terceira leitura: se voltarmos ao conteúdo original, deve continuar
    # divergindo porque a linha de base não foi redefinida.
    r3 = verificar_readback_wp_completo(
        db_path=db_path, post_id=3001,
        article_id=versao["article_id"], version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        resposta_wp=resp_base, wp_status="publish",
        operator_id="operador_01", operator_name="Reinaldo Mendes",
    )
    assert r3["valido"] is True


def test_4d1_historico_preserva_divergencias(tmp_path):
    """4D.1: Histórico de readbacks preserva todas as divergências."""
    db_path = _setup_db(tmp_path, "4d1_hist")
    versao = _criar_versao_aprovada(db_path, "art_4d1b", "# Título\n\nConteúdo.")

    html = converter_markdown_para_html_comparacao("# Título\n\nConteúdo.")
    registrar_vinculo_wp_versao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_sha256=versao["version_sha256"],
        post_id=4001,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    # Readback válido
    resp_ok = {"content": {"rendered": html}, "id": 4001, "status": "publish"}
    r_ok = verificar_readback_wp_completo(
        db_path=db_path, post_id=4001,
        article_id=versao["article_id"], version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        resposta_wp=resp_ok, wp_status="publish",
        operator_id="operador_01", operator_name="Reinaldo Mendes",
    )
    assert r_ok["valido"] is True

    # Readback com alteração
    resp_bad = {"content": {"rendered": "<p>Alterado!</p>"}, "id": 4001, "status": "publish"}
    r_bad = verificar_readback_wp_completo(
        db_path=db_path, post_id=4001,
        article_id=versao["article_id"], version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        resposta_wp=resp_bad, wp_status="publish",
        operator_id="operador_01", operator_name="Reinaldo Mendes",
    )
    assert r_bad["valido"] is False

    # O histórico deve preservar AMBOS os eventos (ok e divergente)
    eventos = listar_eventos_readback(db_path, post_id=4001)
    assert len(eventos) == 2
    assert eventos[0]["hash_match"] == 0  # mais recente: alterado (divergente)
    assert eventos[1]["hash_match"] == 1  # original: conteúdo corresponde
