"""Testes da Etapa 4D.2 — Integração operacional do publish_package().

Verifica:
1. Validação prévia inválida impede qualquer chamada de escrita.
2. Cadeia inválida impede publicação.
3. Ausência de aprovação da versão atual impede publicação.
4. Identidade do operador não autenticada não é aceita.
5. Escrita HTTP bem-sucedida seguida de readback divergente resulta em falha.
6. Escrita e readback completos válidos produzem resultado coerente.
7. Falha de persistência ou leitura resulta em bloqueio seguro.
8. A linha de base imutável da 4D.1 permanece preservada.
"""

import hashlib
import uuid
from pathlib import Path
import os
import sqlite3
from unittest.mock import patch, MagicMock

import pytest

from mkt_flow_p0.editorial_identity_provider import DenyAllAuthenticator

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
from mkt_flow_p0.editorial_transport import publish_package


# ---------------------------------------------------------------------------
# Mock Core com Validator que aprova pacotes válidos
# ---------------------------------------------------------------------------
class MockValidator:
    HUMAN_PENDING = "human_pending"
    
    def evaluate(self, package, root, for_staging=False):
        # Retorna sem erros nem bloqueios para pacotes válidos
        return [], []


class MockCore:
    def validator(self):
        return MockValidator()
    
    def prepare_write(self, package, core_root, intent, actor_id, key, snapshot, publication_reference, nonce):
        """Mock do prepare_write que retorna um envelope válido."""
        import base64
        import json
        
        # Criar um receipt válido com nonce
        claim = {
            "nonce": nonce or "test_nonce_12345678901234567890",
            "version_sha256": package["payload"]["version_sha256"],
            "intent": intent,
            "actor_id": actor_id,
            "post": {
                "ID": package["payload"]["wordpress"]["post_id"],
                "post_title": package["payload"]["wordpress"]["title"],
                "post_content": package["payload"]["wordpress"]["content"],
                "post_status": "draft",
                "post_category": package["payload"]["wordpress"]["categories"],
                "post_name": package["payload"]["wordpress"]["slug"],
                "meta_input": {"_thumbnail_id": package["payload"]["wordpress"]["featured_media"]},
                "post_date_gmt": snapshot.get("post_date_gmt", "2026-12-02T10:00:00") if snapshot else "2026-12-02T10:00:00",
            }
        }
        receipt = base64.urlsafe_b64encode(json.dumps(claim).encode()).decode().rstrip("=")
        
        return {
            "receipt": receipt,
            "signature": "mock_signature",
        }


# ---------------------------------------------------------------------------
# Helpers de banco de dados
# ---------------------------------------------------------------------------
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
    html = converter_markdown_para_html_comparacao("# Título\n\nConteúdo.")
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


def _criar_pacote(versao):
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


# ---------------------------------------------------------------------------
# Mock responses para requests
# ---------------------------------------------------------------------------
class MockResponse:
    def __init__(self, status_code, json_data):
        self.status_code = status_code
        self._json = json_data
    
    def json(self):
        return self._json


def _make_write_response(version_sha256, post_id=5000, content="<p>Conteúdo</p>", status="draft"):
    """Response para POST /wp-json/conexo/v1/editorial/write"""
    return MockResponse(200, {
        "nonce": "test_nonce_12345678901234567890",
        "version_sha256": version_sha256,
        "post_id": post_id,
        "status": status,
        "snapshot": {
            "ID": post_id,
            "post_title": "Título",
            "post_content": content,
            "post_status": status,
            "post_category": [10],
            "post_name": "titulo",
            "meta_input": {"_thumbnail_id": 1},
            "post_date_gmt": "2026-12-02T10:00:00",
        },
        "link": f"https://conexotech.com.br/?p={post_id}",
    })


def _make_snapshot_response(version_sha256, post_id=5000, content="<p>Conteúdo</p>", status="draft"):
    """Response para GET /wp-json/conexo/v1/editorial/snapshot/{post_id}"""
    return MockResponse(200, {
        "snapshot": {
            "ID": post_id,
            "post_title": "Título",
            "post_content": content,
            "post_status": status,
            "post_category": [10],
            "post_name": "titulo",
            "meta_input": {"_thumbnail_id": 1},
            "post_date_gmt": "2026-12-02T10:00:00",
        },
        "link": f"https://conexotech.com.br/?p={post_id}",
    })


