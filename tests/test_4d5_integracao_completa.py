"""Testes integrados 4D.5: validação do fluxo completo de versionamento, aprovação, transporte, persistência e readback.

Estes testes validam a integração ponta-a-ponta das etapas 4D.1 a 4D.4:
- Cadeia SHA-256 imutável (4D.1)
- Integração operacional com validação pré-escrita (4D.2)
- Persistência Turso local (4D.3)
- Proteção contra bypass (4D.4)
- Bloqueio por identidade do operador ausente/incompleta
- Falhas parciais resultam em bloqueio, nunca falso sucesso
"""
import hashlib
import os
import sqlite3
import tempfile
from unittest.mock import patch, MagicMock

import pytest

from mkt_flow_p0.editorial_identity_provider import DenyAllAuthenticator

from mkt_flow_p0.editorial_versioning import (
    SCHEMA,
    aprovar_editorial,
    criar_primeira_versao,
    criar_proxima_versao,
    calcular_content_sha256,
    calcular_version_sha256,
)
from mkt_flow_p0.editorial_versioning_store import (
    inicializar_esquema,
    criar_versao_persistida,
    buscar_versao,
    validar_cadeia_completa,
    registrar_vinculo_wp_versao,
    registrar_evento_readback,
)
from mkt_flow_p0.editorial_approval_store import (
    inicializar_esquema as inicializar_aprovacao,
    registrar_decisao,
    decisao_ativa,
)
from mkt_flow_p0.editorial_transport import publish_package
from mkt_flow_p0.wp_draft_staging import stage_rss_draft
from mkt_flow_p0.wp_publisher import publicar_pagina


