import uuid
import base64
import json
import hashlib
from pathlib import Path
import os
import tempfile
from unittest.mock import patch, MagicMock

# Setup
from mkt_flow_p0.editorial_versioning_store import (
    inicializar_esquema, inicializar_esquema_wp_link, criar_versao_persistida, 
    registrar_vinculo_wp_versao, buscar_vinculo_wp_por_post
)
from mkt_flow_p0.editorial_approval_store import (
    inicializar_esquema as init_approval_schema, 
    registrar_decisao, DECISION_APPROVED
)
from mkt_flow_p0.editorial_versioning import gerar_run_id
from mkt_flow_p0.editorial_wp_normalize import converter_markdown_para_html_comparacao
from mkt_flow_p0.editorial_transport import publish_package
from unittest.mock import patch, MagicMock

# ==================================================================
# Mock functions
# ==================================================================
def _mock_requests_post_200(version_sha256="abc", post_id=5000):
    from unittest.mock import MagicMock
    resp = MagicMock()
    resp.status_code = 200
    resp.json.return_value = {
        "nonce": "test_nonce_12345678901234567890",
        "version_sha256": version_sha256,
        "post_id": post_id,
        "status": "draft",
        "snapshot": {
            "ID": post_id,
            "post_title": "Título",
            "post_content": "<p>Conteúdo</p>",
            "post_status": "draft",
            "post_category": [10],
            "post_name": "titulo",
            "meta_input": {"_thumbnail_id": 1},
            "post_date_gmt": "2026-12-02T10:00:00",
        },
        "link": f"https://conexotech.com.br/?p={post_id}",
    }
    return resp

def _mock_requests_post_200_divergent_content(version_sha256="abc", post_id=5000):
    from unittest.mock import MagicMock
    resp = MagicMock()
    resp.status_code = 200
    resp.json.return_value = {
        "nonce": "test_nonce_12345678901234567890",
        "version_sha256": version_sha256,
        "post_id": post_id,
        "status": "draft",
        "snapshot": {
            "ID": post_id,
            "post_title": "Título",
            "post_content": "<p>Conteúdo alterado!</p>",
            "post_status": "draft",
            "post_category": [10],
            "post_name": "titulo",
            "meta_input": {"_thumbnail_id": 1},
            "post_date_gmt": "2026-12-02T10:00:00",
        },
        "link": f"https://conexotech.com.br/?p={post_id}",
    }
    return resp

# ==================================================================
# Helper functions
# ==================================================================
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
        article_id=artigo_id,
        content_markdown=markdown,
        run_id=str(uuid.uuid4()),
        db_path=db_path,
        metadata={},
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

def _criar_pacote(versao):
    html = converter_markdown_para_html_comparacao("# Título\n\nConteúdo válido.")
    return {
        "stage": "publish",
        "payload": {
            "wordpress": {
                "post_id": 5000,
                "title": "Título",
                "content": "<p>Conteúdo</p>",
                "slug": "titulo",
                "featured_media": 1,
                "categories": [10],
            },
            "content": "<p>Conteúdo</p>",
            "origin": {
                "producer": "mkt_rss",
                "kind": "RSS_LIVE",
                "evidence": {
                    "generation_status": "PASS",
                    "content_sha256": hashlib.sha256("<p>Conteúdo</p>".encode("utf-8")).hexdigest(),
                },
            },
            "article_id": versao["article_id"],
            "version_id": versao["version_id"],
            "version_sha256": versao["version_sha256"],
            "content_sha256": versao["content_sha256"],
            "version_number": versao["version_number"],
            "substantive_review": {"article_format": "noticia"},
        },
        "trace_run_id": str(uuid.uuid4()),
    }

def _registrar_vinculo(db_path, versao, post_id):
    html = converter_markdown_para_html_comparacao("# Título\n\nConteúdo.")
    from mkt_flow_p0.editorial_versioning_store import registrar_vinculo_wp_versao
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

def _mock_requests_post_200(version_sha256="abc", post_id=5000):
    from unittest.mock import MagicMock
    resp = MagicMock()
    resp.status_code = 200
    resp.json.return_value = {
        "nonce": "test_nonce_12345678901234567890",
        "version_sha256": version_sha256,
        "post_id": post_id,
        "status": "draft",
        "snapshot": {
            "ID": post_id,
            "post_title": "Título",
            "post_content": "<p>Conteúdo</p>",
            "post_status": "draft",
            "post_category": [10],
            "post_name": "titulo",
            "meta_input": {"_thumbnail_id": 1},
            "post_date_gmt": "2026-12-02T10:00:00",
        },
        "link": f"https://conexotech.com.br/?p={post_id}",
    }
    return resp

