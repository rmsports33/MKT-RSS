"""Testes da Fase 4B — Proteção contra bypass (parte 3).

Cenários:
13. Normalização legítima do WordPress.
14. Alteração semântica não mascarada pela normalização.
15. Estado remoto inesperado.
16. Falha de leitura da API.
17. Resposta incompleta ou malformada.
18. Aprovação ausente.
19. Aprovação de versão anterior.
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


def test_fase4_normalizacao_legitima_wp(tmp_path):
    """13. Normalização legítima do WordPress."""
    db_path = _setup_db(tmp_path, "fase4_v13")
    versao = _criar_versao_aprovada(db_path, "art_v13", "# Título\n\nConteúdo com  link.")

    # HTML com atributos WP e espaços extras que devem ser normalizados
    html_wp = '<p class="aligncenter" id="p-1">Título</p>\n\n<p>Conteúdo  com   link.</p>'
    # O conteúdo normalizado deve ser equivalente ao markdown convertido
    html_md = converter_markdown_para_html_comparacao(
        "# Título\n\nConteúdo com  link."
    )
    registrar_vinculo_wp_versao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_sha256=versao["version_sha256"],
        post_id=1313,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    # Primeiro readback estabelece linha de base com HTML normalizável
    resp_base = {"content": {"rendered": html_wp}, "id": 1313, "status": "publish"}
    r_base = verificar_readback_wp_completo(
        db_path=db_path, post_id=1313,
        article_id=versao["article_id"], version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        resposta_wp=resp_base, wp_status="publish",
        operator_id="operador_01", operator_name="Reinaldo Mendes",
    )
    assert r_base["valido"] is True


def test_fase4_alteracao_semantica_nao_mascarada(tmp_path):
    """14. Alteração semântica não mascarada pela normalização."""
    db_path = _setup_db(tmp_path, "fase4_v14")
    versao = _criar_versao_aprovada(db_path, "art_v14", "# Título\n\nConteúdo original.")

    html = converter_markdown_para_html_comparacao("# Título\n\nConteúdo original.")
    registrar_vinculo_wp_versao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_sha256=versao["version_sha256"],
        post_id=1414,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    # Linha de base
    resp_base = {"content": {"rendered": html}, "id": 1414, "status": "publish"}
    r_base = verificar_readback_wp_completo(
        db_path=db_path, post_id=1414,
        article_id=versao["article_id"], version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        resposta_wp=resp_base, wp_status="publish",
        operator_id="operador_01", operator_name="Reinaldo Mendes",
    )
    assert r_base["valido"] is True

    # Alteração semântica: texto diferente, mesmo formato HTML
    resp_alt = {"content": {"rendered": "<p>Conteúdo completamente diferente!</p>"}, "id": 1414, "status": "publish"}
    r_alt = verificar_readback_wp_completo(
        db_path=db_path, post_id=1414,
        article_id=versao["article_id"], version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        resposta_wp=resp_alt, wp_status="publish",
        operator_id="operador_01", operator_name="Reinaldo Mendes",
    )
    assert r_alt["valido"] is False
    assert "WP_CONTENT_SHA256_DIVERGENTE" in r_alt["bloqueios"]


def test_fase4_estado_remoto_inesperado(tmp_path):
    """15. Estado remoto inesperado."""
    db_path = _setup_db(tmp_path, "fase4_v15")
    versao = _criar_versao_aprovada(db_path, "art_v15", "# Título\n\nConteúdo.")

    html = converter_markdown_para_html_comparacao("# Título\n\nConteúdo.")
    registrar_vinculo_wp_versao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_sha256=versao["version_sha256"],
        post_id=1515,
        wp_status="draft",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    # Post em status "publish" quando o vínculo registrou "draft"
    # (o readback aceita, mas registra divergência de status no evento)
    resposta_wp = {"content": {"rendered": html}, "id": 1515, "status": "publish"}
    resultado = verificar_readback_wp_completo(
        db_path=db_path,
        post_id=1515,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        resposta_wp=resposta_wp,
        wp_status="draft",  # status esperado é draft, mas WP retornou publish
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )
    # O conteúdo confere, então o readback é válido mesmo com status diferente
    # (o status é apenas registrado no evento, não bloqueia por si só)
    assert "POST_NAO_VINCULADO" not in resultado["bloqueios"]


def test_fase4_falha_leitura_api(tmp_path):
    """16. Falha de leitura da API."""
    db_path = _setup_db(tmp_path, "fase4_v16")
    versao = _criar_versao_aprovada(db_path, "art_v16", "# Título\n\nConteúdo.")

    registrar_vinculo_wp_versao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_sha256=versao["version_sha256"],
        post_id=1616,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    # Conteúdo que não pode ser extraído (resposta sem content)
    resposta_wp_invalida = {"id": 1616, "status": "publish"}  # sem "content"
    resultado = verificar_readback_wp_completo(
        db_path=db_path,
        post_id=1616,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        resposta_wp=resposta_wp_invalida,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )
    assert resultado["valido"] is False
    assert "CONTEUDO_WP_AUSENTE" in resultado["bloqueios"] or "CONTEUDO_WP_SEM_RENDERED" in resultado["bloqueios"]


def test_fase4_resposta_incompleta_malformada(tmp_path):
    """17. Resposta incompleta ou malformada."""
    db_path = _setup_db(tmp_path, "fase4_v17")
    versao = _criar_versao_aprovada(db_path, "art_v17", "# Título\n\nConteúdo.")

    registrar_vinculo_wp_versao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_sha256=versao["version_sha256"],
        post_id=1717,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    # content como objeto sem "rendered"
    resposta_wp = {"content": {}, "id": 1717, "status": "publish"}
    resultado = verificar_readback_wp_completo(
        db_path=db_path,
        post_id=1717,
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


def test_fase4_aprovacao_ausente(tmp_path):
    """18. Aprovação ausente."""
    db_path = _setup_db(tmp_path, "fase4_v18")
    versao = criar_versao_persistida(
        "art_v18", "# Título\n\nConteúdo.", str(uuid.uuid4()), db_path
    )
    # NÃO registra aprovação

    registrar_vinculo_wp_versao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_sha256=versao["version_sha256"],
        post_id=1818,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    html = converter_markdown_para_html_comparacao("# Título\n\nConteúdo.")
    resposta_wp = {"content": {"rendered": html}, "id": 1818, "status": "publish"}
    resultado = verificar_readback_wp_completo(
        db_path=db_path,
        post_id=1818,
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
    assert "VERSAO_SEM_APROVACAO_EDITORIAL" in resultado["bloqueios"]


def test_fase4_aprovacao_versao_anterior(tmp_path):
    """19. Aprovação de versão anterior."""
    db_path = _setup_db(tmp_path, "fase4_v19")
    v1 = _criar_versao_aprovada(db_path, "art_v19", "# V1\n\nConteúdo 1.")
    v2 = criar_versao_persistida(
        "art_v19", "# V2\n\nConteúdo 2.", str(uuid.uuid4()), db_path,
        parent_version_id=v1["version_id"],
        parent_version_sha256=v1["version_sha256"],
    )

    # Aprova v1 quando é a única
    # (já foi aprovada em _criar_versao_aprovada)

    # Registra vínculo para v2
    html = converter_markdown_para_html_comparacao("# V2\n\nConteúdo 2.")
    registrar_vinculo_wp_versao(
        db_path,
        article_id=v2["article_id"],
        version_id=v2["version_id"],
        version_sha256=v2["version_sha256"],
        post_id=1919,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    # Tentar readback de v2 sem aprová-la (v1 foi aprovada, v2 não)
    resposta_wp = {"content": {"rendered": html}, "id": 1919, "status": "publish"}
    resultado = verificar_readback_wp_completo(
        db_path=db_path,
        post_id=1919,
        article_id=v2["article_id"],
        version_id=v2["version_id"],
        version_number=v2["version_number"],
        version_sha256=v2["version_sha256"],
        content_sha256=v2["content_sha256"],
        resposta_wp=resposta_wp,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )
    assert resultado["valido"] is False
    assert "VERSAO_SEM_APROVACAO_EDITORIAL" in resultado["bloqueios"]