def _mkt_origin(content):
    """Proveniencia sintetica do motor MKT-RSS para pacotes de teste."""
    return {
        "producer": "mkt_rss",
        "kind": "RSS_LIVE",
        "evidence": {
            "generation_status": "PASS",
            "content_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        },
    }


# Fixtures
@pytest.fixture
def db_path():
    """Cria banco SQLite temporário com esquema completo."""
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        path = f.name
    try:
        conn = sqlite3.connect(path)
        conn.execute("PRAGMA foreign_keys = ON")
        conn.close()
        
        # Inicializar esquemas necessários
        inicializar_esquema(path)
        inicializar_aprovacao(path)
        # Inicializar schema de vínculos WP e readback
        from mkt_flow_p0.editorial_versioning_store import inicializar_esquema_wp_link
        inicializar_esquema_wp_link(path)
        # editorial_trace usa JSON/packet, não banco
        yield path
    finally:
        # Fechar conexões antes de deletar no Windows
        import gc
        gc.collect()
        try:
            os.unlink(path)
        except PermissionError:
            pass


@pytest.fixture
def artigo_id():
    return "rss_test_article_123"


@pytest.fixture
def markdown_v1():
    return "# Artigo Teste\n\nConteúdo da primeira versão do artigo."


@pytest.fixture
def markdown_v2():
    return "# Artigo Teste\n\nConteúdo da segunda versão do artigo, atualizado."


@pytest.fixture
def run_id_v1():
    return "11111111-2222-3333-4444-555555555555"


@pytest.fixture
def run_id_v2():
    return "22222222-3333-4444-5555-666666666666"


@pytest.fixture
def versao_v1_aprovada(db_path, artigo_id, markdown_v1, run_id_v1):
    """Cria, persiste e aprova primeira versão."""
    # Criar e persistir versão NÃO aprovada (editorial_approved=False é o padrão)
    versao_nao_aprovada = criar_primeira_versao(
        article_id=artigo_id,
        content_markdown=markdown_v1,
        run_id=run_id_v1,
    )
    persistida = criar_versao_persistida(
        article_id=versao_nao_aprovada["article_id"],
        content_markdown=versao_nao_aprovada["content"],
        run_id=versao_nao_aprovada["run_id"],
        db_path=db_path,
        # Não passar version_sha256 para deixar a função calcular
    )
    # Adicionar campo 'content' ao dicionário persistido para compatibilidade com criar_proxima_versao
    persistida_com_content = dict(persistida)
    persistida_com_content["content"] = versao_nao_aprovada["content"]
    # Registrar aprovação no banco USANDO OS HASHES DA VERSÃO PERSISTIDA
    registrar_decisao(
        db_path,
        article_id=persistida["article_id"],
        version_id=persistida["version_id"],
        version_number=persistida["version_number"],
        version_sha256=persistida["version_sha256"],
        content_sha256=persistida["content_sha256"],
        decision="APROVADO",
        operator_id="1",
        operator_name="Test Operator",
        evidence_ref="integracao_4d5",
        notes="Teste de integração 4D.5"
    )
    return persistida_com_content


@pytest.fixture
def versao_v1_nao_aprovada(db_path, artigo_id, markdown_v1, run_id_v1):
    """Cria e persiste primeira versão SEM aprovação."""
    versao_nao_aprovada = criar_primeira_versao(
        article_id=artigo_id,
        content_markdown=markdown_v1,
        run_id=run_id_v1,
    )
    persistida = criar_versao_persistida(
        article_id=versao_nao_aprovada["article_id"],
        content_markdown=versao_nao_aprovada["content"],
        run_id=versao_nao_aprovada["run_id"],
        db_path=db_path,
    )
    persistida_com_content = dict(persistida)
    persistida_com_content["content"] = versao_nao_aprovada["content"]
    return persistida_com_content


def test_fluxo_completo_criacao_aprovacao_persistencia(db_path, versao_v1_aprovada):
    """4D.5.1: Fluxo completo - criar versão, aprovar, persistir, validar cadeia."""
    # Versão já persistida via fixture
    persistida = buscar_versao(db_path, versao_v1_aprovada["version_id"])
    assert persistida is not None
    assert persistida["article_id"] == versao_v1_aprovada["article_id"]
    assert persistida["version_sha256"] == versao_v1_aprovada["version_sha256"]
    
    # Validar cadeia completa
    cadeia = validar_cadeia_completa(db_path, versao_v1_aprovada["article_id"])
    assert cadeia["valid"] is True
    assert len(cadeia.get("errors", [])) == 0


def test_versao_sem_aprovacao_bloqueia_transporte(db_path, versao_v1_nao_aprovada, markdown_v1):
    """4D.5.2: Versão sem aprovação deve bloquear no transporte editorial."""
    # versao_v1_nao_aprovada NÃO tem aprovação registrada
    
    pacote = {
        "stage": "stage",
        "payload": {
            "wordpress": {
                "post_id": 0,
                "title": "Teste",
                "content": markdown_v1,
                "slug": "teste-slug",
                "featured_media": 0,
                "categories": [10],
            },
            "content": markdown_v1,
            "origin": _mkt_origin(markdown_v1),
            "article_id": versao_v1_nao_aprovada["article_id"],
            "version_id": versao_v1_nao_aprovada["version_id"],
            "version_sha256": versao_v1_nao_aprovada["version_sha256"],
            "content_sha256": versao_v1_nao_aprovada["content_sha256"],
            "version_number": versao_v1_nao_aprovada["version_number"],
            "substantive_review": {"article_format": "noticia"},
        },
        "trace_run_id": versao_v1_nao_aprovada["run_id"],
    }
    
    with patch("mkt_flow_p0.editorial_transport.load_core") as mock_load:
        mock_core = MagicMock()
        mock_validator = MagicMock()
        mock_validator.evaluate.return_value = ([], [])
        mock_core.validator.return_value = mock_validator
        mock_core.prepare_write.return_value = {
            "receipt": "fake_receipt",
            "post": {"ID": 9999}
        }
        mock_load.return_value = mock_core
        
        with patch.dict(os.environ, {"CONEXO_EDITORIAL_GATE_KEY": "synthetic-test-key-never-use-in-production-123"}):
            resultado = publish_package(
                pacote,
                core_root="/fake/core",
                wp_url="https://conexotech.com.br",
                wp_user="user",
                wp_password="pass",
                actor_id=4,
                intent="publish",
                db_path=db_path,
                timeout=10,
            )
    
    assert "erro" in resultado
    assert "versao_sem_aprovacao_editorial" in str(resultado.get("reason", ""))


def test_identidade_operador_ausente_bloqueia(db_path, versao_v1_aprovada, markdown_v1):
    """4D.5.3: publish bloqueia quando não há autenticador (5.4)."""
    # versao_v1_aprovada não tem campo 'content' (não salvo no DB), usar markdown original
    pacote = {
        "stage": "stage",
        "payload": {
            "wordpress": {
                "post_id": 0,
                "title": "Teste",
                "content": markdown_v1,
                "slug": "teste-slug",
                "featured_media": 0,
                "categories": [10],
            },
            "content": markdown_v1,
            "origin": _mkt_origin(markdown_v1),
            "article_id": versao_v1_aprovada["article_id"],
            "version_id": versao_v1_aprovada["version_id"],
            "version_sha256": versao_v1_aprovada["version_sha256"],
            "content_sha256": versao_v1_aprovada["content_sha256"],
            "version_number": versao_v1_aprovada["version_number"],
            "substantive_review": {"article_format": "noticia"},
        },
        "trace_run_id": versao_v1_aprovada["run_id"],
    }
    
    with patch("mkt_flow_p0.editorial_transport.load_core") as mock_load:
        mock_core = MagicMock()
        mock_validator = MagicMock()
        mock_validator.evaluate.return_value = ([], [])
        mock_core.validator.return_value = mock_validator
        mock_core.prepare_write.return_value = {
            "receipt": "fake_receipt",
            "post": {"ID": 9999}
        }
        mock_load.return_value = mock_core
        
        with patch.dict(os.environ, {"CONEXO_EDITORIAL_GATE_KEY": "synthetic-test-key-never-use-in-production-123"}):
            resultado = publish_package(
                pacote,
                core_root="/fake/core",
                wp_url="https://conexotech.com.br",
                wp_user="user",
                wp_password="pass",
                actor_id=4,
                intent="publish",
                db_path=db_path,
                operator_authenticator=DenyAllAuthenticator(),  # AUSENTE
                timeout=10,
            )
    
    assert "erro" in resultado
    assert "IDENTITY_AUTHENTICATOR_MISSING" in str(resultado.get("reason", ""))


def test_identidade_operador_incompleta_bloqueia(db_path, versao_v1_aprovada, markdown_v1):
    """4D.5.4: identidade declarada pelo chamador nunca é autenticada."""
    pacote = {
        "stage": "stage",
        "payload": {
            "wordpress": {
                "post_id": 0,
                "title": "Teste",
                "content": markdown_v1,
                "slug": "teste-slug",
                "featured_media": 0,
                "categories": [10],
            },
            "content": markdown_v1,
            "origin": _mkt_origin(markdown_v1),
            "article_id": versao_v1_aprovada["article_id"],
            "version_id": versao_v1_aprovada["version_id"],
            "version_sha256": versao_v1_aprovada["version_sha256"],
            "content_sha256": versao_v1_aprovada["content_sha256"],
            "version_number": versao_v1_aprovada["version_number"],
            "substantive_review": {"article_format": "noticia"},
        },
        "trace_run_id": versao_v1_aprovada["run_id"],
    }
    
    with patch("mkt_flow_p0.editorial_transport.load_core") as mock_load:
        mock_core = MagicMock()
        mock_validator = MagicMock()
        mock_validator.evaluate.return_value = ([], [])
        mock_core.validator.return_value = mock_validator
        mock_core.prepare_write.return_value = {
            "receipt": "fake_receipt",
            "post": {"ID": 9999}
        }
        mock_load.return_value = mock_core
        
        with patch.dict(os.environ, {"CONEXO_EDITORIAL_GATE_KEY": "synthetic-test-key-never-use-in-production-123"}):
            resultado = publish_package(
                pacote,
                core_root="/fake/core",
                wp_url="https://conexotech.com.br",
                wp_user="user",
                wp_password="pass",
                actor_id=4,
                intent="publish",
                db_path=db_path,
                operator_identity={"operator_id": 1},  # DECLARADA, não autenticada
                timeout=10,
            )
    
    assert "erro" in resultado
    assert "IDENTITY_DECLARED_NOT_AUTHENTICATED" in str(resultado.get("reason", ""))


def test_versao_filha_nao_herda_aprovacao(db_path, versao_v1_aprovada, markdown_v2, run_id_v2):
    """4D.5.5: Nova versão filha não herda aprovação da versão pai."""
    # Criar versão filha a partir da versão pai (já persistida e aprovada)
    versao_filha = criar_proxima_versao(
        parent_version=versao_v1_aprovada,
        content_markdown=markdown_v2,
        run_id=run_id_v2,
    )
    
    # A filha NÃO deve ter editorial_approved = True
    assert versao_filha["editorial_approved"] is False
    
    # Persistir filha (deixar criar_versao_persistida gerar version_id e version_sha256)
    filha_persistida = criar_versao_persistida(
        article_id=versao_filha["article_id"],
        content_markdown=versao_filha["content"],
        run_id=versao_filha["run_id"],
        db_path=db_path,
        parent_version_id=versao_filha["parent_version_id"],
        parent_version_sha256=versao_filha["parent_version_sha256"],
        # Não passar version_id nem version_sha256 - deixar a função gerar
    )
    
    # Verificar que a decisão da filha NÃO é APROVADO (não herdou)
    decisao_filha = decisao_ativa(db_path, filha_persistida["article_id"], filha_persistida["version_id"])
    assert decisao_filha != "APROVADO"
    
    # Mas a decisão do pai permanece APROVADO
    decisao_pai = decisao_ativa(db_path, versao_v1_aprovada["article_id"], versao_v1_aprovada["version_id"])
    assert decisao_pai == "APROVADO"


def test_cadeia_sha256_imutavel_detecta_divergencia(db_path, versao_v1_aprovada):
    """4D.5.6: Cadeia SHA-256 imutável - alteração no conteúdo é detectada."""
    # Inserir uma versão com content_sha256 corrompido diretamente via SQL
    # (bypassa o trigger de UPDATE usando INSERT em uma tabela temporária e depois cópia)
    # Mas como não podemos UPDATE a tabela principal, testamos a validação
    # criando uma versão com hash inconsistente em uma nova transação
    
    # O teste real da imutabilidade é que a trigger impede UPDATE
    # e a validar_cadeia_completa detecta inconsistências
    
    # Verificar que a cadeia atual é válida
    cadeia = validar_cadeia_completa(db_path, versao_v1_aprovada["article_id"])
    assert cadeia["valid"] is True
    
    # Verificar que a trigger impede UPDATE na tabela de versões
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE conexo_article_versions_v1 SET content_sha256 = ? WHERE version_id = ?",
            ("hash_corrompido_manual", versao_v1_aprovada["version_id"])
        )
        conn.commit()
        # Se chegou aqui, a trigger não impediu (inesperado)
        assert False, "Trigger deveria ter impedido UPDATE"
    except sqlite3.IntegrityError as e:
        assert "versao_imutavel_nao_pode_ser_alterada" in str(e)
    finally:
        conn.close()
    
    # A cadeia continua válida após tentativa de corrupção
    cadeia = validar_cadeia_completa(db_path, versao_v1_aprovada["article_id"])
    assert cadeia["valid"] is True