def _mock_requests_post_200_divergent_content(version_sha256="abc", post_id=5000):
    from unittest.mock import MagicMock
    resp = MagicMock()
    resp.status_code = 200
    resp.json.return_value = {
        "nonce": "test_nonce_12345678901234567890",
        "version_sha256": version_sha256,
        "post_id": post_id,
        "status": "draft",
        "snapshot": {
            "ID": post_id,
            "post_title": "Título",
            "post_content": "<p>Conteúdo alterado!</p>",
            "post_status": "draft",
            "post_category": [10],
            "post_name": "titulo",
            "meta_input": {"_thumbnail_id": 1},
            "post_date_gmt": "2026-12-02T10:00:00",
        },
        "link": f"https://conexotech.com.br/?p={post_id}",
    }
    return resp

# ==================================================================
# 5. Escrita HTTP bem-sucedida seguida de readback divergente resulta em falha
# ==================================================================
def test_4d2_escrita_http_200_mas_readback_divergente():
    """HTTP 200 seguido de readback divergente resulta em falha.
    
    Este teste verifica que:
    1. Primeiro publish com conteúdo correto estabelece a linha de base
    2. Segundo publish com conteúdo alterado manualmente no WP falha no readback
    """
    tmp_path = Path(tempfile.mkdtemp(prefix='test_'))
    db_path = _setup_db(tmp_path, "4d2_v5")
    versao = _criar_versao_aprovada(db_path, "art_v5", "# Título\n\nConteúdo original.")

    html = converter_markdown_para_html_comparacao("# Título\n\nConteúdo original.")
    _registrar_vinculo(db_path, versao, 5000)

    # Primeiro publish: conteúdo correto (estabelece linha de base)
    pacote = _criar_pacote(versao)
    html = converter_markdown_para_html_comparacao("# Título\n\nConteúdo original.")
    
    with patch("mkt_flow_p0.editorial_transport.requests.post") as post_mock, \
         patch("mkt_flow_p0.editorial_transport.requests.get") as get_mock:

        post_mock.return_value = _mock_requests_post_200(version_sha256=versao["version_sha256"])
        get_mock.return_value = _mock_requests_post_200(version_sha256=versao["version_sha256"])

        resultado_base = publish_package(
            _criar_pacote(versao),
            core_root="/tmp/fake-core",
            wp_url="https://conexotech.com.br",
            wp_user="user",
            wp_password="pass",
            actor_id=3,
            intent="publish",
            db_path=db_path,
            operator_identity={"operator_id": "operador_01", "operator_name": "Reinaldo Mendes"},
        )
    assert "erro" not in resultado_base
    assert resultado_base.get("acao") in ("written_and_verified", "staged_for_theme_review", "published_seo_pending_inspection")

    # Segundo publish: conteúdo alterado manualmente no WP
    pacote_alterado = _criar_pacote(versao)
    pacote_alterado["payload"]["wordpress"]["content"] = "<p>Conteúdo alterado!</p>"
    pacote_alterado["payload"]["wordpress"]["post_id"] = 5000

    resp_alt = _mock_requests_post_200_divergent_content(version_sha256=versao["version_sha256"])
    
    with patch("mkt_flow_p0.editorial_transport.requests.post") as post_mock, \
         patch("mkt_flow_p0.editorial_transport.requests.get") as get_mock:

        post_mock.return_value = resp_alt
        get_mock.return_value = resp_alt

        resultado = publish_package(
            pacote_alterado,
            core_root="/tmp/fake-core",
            wp_url="https://conexotech.com.br",
            wp_user="user",
            wp_password="pass",
            actor_id=3,
            intent="publish",
            db_path=db_path,
            operator_identity={"operator_id": "operador_01", "operator_name": "Reinaldo Mendes"},
        )
    
    assert resultado["erro"] == "readback_editorial_divergente"
    assert "WP_CONTENT_SHA256_DIVERGENTE" in resultado["bloqueios"]
    print("TEST PASSED!")

# ==================================================================
# 6. Escrita e readback completos válidos produzem resultado coerente
# ==================================================================
def test_4d2_escrita_e_readback_validos():
    """Escrita HTTP 200 seguida de readback válido produz sucesso."""
    tmp_path = Path(tempfile.mkdtemp(prefix='test_'))
    db_path = _setup_db(tmp_path, "4d2_v6")
    versao = _criar_versao_aprovada(db_path, "art_v6", "# Título\n\nConteúdo válido.")

    html = converter_markdown_para_html_comparacao("# Título\n\nConteúdo válido.")
    _registrar_vinculo(db_path, versao, 5000)

    pacote = _criar_pacote(versao)

    with patch("mkt_flow_p0.editorial_transport.requests.post") as post_mock, \
         patch("mkt_flow_p0.editorial_transport.requests.get") as get_mock:

        post_mock.return_value = _mock_requests_post_200(version_sha256=versao["version_sha256"])
        get_mock.return_value = _mock_requests_post_200(version_sha256=versao["version_sha256"])

        resultado = publish_package(
            pacote,
            core_root="/tmp/fake-core",
            wp_url="https://conexotech.com.br",
            wp_user="user",
            wp_password="pass",
            actor_id=3,
            intent="publish",
            db_path=db_path,
            operator_identity={"operator_id": "operador_01", "operator_name": "Reinaldo Mendes"},
        )

    # Deve ser sucesso (não deve ter "erro")
    assert "erro" not in resultado
    assert resultado.get("acao") in ("written_and_verified", "staged_for_theme_review", "published_seo_pending_inspection")
    print("TEST PASSED!")