def _make_seo_readiness_response():
    """Response para GET /wp-json/conexo/v1/editorial/seo-readiness"""
    return MockResponse(200, {
        "schema": "conexo-seo-readiness/1",
        "editorial_gate_ready": True,
        "seo_signing_ready": True,
        "seo_public_output_ready": True,
        "seo_key_mode": "absent",
        "seo_key_proof": "",
    })


def _make_operation_response(version_sha256, post_id=5000, state="COMPLETE"):
    """Response para GET /wp-json/conexo/v1/editorial/operation/{nonce}"""
    return MockResponse(200, {
        "state": state,
        "result": {
            "nonce": "test_nonce_12345678901234567890",
            "version_sha256": version_sha256,
            "post_id": post_id,
            "intent": "publish",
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
        }
    })


def _make_wp_post_response(post_id=5000, content="<p>Conteúdo</p>", status="draft"):
    """Response para GET /wp-json/wp/v2/posts/{post_id}?context=edit"""
    return MockResponse(200, {
        "id": post_id,
        "status": status,
        "title": {"raw": "Título"},
        "content": {"raw": content},
        "excerpt": {"raw": ""},
        "slug": "titulo",
        "categories": [10],
        "featured_media": 1,
        "link": f"https://conexotech.com.br/?p={post_id}",
    })


def _make_wp_media_response(media_id=1):
    """Response para GET /wp-json/wp/v2/media/{media_id}?context=edit"""
    return MockResponse(200, {
        "id": media_id,
        "caption": {"raw": "Legenda da imagem"},
    })


def _get_mock_factory(version_sha256, post_id=5000, content="<p>Conteúdo</p>", 
                       divergent_content=None, operation_nonce=None):
    """Factory que retorna um side_effect para requests.get baseado na URL."""
    def _side_effect(url, **kwargs):
        # SEO readiness check
        if "/editorial/seo-readiness" in url:
            return _make_seo_readiness_response()
        
        # Operation resume check
        if "/editorial/operation/" in url:
            return _make_operation_response(version_sha256, post_id)
        
        # Snapshot readback (conexo endpoint)
        if "/editorial/snapshot/" in url:
            # Se há conteúdo divergente configurado, usa ele
            c = divergent_content if divergent_content is not None else content
            return _make_snapshot_response(version_sha256, post_id, c)
        
        # WP REST API - post readback
        if f"/wp/v2/posts/{post_id}" in url:
            c = divergent_content if divergent_content is not None else content
            return _make_wp_post_response(post_id, c)
        
        # WP REST API - media readback
        if "/wp/v2/media/" in url:
            return _make_wp_media_response()
        
        # Default
        return MockResponse(404, {"error": "not found"})
    
    return _side_effect


# ---------------------------------------------------------------------------
# Fixture para mocks comuns
# ---------------------------------------------------------------------------
@pytest.fixture
def mock_transport_env():
    """Configura variáveis de ambiente necessárias para o transporte."""
    with patch.dict(os.environ, {
        "CONEXO_EDITORIAL_GATE_KEY": "synthetic-test-key-never-use-in-production-123",
        "CONEXO_REQUIRE_SIGNED_SEO": "0",
        "CONEXO_REQUIRE_TRACE_FOR_PUBLICATION": "0",
        "CONEXO_EDITORIAL_TRANSPORT": "signed",
    }, clear=False):
        yield


# ---------------------------------------------------------------------------
# 1. Validação prévia inválida impede qualquer chamada de escrita
# ---------------------------------------------------------------------------
def test_4d2_validacao_previa_invalida_bloqueia_escrita(tmp_path, mock_transport_env):
    """Validação prévia inválida não permite escrita."""
    db_path = _setup_db(tmp_path, "4d2_v1")
    versao = _criar_versao_aprovada(db_path, "art_v1", "# Título\n\nConteúdo.")
    _registrar_vinculo(db_path, versao, 5000)

    pacote = _criar_pacote(versao)
    pacote["payload"]["version_sha256"] = "f" * 64  # Corromper hash

    with patch("mkt_flow_p0.editorial_transport.load_core", return_value=MockCore()), \
         patch("mkt_flow_p0.editorial_trace_gate.require_release_trace") as mock_trace:
        mock_trace.return_value = {"trace_checked": True}
        
        resultado = publish_package(
            pacote,
            core_root="/tmp/fake-core",
            wp_url="https://conexotech.com.br",
            wp_user="user",
            wp_password="pass",
            actor_id=3,
            intent="publish",
            db_path=db_path,
        )
    assert resultado["erro"] == "fluxo editorial bloqueado"
    assert "version_sha256_divergente" in resultado["reason"]