def test_baseline_imutavel_wp_link(db_path, versao_v1_aprovada):
    """4D.5.7: Baseline WordPress imutável - segunda tentativa de registrar vínculo falha."""
    post_id = 9752
    version_sha256 = versao_v1_aprovada["version_sha256"]
    
    # Primeira vez - deve funcionar
    registrar_vinculo_wp_versao(
        db_path,
        article_id=versao_v1_aprovada["article_id"],
        version_id=versao_v1_aprovada["version_id"],
        version_sha256=version_sha256,
        post_id=post_id,
        wp_status="draft",
        wp_link="https://conexotech.com.br/?p=9752",
    )
    
    # Segunda vez com MESMO post_id - deve falhar (baseline imutável)
    with pytest.raises(Exception) as exc_info:
        registrar_vinculo_wp_versao(
            db_path,
            article_id=versao_v1_aprovada["article_id"],
            version_id=versao_v1_aprovada["version_id"],
            version_sha256=version_sha256,
            post_id=post_id,  # MESMO post_id
            wp_status="draft",
            wp_link="https://conexotech.com.br/?p=9752",
        )
    
    assert "duplicado" in str(exc_info.value).lower() or "baseline" in str(exc_info.value).lower() or "unique" in str(exc_info.value).lower()


def test_falha_parcial_persistencia_nao_falso_sucesso(db_path, versao_v1_aprovada):
    """4D.5.8: Falha de persistência resulta em erro, nunca falso sucesso."""
    # Tentar inserir versão duplicada (mesmo article_id + version_number)
    with pytest.raises(Exception):
        criar_versao_persistida(
            article_id=versao_v1_aprovada["article_id"],
            content_markdown=versao_v1_aprovada["content"],
            run_id=versao_v1_aprovada["run_id"],
            db_path=db_path,
            version_number=versao_v1_aprovada["version_number"],  # Duplicado deve falhar
        )