# ==================================================================
# 8. A linha de base imutável da 4D.1 permanece preservada
# ==================================================================
def test_4d2_linha_base_imutavel_preservada():
    """Readback não redefine a linha de base após alteração manual."""
    tmp_path = Path(tempfile.mkdtemp(prefix='test_'))
    db_path = _setup_db(tmp_path, "4d2_v8")
    versao = _criar_versao_aprovada(db_path, "art_v8", "# Título\n\nConteúdo original.")

    html = converter_markdown_para_html_comparacao("# Título\n\nConteúdo original.")
    _registrar_vinculo(db_path, versao, 5000)

    pacote = _criar_pacote(versao)

    # Primeiro publish com conteúdo válido
    with patch("mkt_flow_p0.editorial_transport.requests.post") as post_mock, \
         patch("mkt_flow_p0.editorial_transport.requests.get") as get_mock:

        post_mock.return_value = _mock_requests_post_200(version_sha256=versao["version_sha256"])
        get_mock.return_value = _mock_requests_post_200(version_sha256=versao["version_sha256"])

        resultado1 = publish_package(
            pacote,
            core_root="/tmp/fake-core",
            wp_url="https://conexotech.com.br",
            wp_user="user",
            wp_password="pass",
            actor_id=3,
            intent="publish",
            db_path=db_path,
            operator_identity={"operator_id": "operador_01", "operator_name": "Reinaldo Mendes"},
        )
    assert "erro" not in resultado1
    assert resultado1.get("acao") in ("written_and_verified", "staged_for_theme_review", "published_seo_pending_inspection")

    # Segundo publish com conteúdo alterado (simulando alteração manual no WP)
    pacote_alterado = _criar_pacote(versao)
    pacote_alterado["payload"]["wordpress"]["content"] = "<p>Conteúdo alterado!</p>"
    pacote_alterado["payload"]["wordpress"]["post_id"] = 5000

    with patch("mkt_flow_p0.editorial_transport.requests.post") as post_mock, \
         patch("mkt_flow_p0.editorial_transport.requests.get") as get_mock:

        post_mock.return_value = _mock_requests_post_200_divergent_content(version_sha256=versao["version_sha256"])
        get_mock.return_value = _mock_requests_post_200_divergent_content(version_sha256=versao["version_sha256"])

        resultado2 = publish_package(
            pacote_alterado,
            core_root="/tmp/fake-core",
            wp_url="https://conexotech.com.br",
            wp_user="user",
            wp_password="pass",
            actor_id=3,
            intent="publish",
            db_path=db_path,
            operator_identity={"operator_id": "operador_01", "operator_name": "Reinaldo Mendes"},
        )
    
    assert resultado2["erro"] == "readback_editorial_divergente"
    assert "WP_CONTENT_SHA256_DIVERGENTE" in resultado2["bloqueios"]
    print("TEST PASSED!")

# ==================================================================
# Helper functions
# ==================================================================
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
        article_id=artigo_id,
        content_markdown=markdown,
        run_id=str(uuid.uuid4()),
        db_path=db_path,
        metadata={},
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

def _criar_pacote(versao):
    html = converter_markdown_para_html_comparacao("# Título\n\nConteúdo válido.")
    return {
        "stage": "publish",
        "payload": {
            "wordpress": {
                "post_id": 5000,
                "title": "Título",
                "content": "<p>Conteúdo</p>",
                "slug": "titulo",
                "featured_media": 1,
                "categories": [10],
            },
            "content": "<p>Conteúdo</p>",
            "origin": {
                "producer": "mkt_rss",
                "kind": "RSS_LIVE",
                "evidence": {
                    "generation_status": "PASS",
                    "content_sha256": hashlib.sha256("<p>Conteúdo</p>".encode("utf-8")).hexdigest(),
                },
            },
            "article_id": versao["article_id"],
            "version_id": versao["version_id"],
            "version_sha256": versao["version_sha256"],
            "content_sha256": versao["content_sha256"],
            "version_number": versao["version_number"],
            "substantive_review": {"article_format": "noticia"},
        },
        "trace_run_id": str(uuid.uuid4()),
    }