# ---------------------------------------------------------------------------
# 2. Cadeia inválida impede publicação
# ---------------------------------------------------------------------------
def test_4d2_cadeia_invalida_impede_publicacao(tmp_path, mock_transport_env):
    """Cadeia inválida não permite publicação."""
    db_path = _setup_db(tmp_path, "4d2_v2")
    versao = _criar_versao_aprovada(db_path, "art_v2", "# Título\n\nConteúdo.")
    _registrar_vinculo(db_path, versao, 5001)
    
    # Inserir versão com hash inválido para o MESMO artigo para quebrar a cadeia
    conn = sqlite3.connect(db_path)
    conn.execute(
        """INSERT INTO conexo_article_versions_v1
           (version_id, article_id, version_number, parent_version_id,
            parent_version_sha256, version_sha256, content_sha256,
            run_id, created_at)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (str(uuid.uuid4()), versao["article_id"], 999, versao["version_id"],
         versao["version_sha256"], "hash_invalido_que_nao_eh_sha256", "0" * 64,
         str(uuid.uuid4()), "2026-12-02T10:00:00+00:00"),
    )
    conn.commit()
    conn.close()
    
    pacote = _criar_pacote(versao)
    
    with patch("mkt_flow_p0.editorial_transport.load_core", return_value=MockCore()), \
         patch("mkt_flow_p0.editorial_trace_gate.require_release_trace") as mock_trace:
        mock_trace.return_value = {"trace_checked": True}
        
        resultado = publish_package(
            pacote,
            core_root="/tmp/fake-core",
            wp_url="https://conexotech.com.br",
            wp_user="user",
            wp_password="pass",
            actor_id=3,
            intent="publish",
            db_path=db_path,
        )
    assert resultado["erro"] == "fluxo editorial bloqueado"
    assert "cadeia_invalida" in resultado["reason"]


# ---------------------------------------------------------------------------
# 3. Ausência de aprovação da versão atual impede publicação
# ---------------------------------------------------------------------------
def test_4d2_sem_aprovacao_impede_publicacao(tmp_path, mock_transport_env):
    """Versão sem aprovação não pode ser publicada."""
    db_path = _setup_db(tmp_path, "4d2_v3")
    versao = _criar_versao_aprovada(db_path, "art_v3", "# Título\n\nConteúdo.")
    _registrar_vinculo(db_path, versao, 5003)
    pacote = _criar_pacote(versao)
    
    # Remover a aprovação para simular versão sem aprovação
    from mkt_flow_p0.editorial_approval_store import decisao_ativa
    # A versao foi criada com aprovação, mas o teste quer testar sem aprovação
    # Vamos criar uma nova versão sem aprovação
    versao_sem_aprovacao = criar_versao_persistida(
        "art_v3_sem_aprov", "# Título\n\nConteúdo.", str(uuid.uuid4()), db_path
    )
    # Não registrar decisão de aprovação
    pacote_sem_aprovacao = _criar_pacote(versao_sem_aprovacao)
    
    with patch("mkt_flow_p0.editorial_transport.load_core", return_value=MockCore()), \
         patch("mkt_flow_p0.editorial_trace_gate.require_release_trace") as mock_trace:
        mock_trace.return_value = {"trace_checked": True}
        
        resultado = publish_package(
            pacote_sem_aprovacao,
            core_root="/tmp/fake-core",
            wp_url="https://conexotech.com.br",
            wp_user="user",
            wp_password="pass",
            actor_id=3,
            intent="publish",
            db_path=db_path,
        )
    assert resultado["erro"] == "fluxo editorial bloqueado"
    assert "versao_sem_aprovacao_editorial" in resultado["reason"]


# ---------------------------------------------------------------------------
# 4. Identidade do operador não autenticada não é aceita
# ---------------------------------------------------------------------------
def test_4d2_identidade_nao_autenticada_nao_aceita(tmp_path, mock_transport_env):
    """Sem autenticador configurado, publish é bloqueado (5.4)."""
    db_path = _setup_db(tmp_path, "4d2_v4")
    versao = _criar_versao_aprovada(db_path, "art_v4", "# Título\n\nConteúdo.")
    _registrar_vinculo(db_path, versao, 5004)
    pacote = _criar_pacote(versao)
    
    with patch("mkt_flow_p0.editorial_transport.load_core", return_value=MockCore()), \
         patch("mkt_flow_p0.editorial_trace_gate.require_release_trace") as mock_trace:
        mock_trace.return_value = {"trace_checked": True}
        
        resultado = publish_package(
            pacote,
            core_root="/tmp/fake-core",
            wp_url="https://conexotech.com.br",
            wp_user="user",
            wp_password="pass",
            actor_id=3,
            intent="publish",
            db_path=db_path,
            operator_authenticator=DenyAllAuthenticator(),
        )
    assert resultado["erro"] == "fluxo editorial bloqueado"
    assert "IDENTITY_AUTHENTICATOR_MISSING" in resultado["reason"]


# ---------------------------------------------------------------------------
# 5. Escrita HTTP bem-sucedida seguida de readback divergente resulta em falha
# ---------------------------------------------------------------------------
def test_4d2_escrita_http_200_mas_readback_divergente(tmp_path, mock_transport_env):
    """HTTP 200 seguido de readback divergente resulta em falha."""
    db_path = _setup_db(tmp_path, "4d2_v5")
    versao = _criar_versao_aprovada(db_path, "art_v5", "# Título\n\nConteúdo original.")
    _registrar_vinculo(db_path, versao, 5000)

    pacote = _criar_pacote(versao)
    version_sha256 = versao["version_sha256"]

    # Primeiro publish: conteúdo correto (estabelece linha de base)
    with patch("mkt_flow_p0.editorial_transport.load_core", return_value=MockCore()), \
         patch("mkt_flow_p0.editorial_trace_gate.require_release_trace") as mock_trace, \
         patch("mkt_flow_p0.editorial_transport.requests.post") as post_mock, \
         patch("mkt_flow_p0.editorial_transport.requests.get", side_effect=_get_mock_factory(version_sha256)) as get_mock:

        mock_trace.return_value = {"trace_checked": True}
        post_mock.return_value = _make_write_response(version_sha256)

        resultado_base = publish_package(
            _criar_pacote(versao),
            core_root="/tmp/fake-core",
            wp_url="https://conexotech.com.br",
            wp_user="user",
            wp_password="pass",
            actor_id=3,
            intent="publish",
            db_path=db_path,
        )
    assert "erro" not in resultado_base
    assert resultado_base.get("acao") in ("written_and_verified", "staged_for_theme_review", "published_seo_pending_inspection")

    # Segundo publish: conteúdo alterado manualmente no WP
    pacote_alterado = _criar_pacote(versao)
    pacote_alterado["payload"]["wordpress"]["content"] = "<p>Conteúdo alterado!</p>"
    pacote_alterado["payload"]["wordpress"]["post_id"] = 5000

    # Mock com conteúdo divergente no readback
    with patch("mkt_flow_p0.editorial_transport.load_core", return_value=MockCore()), \
         patch("mkt_flow_p0.editorial_trace_gate.require_release_trace") as mock_trace, \
         patch("mkt_flow_p0.editorial_transport.requests.post") as post_mock, \
         patch("mkt_flow_p0.editorial_transport.requests.get", side_effect=_get_mock_factory(
             version_sha256, divergent_content="<p>Conteúdo alterado!</p>")) as get_mock:

        mock_trace.return_value = {"trace_checked": True}
        post_mock.return_value = _make_write_response(version_sha256, content="<p>Conteúdo alterado!</p>")

        resultado = publish_package(
            pacote_alterado,
            core_root="/tmp/fake-core",
            wp_url="https://conexotech.com.br",
            wp_user="user",
            wp_password="pass",
            actor_id=3,
            intent="publish",
            db_path=db_path,
        )
    assert resultado["erro"] == "readback_editorial_divergente"
    assert "WP_CONTENT_SHA256_DIVERGENTE" in resultado["bloqueios"]


# ---------------------------------------------------------------------------
# 6. Escrita e readback completos válidos produzem resultado coerente
# ---------------------------------------------------------------------------
def test_4d2_escrita_e_readback_validos(tmp_path, mock_transport_env):
    """Escrita HTTP 200 seguida de readback válido produz sucesso."""
    db_path = _setup_db(tmp_path, "4d2_v6")
    versao = _criar_versao_aprovada(db_path, "art_v6", "# Título\n\nConteúdo válido.")
    _registrar_vinculo(db_path, versao, 5000)

    pacote = _criar_pacote(versao)
    version_sha256 = versao["version_sha256"]

    with patch("mkt_flow_p0.editorial_transport.load_core", return_value=MockCore()), \
         patch("mkt_flow_p0.editorial_trace_gate.require_release_trace") as mock_trace, \
         patch("mkt_flow_p0.editorial_transport.requests.post") as post_mock, \
         patch("mkt_flow_p0.editorial_transport.requests.get", side_effect=_get_mock_factory(version_sha256)) as get_mock:

        mock_trace.return_value = {"trace_checked": True}
        post_mock.return_value = _make_write_response(version_sha256)

        resultado = publish_package(
            pacote,
            core_root="/tmp/fake-core",
            wp_url="https://conexotech.com.br",
            wp_user="user",
            wp_password="pass",
            actor_id=3,
            intent="publish",
            db_path=db_path,
        )
    assert "erro" not in resultado
    assert resultado.get("acao") in ("written_and_verified", "staged_for_theme_review", "published_seo_pending_inspection")


# ---------------------------------------------------------------------------
# 6b. Servidor real retorna 200 sem nonce/version_sha256 (divergência de identidade)
# ---------------------------------------------------------------------------
def test_4d2_servidor_sem_nonce_versao_nao_bloqueia_escrita_nao_retomada(tmp_path, mock_transport_env):
    """Quando não é retomada (sem operation_nonce), o servidor pode omitir nonce/
    version_sha256 no resultado do write; a escrita não deve ser bloqueada por
    identidade de readback. O readback editorial completo (4D.2) segue válido."""
    db_path = _setup_db(tmp_path, "4d2_v6b")
    versao = _criar_versao_aprovada(db_path, "art_v6b", "# Título\n\nConteúdo válido.")
    _registrar_vinculo(db_path, versao, 5000)

    pacote = _criar_pacote(versao)
    version_sha256 = versao["version_sha256"]

    # Resultado do servidor real: tem post_id e snapshot, mas NÃO tem nonce nem version_sha256.
    resposta_sem_identidade = MockResponse(200, {
        "post_id": 5000,
        "status": "draft",
        "snapshot": {
            "ID": 5000,
            "post_title": "Título",
            "post_content": "<p>Conteúdo</p>",
            "post_status": "draft",
            "post_category": [10],
            "post_name": "titulo",
            "meta_input": {"_thumbnail_id": 1},
            "post_date_gmt": "2026-12-02T10:00:00",
        },
        "link": "https://conexotech.com.br/?p=5000",
    })

    with patch("mkt_flow_p0.editorial_transport.load_core", return_value=MockCore()), \
         patch("mkt_flow_p0.editorial_trace_gate.require_release_trace") as mock_trace, \
         patch("mkt_flow_p0.editorial_transport.requests.post", return_value=resposta_sem_identidade), \
         patch("mkt_flow_p0.editorial_transport.requests.get", side_effect=_get_mock_factory(version_sha256)):
        mock_trace.return_value = {"trace_checked": True}

        resultado = publish_package(
            pacote,
            core_root="/tmp/fake-core",
            wp_url="https://conexotech.com.br",
            wp_user="user",
            wp_password="pass",
            actor_id=3,
            intent="publish",
            db_path=db_path,
        )
    assert "erro" not in resultado, resultado.get("reason")
    assert resultado.get("acao") in ("written_and_verified", "staged_for_theme_review", "published_seo_pending_inspection")


# ---------------------------------------------------------------------------
# 7. Falha de persistência ou leitura resulta em bloqueio seguro
# ---------------------------------------------------------------------------
def test_4d2_falha_persistencia_bloqueia_escrita(tmp_path, mock_transport_env):
    """Falha de persistência não permite escrita."""
    db_path = str(tmp_path / "inexistente" / "db.db")
    db_valido = str(tmp_path / "valido.db")
    if os.path.exists(db_valido):
        os.remove(db_valido)
    inicializar_esquema(db_valido)
    inicializar_esquema_wp_link(db_valido)
    init_approval_schema(db_valido)
    versao = _criar_versao_aprovada(db_valido, "art_v7", "# Título\n\nConteúdo.")
    pacote = _criar_pacote(versao)
    
    with patch("mkt_flow_p0.editorial_transport.load_core", return_value=MockCore()), \
         patch("mkt_flow_p0.editorial_trace_gate.require_release_trace") as mock_trace:
        mock_trace.return_value = {"trace_checked": True}
        
        resultado = publish_package(
            pacote,
            core_root="/tmp/fake-core",
            wp_url="https://conexotech.com.br",
            wp_user="user",
            wp_password="pass",
            actor_id=3,
            intent="publish",
            db_path=db_path,
        )
    assert resultado["erro"] == "fluxo editorial bloqueado"


# ---------------------------------------------------------------------------
# 8. A linha de base imutável da 4D.1 permanece preservada
# ---------------------------------------------------------------------------
def test_4d2_linha_base_imutavel_preservada(tmp_path, mock_transport_env):
    """Readback não redefine a linha de base após alteração manual."""
    db_path = _setup_db(tmp_path, "4d2_v8")
    versao = _criar_versao_aprovada(db_path, "art_v8", "# Título\n\nConteúdo original.")
    _registrar_vinculo(db_path, versao, 5000)

    pacote = _criar_pacote(versao)
    version_sha256 = versao["version_sha256"]

    # Primeiro publish com conteúdo válido
    with patch("mkt_flow_p0.editorial_transport.load_core", return_value=MockCore()), \
         patch("mkt_flow_p0.editorial_trace_gate.require_release_trace") as mock_trace, \
         patch("mkt_flow_p0.editorial_transport.requests.post") as post_mock, \
         patch("mkt_flow_p0.editorial_transport.requests.get", side_effect=_get_mock_factory(version_sha256)) as get_mock:

        mock_trace.return_value = {"trace_checked": True}
        post_mock.return_value = _make_write_response(version_sha256)

        resultado1 = publish_package(
            pacote,
            core_root="/tmp/fake-core",
            wp_url="https://conexotech.com.br",
            wp_user="user",
            wp_password="pass",
            actor_id=3,
            intent="publish",
            db_path=db_path,
        )
    assert "erro" not in resultado1
    assert resultado1.get("acao") in ("written_and_verified", "staged_for_theme_review", "published_seo_pending_inspection")

    # Segundo publish com conteúdo alterado (simulando alteração manual no WP)
    pacote_alterado = _criar_pacote(versao)
    pacote_alterado["payload"]["wordpress"]["content"] = "<p>Conteúdo alterado!</p>"
    pacote_alterado["payload"]["wordpress"]["post_id"] = 5000

    # Mock com conteúdo divergente no readback
    with patch("mkt_flow_p0.editorial_transport.load_core", return_value=MockCore()), \
         patch("mkt_flow_p0.editorial_trace_gate.require_release_trace") as mock_trace, \
         patch("mkt_flow_p0.editorial_transport.requests.post") as post_mock, \
         patch("mkt_flow_p0.editorial_transport.requests.get", side_effect=_get_mock_factory(
             version_sha256, divergent_content="<p>Conteúdo alterado!</p>")) as get_mock:

        mock_trace.return_value = {"trace_checked": True}
        post_mock.return_value = _make_write_response(version_sha256, content="<p>Conteúdo alterado!</p>")

        resultado2 = publish_package(
            pacote_alterado,
            core_root="/tmp/fake-core",
            wp_url="https://conexotech.com.br",
            wp_user="user",
            wp_password="pass",
            actor_id=3,
            intent="publish",
            db_path=db_path,
        )
    assert resultado2["erro"] == "readback_editorial_divergente"
    assert "WP_CONTENT_SHA256_DIVERGENTE" in resultado2["bloqueios"]