def test_readback_historico_append_only(db_path, versao_v1_aprovada):
    """4D.5.9: Histórico de readback é append-only - eventos preservados."""
    post_id = 9752
    version_sha256 = versao_v1_aprovada["version_sha256"]
    content_sha256 = versao_v1_aprovada["content_sha256"]
    wp_content_sha256 = "a" * 64  # 64-char hex string
    
    # Registrar vínculo WP
    registrar_vinculo_wp_versao(
        db_path,
        article_id=versao_v1_aprovada["article_id"],
        version_id=versao_v1_aprovada["version_id"],
        version_sha256=version_sha256,
        post_id=post_id,
        wp_status="draft",
        wp_link="https://conexotech.com.br/?p=9752",
        wp_content_sha256=wp_content_sha256,
    )
    
    # Registrar readback sucesso
    registrar_evento_readback(
        db_path,
        post_id=post_id,
        article_id=versao_v1_aprovada["article_id"],
        version_id=versao_v1_aprovada["version_id"],
        version_sha256=versao_v1_aprovada["version_sha256"],
        content_sha256=versao_v1_aprovada["content_sha256"],
        wp_content_sha256=wp_content_sha256,
        hash_match=True,
        wp_status="draft",
        divergence_reason=None,
        operator_id="1",
        operator_name="Test Operator",
        notes="Readback OK"
    )
    
    # Registrar readback falha
    registrar_evento_readback(
        db_path,
        post_id=post_id,
        article_id=versao_v1_aprovada["article_id"],
        version_id=versao_v1_aprovada["version_id"],
        version_sha256=versao_v1_aprovada["version_sha256"],
        content_sha256=versao_v1_aprovada["content_sha256"],
        wp_content_sha256="b" * 64,  # Different valid 64-char hex
        hash_match=False,
        wp_status="draft",
        divergence_reason="content_mismatch",
        operator_id="1",
        operator_name="Test Operator",
        notes="Readback divergente"
    )
    
    # Verificar que ambos eventos existem
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM conexo_wp_readback_history_v1 WHERE post_id = ? ORDER BY readback_at",
        (post_id,)
    )
    eventos = cursor.fetchall()
    conn.close()
    
    assert len(eventos) == 2
    assert eventos[0]["hash_match"] == 1
    assert eventos[1]["hash_match"] == 0