def _registrar_vinculo(db_path, versao, post_id):
    html = converter_markdown_para_html_comparacao("# Título\n\nConteúdo.")
    from mkt_flow_p0.editorial_versioning_store import registrar_vinculo_wp_versao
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

def _mock_requests_post_200(version_sha256="abc", post_id=5000):
    from unittest.mock import MagicMock
    resp = MagicMock()
    resp.status_code = 200
    resp.json.return_value = {
        "nonce": "test_nonce_12345678901234567890",
        "version_sha256": version_sha256,
        "post_id": post_id,
        "status": "draft",
        "snapshot": {
            "ID": post_id,
            "post_title": "Título",
            "post_content": "<p>Conteúdo</p>",
            "post_status": "draft",
            "post_category": [10],
            "post_name": "titulo",
            "meta_input": {"_thumbnail_id": 1},
            "post_date_gmt": "2026-12-02T10:00:00",
        },
        "link": f"https://conexotech.com.br/?p={post_id}",
    }
    return resp

def _mock_requests_post_200_divergent_content(version_sha256="abc", post_id=5000):
    from unittest.mock import MagicMock
    resp = MagicMock()
    resp.status_code = 200
    resp.json.return_value = {
        "nonce": "test_nonce_12345678901234567890",
        "version_sha256": version_sha2556,
        "post_id": post_id,
        "status": "draft",
        "snapshot": {
            "ID": post_id,
            "post_title": "Título",
            "post_content": "<p>Conteúdo alterado!</p>",
            "post_status": "draft",
            "post_category": [10],
            "post_name": "titulo",
            "meta_input": {"_thumbnail_id": 1},
            "post_date_gmt": "2026-12-02T10:00:00",
        },
        "link": f"https://conexotech.com.br/?p={post_id}",
    }
    return resp

# ==================================================================
# Main
# ==================================================================
if __name__ == "__main__":
    import tempfile
    tmp_path = Path(tempfile.mkdtemp(prefix='test_'))
    db_path = _setup_db(tmp_path, "4d2_v5")
    versao = _criar_versao_aprovada(db_path, "art_v5", "# Título\n\nConteúdo original.")

    html = converter_markdown_para_html_comparacao("# Título\n\nConteúdo original.")
    _registrar_vinculo(db_path, versao, 5000)

    # Primeiro publish: conteúdo correto (estabelece linha de base)
    pacote = _criar_pacote(versao)
    html = converter_markdown_para_html_comparacao("# Título\n\nConteúdo original.")
    
    with patch("mkt_flow_p0.editorial_transport.requests.post") as post_mock, \
         patch("mkt_flow_p0.editorial_transport.requests.get") as get_mock:

        post_mock.return_value = _mock_requests_post_200(version_sha256=versao["version_sha256"])
        get_mock.return_value = _mock_requests_post_200(version_sha256=versao["version_sha256"])

        resultado_base = publish_package(
            _criar_pacote(versao),
            core_root="/tmp/fake-core",
            wp_url="https://conexotech.com.br",
            wp_user="user",
            wp_password="pass",
            actor_id=3,
            intent="publish",
            db_path=db_path,
            operator_identity={"operator_id": "operador_01", "operator_name": "Reinaldo Mendes"},
        )
    assert "erro" not in resultado_base
    assert resultado_base.get("acao") in ("written_and_verified", "staged_for_theme_review", "published_seo_pending_inspection")

    # Segundo publish: conteúdo alterado manualmente no WP
    pacote_alterado = _criar_pacote(versao)
    pacote_alterado["payload"]["wordpress"]["content"] = "<p>Conteúdo alterado!</p>"
    pacote_alterado["payload"]["wordpress"]["post_id"] = 5000

    resp_alt = _mock_requests_post_200_divergent_content(version_sha256=versao["version_sha256"])
    
    with patch("mkt_flow_p0.editorial_transport.requests.post") as post_mock, \
         patch("mkt_flow_p0.editorial_transport.requests.get") as get_mock:

        post_mock.return_value = resp_alt
        get_mock.return_value = resp_alt

        resultado = publish_package(
            pacote_alterado,
            core_root="/tmp/fake-core",
            wp_url="https://conexotech.com.br",
            wp_user="user",
            wp_password="pass",
            actor_id=3,
            intent="publish",
            db_path=db_path,
            operator_identity={"operator_id": "operador_01", "operator_name": "Reinaldo Mendes"},
        )
    
    assert resultado["erro"] == "readback_editorial_divergente"
    assert "WP_CONTENT_SHA256_DIVERGENTE" in resultado["bloqueios"]
    print("TEST PASSED!")