def test_delegacao_stage_rss_draft_para_publish_package():
    """4D.5.10: stage_rss_draft delega a publish_package com intent='stage'."""
    from mkt_flow_p0.wp_draft_staging import _slug
    
    title = "Teste de Integração 4D.5"
    content = "<p>Conteúdo para teste de integração completa das etapas 4D.</p>" * 3
    source_url = "https://example.com/teste"
    expected_slug = _slug(title, source_url)
    
    with patch("mkt_flow_p0.editorial_transport.publish_package") as mock_pub:
        mock_pub.return_value = {
            "post_id": 9752,
            "link": "https://conexotech.com.br/?p=9752",
            "status": "draft",
            "acao": "staged_for_theme_review"
        }
        
        with patch("mkt_flow_p0.wp_draft_staging.requests.get") as mock_get:
            mock_get.side_effect = [
                MagicMock(status_code=200, json=lambda: []),  # preflight modern
                MagicMock(status_code=200, json=lambda: []),  # preflight legacy
                MagicMock(status_code=200, json=lambda: {
                    "id": 9752, "status": "draft", "slug": expected_slug,
                    "content": {"raw": content},
                    "title": {"raw": title},
                    "link": "https://conexotech.com.br/?p=9752"
                }),  # readback
            ]
            
            resultado = stage_rss_draft(
                title=title,
                content=content,
                source_url=source_url,
                wp_url="https://conexotech.com.br",
                wp_user="user",
                wp_password="pass",
                core_root="/fake/core",
                actor_id=4,
            )
    
    assert resultado["acao"] == "publicado_rascunho"
    assert mock_pub.called
    args, kwargs = mock_pub.call_args
    assert kwargs.get("intent") == "stage"


def test_delegacao_publicar_pagina_para_publish_package():
    """4D.5.11: publicar_pagina delega a publish_package com intent='stage'."""
    with patch("mkt_flow_p0.editorial_transport.publish_package") as mock_pub:
        mock_pub.return_value = {
            "post_id": 9752,
            "link": "https://conexotech.com.br/pagina-teste",
            "status": "draft",
            "acao": "staged_for_theme_review"
        }
        
        with patch("mkt_flow_p0.wp_publisher.requests.get") as mock_get:
            # Mock para preflight de páginas
            def side_effect_get(url, **kwargs):
                if "/wp/v2/pages" in url and "slug" in str(kwargs.get("params", "")):
                    return MagicMock(status_code=200, json=lambda: [])
                if "/wp/v2/pages/9752" in url:
                    return MagicMock(status_code=200, json=lambda: {
                        "id": 9752, "status": "draft", "slug": "pagina-teste-4d5",
                        "link": "https://conexotech.com.br/pagina-teste"
                    })
                return MagicMock(status_code=404, json=lambda: {})
            
            mock_get.side_effect = side_effect_get
            
            resultado = publicar_pagina(
                titulo="Página Teste 4D.5",
                conteudo_html="<p>Conteúdo da página de apoio.</p>",
                slug="pagina-teste-4d5",
                wp_url="https://conexotech.com.br",
                wp_user="user",
                wp_app_password="pass",
                core_root="/fake/core",
                actor_id=4,
            )
    
    assert resultado.get("page_id") == 9752
    assert mock_pub.called
    args, kwargs = mock_pub.call_args
    assert kwargs.get("intent") == "stage"


def test_publish_package_bloqueia_sem_requisitos_editoriais(db_path, versao_v1_aprovada, markdown_v1):
    """4D.5.12: publish_package bloqueia publicação sem requisitos editoriais completos."""
    # Não persistir a versão com o version_id correto - usar version_id inexistente
    pacote = {
        "stage": "stage",
        "payload": {
            "wordpress": {
                "post_id": 0,
                "title": "Teste",
                "content": markdown_v1,
                "slug": "teste-slug",
                "featured_media": 0,
                "categories": [10],
            },
            "content": markdown_v1,
            "origin": _mkt_origin(markdown_v1),
            "article_id": versao_v1_aprovada["article_id"],
            "version_id": "version_id_inexistente",  # Não existe no banco
            "version_sha256": versao_v1_aprovada["version_sha256"],
            "content_sha256": versao_v1_aprovada["content_sha256"],
            "version_number": versao_v1_aprovada["version_number"],
            "substantive_review": {"article_format": "noticia"},
        },
        "trace_run_id": versao_v1_aprovada["run_id"],
    }
    
    with patch("mkt_flow_p0.editorial_transport.load_core") as mock_load:
        mock_core = MagicMock()
        mock_validator = MagicMock()
        mock_validator.evaluate.return_value = ([], [])
        mock_core.validator.return_value = mock_validator
        mock_core.prepare_write.return_value = {"receipt": "fake"}
        mock_load.return_value = mock_core
        
        with patch.dict(os.environ, {"CONEXO_EDITORIAL_GATE_KEY": "synthetic-test-key-never-use-in-production-123"}):
            resultado = publish_package(
                pacote,
                core_root="/fake/core",
                wp_url="https://conexotech.com.br",
                wp_user="user",
                wp_password="pass",
                actor_id=4,
                intent="publish",
                db_path=db_path,
                timeout=10,
            )
    
    assert "erro" in resultado
    assert "versao_nao_persistida" in str(resultado.get("reason", ""))


def test_transporte_cadeia_invalida_bloqueia(db_path, versao_v1_aprovada, markdown_v1):
    """4D.5.13: Cadeia inválida (hash pai divergente) bloqueia transporte."""
    # Testar que a trigger impede corrupção da cadeia (UPDATE bloqueado)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE conexo_article_versions_v1 SET parent_version_sha256 = ? WHERE version_id = ?",
            ("hash_corrompido_invalido", versao_v1_aprovada["version_id"])
        )
        conn.commit()
        assert False, "Trigger deveria ter impedido UPDATE"
    except sqlite3.IntegrityError as e:
        assert "versao_imutavel_nao_pode_ser_alterada" in str(e)
    finally:
        conn.close()
    
    # Verificar que a cadeia continua válida após tentativa de corrupção
    cadeia = validar_cadeia_completa(db_path, versao_v1_aprovada["article_id"])
    assert cadeia["valid"] is True
    
    # Agora testar transporte com versão que tem pai inexistente (cadeia inválida)
    # Criar pacote com version_id que referencia pai inexistente
    pacote = {
        "stage": "stage",
        "payload": {
            "wordpress": {"post_id": 0, "title": "Teste", "content": markdown_v1, "slug": "s", "featured_media": 0, "categories": [10]},
            "content": markdown_v1,
            "origin": _mkt_origin(markdown_v1),
            "article_id": versao_v1_aprovada["article_id"],
            "version_id": "version_id_com_pai_inexistente",  # Não existe no banco
            "version_sha256": "hash_invalido",
            "content_sha256": versao_v1_aprovada["content_sha256"],
            "version_number": 2,  # Número 2 exige pai
            "substantive_review": {"article_format": "noticia"},
        },
        "trace_run_id": versao_v1_aprovada["run_id"],
    }
    
    with patch("mkt_flow_p0.editorial_transport.load_core") as mock_load:
        mock_core = MagicMock()
        mock_validator = MagicMock()
        mock_validator.evaluate.return_value = ([], [])
        mock_core.validator.return_value = mock_validator
        mock_core.prepare_write.return_value = {"receipt": "fake"}
        mock_load.return_value = mock_core
        
        with patch.dict(os.environ, {"CONEXO_EDITORIAL_GATE_KEY": "synthetic-test-key-never-use-in-production-123"}):
            resultado = publish_package(
                pacote,
                core_root="/fake/core",
                wp_url="https://conexotech.com.br",
                wp_user="user",
                wp_password="pass",
                actor_id=4,
                intent="publish",
                db_path=db_path,
                timeout=10,
            )
    
    assert "erro" in resultado
    assert "versao_nao_persistida" in str(resultado.get("reason", "")) or "cadeia_invalida" in str(resultado.get("reason", ""))


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])