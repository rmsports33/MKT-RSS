"""Testes da Etapa 4D.3 — Persistência Turso para vínculos WP↔versão e histórico de readback.

Executa apenas se TURSO_DATABASE_URL, TURSO_AUTH_TOKEN e
CONEXO_TRACE_TURSO_ALLOWED_HOST estiverem configurados e apontarem para
o banco de homologação mkt-rss-homolog-rmsports33.

Nenhum dado de produção é acessado. Nenhuma credencial é impressa.
Cada teste gera seus próprios IDs únicos para evitar conflitos com
dados residuais de execuções anteriores no Turso remoto.
"""

import uuid as _uuid

import pytest

from mkt_flow_p0.editorial_versioning_store import (
    inicializar_esquema_turso,
    criar_versao_persistida_turso,
    buscar_versao_turso,
    listar_versoes_artigo_turso,
    validar_cadeia_completa_turso,
    inicializar_esquema_wp_link_turso,
    registrar_vinculo_wp_versao_turso,
    buscar_vinculo_wp_por_post_turso,
    listar_vinculos_wp_por_artigo_turso,
    listar_vinculos_wp_por_versao_turso,
    listar_vinculos_wp_por_post_turso,
    registrar_evento_readback_turso,
    atualizar_wp_content_sha256_vinculo_turso,
    listar_eventos_readback_turso,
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


def _novo_post_id(base: int = 90000) -> int:
    """Gera um post_id único por teste."""
    return base + _uuid.uuid4().int % 10000


def _criar_versao_turso(artigo_id: str, markdown: str, parent_id: str | None = None, parent_sha: str | None = None):
    """Helper para criar versão no Turso."""
    if parent_id is None:
        return criar_versao_persistida_turso(artigo_id, markdown, RUN_ID)
    return criar_versao_persistida_turso(
        artigo_id, markdown, RUN_ID,
        parent_version_id=parent_id,
        parent_version_sha256=parent_sha,
    )


# ============================================================================
# 1. Criação da estrutura de homologação WP link e readback
# ============================================================================
def test_criacao_estrutura_wp_link_readback_turso():
    _require_turso()
    resultado = inicializar_esquema_wp_link_turso()
    assert resultado.get("ok") is True or "erro" not in resultado, (
        f"Falha ao criar esquema WP link/readback: {resultado}"
    )


# ============================================================================
# 2. Registro de vínculo WP↔versão
# ============================================================================
def test_registrar_vinculo_wp_versao_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    resultado = inicializar_esquema_wp_link_turso()
    assert resultado.get("ok") is True or "erro" not in resultado

    artigo_id = _novo_artigo_id()
    v1 = _criar_versao_turso(artigo_id, MARKDOWN_V1)
    post_id = _novo_post_id(91000)

    vinculo = registrar_vinculo_wp_versao_turso(
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        post_id=post_id,
        wp_status="publish",
        wp_link=f"https://conexotech.com.br/?p={post_id}",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
        notes="Publicação inicial",
    )

    assert vinculo["link_id"] is not None
    assert vinculo["article_id"] == artigo_id
    assert vinculo["version_id"] == v1["version_id"]
    assert vinculo["version_sha256"] == v1["version_sha256"]
    assert vinculo["post_id"] == post_id
    assert vinculo["wp_status"] == "publish"
    assert vinculo["operator_id"] == "operador_01"
    assert vinculo["operator_name"] == "Reinaldo Mendes"


def test_registrar_vinculo_duplicado_rejeitado_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    resultado = inicializar_esquema_wp_link_turso()
    assert resultado.get("ok") is True or "erro" not in resultado

    artigo_id = _novo_artigo_id()
    v1 = _criar_versao_turso(artigo_id, MARKDOWN_V1)
    post_id = _novo_post_id(92000)

    # Primeiro registro
    registrar_vinculo_wp_versao_turso(
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        post_id=post_id,
        wp_status="publish",
    )

    # Segundo registro com mesmas chaves únicas deve falhar
    with pytest.raises(ValueError, match="TURSO_INSERT_FALHOU|INTEGRIDADE_BANCO"):
        registrar_vinculo_wp_versao_turso(
            article_id=artigo_id,
            version_id=v1["version_id"],
            version_sha256=v1["version_sha256"],
            post_id=post_id,
            wp_status="publish",
        )


def test_registrar_vinculo_mesmo_post_diferente_versao_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    resultado = inicializar_esquema_wp_link_turso()
    assert resultado.get("ok") is True or "erro" not in resultado

    artigo_id = _novo_artigo_id()
    v1 = _criar_versao_turso(artigo_id, MARKDOWN_V1)
    v2 = _criar_versao_turso(artigo_id, MARKDOWN_V2, v1["version_id"], v1["version_sha256"])
    post_id = _novo_post_id(93000)

    # Primeira versão publicada
    v1_link = registrar_vinculo_wp_versao_turso(
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        post_id=post_id,
        wp_status="publish",
    )

    # Segunda versão publicada no MESMO post (atualização)
    v2_link = registrar_vinculo_wp_versao_turso(
        article_id=artigo_id,
        version_id=v2["version_id"],
        version_sha256=v2["version_sha256"],
        post_id=post_id,
        wp_status="publish",
    )

    assert v1_link["link_id"] != v2_link["link_id"]
    assert v1_link["version_id"] == v1["version_id"]
    assert v2_link["version_id"] == v2["version_id"]
    assert v1_link["post_id"] == v2_link["post_id"] == post_id


# ============================================================================
# 3. Busca de vínculo por post
# ============================================================================
def test_buscar_vinculo_wp_por_post_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    resultado = inicializar_esquema_wp_link_turso()
    assert resultado.get("ok") is True or "erro" not in resultado

    artigo_id = _novo_artigo_id()
    v1 = _criar_versao_turso(artigo_id, MARKDOWN_V1)
    post_id = _novo_post_id(94000)

    registrar_vinculo_wp_versao_turso(
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        post_id=post_id,
        wp_status="publish",
        wp_link=f"https://conexotech.com.br/?p={post_id}",
    )

    buscado = buscar_vinculo_wp_por_post_turso(post_id)
    assert buscado is not None
    assert buscado["post_id"] == post_id
    assert buscado["version_id"] == v1["version_id"]
    assert buscado["article_id"] == artigo_id
    assert buscado["wp_status"] == "publish"


def test_buscar_vinculo_post_inexistente_turso():
    _require_turso()
    resultado = inicializar_esquema_wp_link_turso()
    assert resultado.get("ok") is True or "erro" not in resultado

    buscado = buscar_vinculo_wp_por_post_turso(999999999)
    assert buscado is None


# ============================================================================
# 4. Listagem de vínculos
# ============================================================================
def test_listar_vinculos_wp_por_artigo_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    resultado = inicializar_esquema_wp_link_turso()
    assert resultado.get("ok") is True or "erro" not in resultado

    artigo_id = _novo_artigo_id()
    v1 = _criar_versao_turso(artigo_id, MARKDOWN_V1)
    v2 = _criar_versao_turso(artigo_id, MARKDOWN_V2, v1["version_id"], v1["version_sha256"])
    post_id1 = _novo_post_id(95000)
    post_id2 = _novo_post_id(96000)

    registrar_vinculo_wp_versao_turso(
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        post_id=post_id1,
        wp_status="publish",
    )
    registrar_vinculo_wp_versao_turso(
        article_id=artigo_id,
        version_id=v2["version_id"],
        version_sha256=v2["version_sha256"],
        post_id=post_id2,
        wp_status="draft",
    )

    vinculos = listar_vinculos_wp_por_artigo_turso(artigo_id)
    assert len(vinculos) == 2
    # Ordem decrescente por created_at
    assert all(v["article_id"] == artigo_id for v in vinculos)
    post_ids = {v["post_id"] for v in vinculos}
    assert post_ids == {post_id1, post_id2}


def test_listar_vinculos_wp_por_versao_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    resultado = inicializar_esquema_wp_link_turso()
    assert resultado.get("ok") is True or "erro" not in resultado

    artigo_id = _novo_artigo_id()
    v1 = _criar_versao_turso(artigo_id, MARKDOWN_V1)
    post_id1 = _novo_post_id(97000)
    post_id2 = _novo_post_id(98000)

    # Mesmo versão em dois posts diferentes
    registrar_vinculo_wp_versao_turso(
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        post_id=post_id1,
        wp_status="publish",
    )
    registrar_vinculo_wp_versao_turso(
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        post_id=post_id2,
        wp_status="draft",
    )

    vinculos = listar_vinculos_wp_por_versao_turso(v1["version_id"])
    assert len(vinculos) == 2
    assert all(v["version_id"] == v1["version_id"] for v in vinculos)
    post_ids = {v["post_id"] for v in vinculos}
    assert post_ids == {post_id1, post_id2}


def test_listar_vinculos_wp_por_post_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    resultado = inicializar_esquema_wp_link_turso()
    assert resultado.get("ok") is True or "erro" not in resultado

    artigo_id = _novo_artigo_id()
    v1 = _criar_versao_turso(artigo_id, MARKDOWN_V1)
    v2 = _criar_versao_turso(artigo_id, MARKDOWN_V2, v1["version_id"], v1["version_sha256"])
    post_id = _novo_post_id(99000)

    # Duas versões publicadas no mesmo post (histórico)
    registrar_vinculo_wp_versao_turso(
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        post_id=post_id,
        wp_status="publish",
    )
    registrar_vinculo_wp_versao_turso(
        article_id=artigo_id,
        version_id=v2["version_id"],
        version_sha256=v2["version_sha256"],
        post_id=post_id,
        wp_status="publish",
    )

    vinculos = listar_vinculos_wp_por_post_turso(post_id)
    assert len(vinculos) == 2
    assert all(v["post_id"] == post_id for v in vinculos)
    version_ids = {v["version_id"] for v in vinculos}
    assert version_ids == {v1["version_id"], v2["version_id"]}


# ============================================================================
# 5. Registro de eventos de readback
# ============================================================================
def test_registrar_evento_readback_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    resultado = inicializar_esquema_wp_link_turso()
    assert resultado.get("ok") is True or "erro" not in resultado

    artigo_id = _novo_artigo_id()
    v1 = _criar_versao_turso(artigo_id, MARKDOWN_V1)
    post_id = _novo_post_id(100000)

    registrar_vinculo_wp_versao_turso(
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        post_id=post_id,
        wp_status="publish",
    )

    # Registrar readback bem-sucedido
    evento = registrar_evento_readback_turso(
        post_id=post_id,
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        content_sha256=v1["content_sha256"],
        wp_content_sha256="a" * 64,  # hash do conteúdo recuperado
        hash_match=True,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
        notes="Readback de validação",
    )

    assert evento["event_id"] is not None
    assert evento["post_id"] == post_id
    assert evento["article_id"] == artigo_id
    assert evento["version_id"] == v1["version_id"]
    assert evento["hash_match"] is True
    assert evento["divergence_reason"] is None


def test_registrar_evento_readback_divergente_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    resultado = inicializar_esquema_wp_link_turso()
    assert resultado.get("ok") is True or "erro" not in resultado

    artigo_id = _novo_artigo_id()
    v1 = _criar_versao_turso(artigo_id, MARKDOWN_V1)
    post_id = _novo_post_id(101000)

    registrar_vinculo_wp_versao_turso(
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        post_id=post_id,
        wp_status="publish",
    )

    # Registrar readback com divergência
    evento = registrar_evento_readback_turso(
        post_id=post_id,
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        content_sha256=v1["content_sha256"],
        wp_content_sha256="b" * 64,  # hash DIFERENTE do conteúdo recuperado
        hash_match=False,
        wp_status="publish",
        divergence_reason="conteudo_wp_alterado",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    assert evento["event_id"] is not None
    assert evento["hash_match"] is False
    assert evento["divergence_reason"] == "conteudo_wp_alterado"
    assert evento["wp_content_sha256"] == "b" * 64


# ============================================================================
# 6. Atualização da linha de base (wp_content_sha256)
# ============================================================================
def test_atualizar_wp_content_sha256_vinculo_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    resultado = inicializar_esquema_wp_link_turso()
    assert resultado.get("ok") is True or "erro" not in resultado

    artigo_id = _novo_artigo_id()
    v1 = _criar_versao_turso(artigo_id, MARKDOWN_V1)
    post_id = _novo_post_id(102000)

    vinculo = registrar_vinculo_wp_versao_turso(
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        post_id=post_id,
        wp_status="publish",
    )
    assert vinculo["wp_content_sha256"] is None

    # Atualizar linha de base após readback bem-sucedido
    novo_hash = "c" * 64
    atualizar_wp_content_sha256_vinculo_turso(post_id, novo_hash)

    # Verificar se foi atualizado
    buscado = buscar_vinculo_wp_por_post_turso(post_id)
    assert buscado is not None
    assert buscado["wp_content_sha256"] == novo_hash


def test_atualizar_wp_content_sha256_vinculo_inexistente_turso():
    _require_turso()
    resultado = inicializar_esquema_wp_link_turso()
    assert resultado.get("ok") is True or "erro" not in resultado

    with pytest.raises(ValueError, match="VINCULO_WP_NAO_ENCONTRADO"):
        atualizar_wp_content_sha256_vinculo_turso(999999999, "d" * 64)


# ============================================================================
# 7. Histórico de readbacks (append-only)
# ============================================================================
def test_listar_eventos_readback_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    resultado = inicializar_esquema_wp_link_turso()
    assert resultado.get("ok") is True or "erro" not in resultado

    artigo_id = _novo_artigo_id()
    v1 = _criar_versao_turso(artigo_id, MARKDOWN_V1)
    post_id = _novo_post_id(103000)

    registrar_vinculo_wp_versao_turso(
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        post_id=post_id,
        wp_status="publish",
    )

    # Primeiro readback (sucesso)
    registrar_evento_readback_turso(
        post_id=post_id,
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        content_sha256=v1["content_sha256"],
        wp_content_sha256="e" * 64,
        hash_match=True,
        wp_status="publish",
    )

    # Segundo readback (divergência)
    registrar_evento_readback_turso(
        post_id=post_id,
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        content_sha256=v1["content_sha256"],
        wp_content_sha256="f" * 64,
        hash_match=False,
        wp_status="publish",
        divergence_reason="conteudo_wp_alterado",
    )

    eventos = listar_eventos_readback_turso(post_id=post_id)
    assert len(eventos) == 2
    # Ordem decrescente por readback_at
    assert eventos[0]["readback_at"] >= eventos[1]["readback_at"]
    # Primeiro (mais recente) foi divergente
    assert eventos[0]["hash_match"] is False
    assert eventos[0]["divergence_reason"] == "conteudo_wp_alterado"
    # Segundo (mais antigo) foi sucesso
    assert eventos[1]["hash_match"] is True
    assert eventos[1]["divergence_reason"] is None

    # Teste sem filtro de post
    todos = listar_eventos_readback_turso()
    assert len(todos) >= 2


# ============================================================================
# 8. Imutabilidade e integridade
# ============================================================================
def test_imutabilidade_versao_editorial_turso():
    """Verifica que a versão editorial permanece imutável mesmo com readbacks."""
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    resultado = inicializar_esquema_wp_link_turso()
    assert resultado.get("ok") is True or "erro" not in resultado

    artigo_id = _novo_artigo_id()
    v1 = _criar_versao_turso(artigo_id, MARKDOWN_V1)
    post_id = _novo_post_id(104000)

    registrar_vinculo_wp_versao_turso(
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        post_id=post_id,
        wp_status="publish",
    )

    # Registrar readback divergente
    registrar_evento_readback_turso(
        post_id=post_id,
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        content_sha256=v1["content_sha256"],
        wp_content_sha256="g" * 64,
        hash_match=False,
        wp_status="publish",
        divergence_reason="conteudo_wp_alterado",
    )

    # A versão editorial NÃO deve ter mudado
    buscada = buscar_versao_turso(v1["version_id"])
    assert buscada is not None
    assert buscada["version_sha256"] == v1["version_sha256"]
    assert buscada["content_sha256"] == v1["content_sha256"]
    assert buscada["version_number"] == 1

    # O vínculo WP mantém a referência à versão original
    vinculo = buscar_vinculo_wp_por_post_turso(post_id)
    assert vinculo is not None
    assert vinculo["version_id"] == v1["version_id"]
    assert vinculo["version_sha256"] == v1["version_sha256"]


def test_historico_readback_nao_sobrescrito_turso():
    """Verifica que readbacks subsequentes não apagam o histórico anterior."""
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    resultado = inicializar_esquema_wp_link_turso()
    assert resultado.get("ok") is True or "erro" not in resultado

    artigo_id = _novo_artigo_id()
    v1 = _criar_versao_turso(artigo_id, MARKDOWN_V1)
    post_id = _novo_post_id(105000)

    registrar_vinculo_wp_versao_turso(
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        post_id=post_id,
        wp_status="publish",
    )

    # Readback 1: sucesso
    e1 = registrar_evento_readback_turso(
        post_id=post_id,
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        content_sha256=v1["content_sha256"],
        wp_content_sha256="h" * 64,
        hash_match=True,
        wp_status="publish",
    )

    # Readback 2: divergência
    e2 = registrar_evento_readback_turso(
        post_id=post_id,
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        content_sha256=v1["content_sha256"],
        wp_content_sha256="i" * 64,
        hash_match=False,
        wp_status="publish",
        divergence_reason="conteudo_wp_alterado",
    )

    # Readback 3: sucesso novamente (conteúdo restaurado)
    e3 = registrar_evento_readback_turso(
        post_id=post_id,
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        content_sha256=v1["content_sha256"],
        wp_content_sha256="h" * 64,
        hash_match=True,
        wp_status="publish",
    )

    eventos = listar_eventos_readback_turso(post_id=post_id)
    assert len(eventos) == 3
    # Todos os três eventos devem estar presentes
    event_ids = {e["event_id"] for e in eventos}
    assert event_ids == {e1["event_id"], e2["event_id"], e3["event_id"]}
    # Nenhum foi apagado ou sobrescrito


# ============================================================================
# 9. Transações atômicas e rollback
# ============================================================================
def test_rollback_insercao_vinculo_falha_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    resultado = inicializar_esquema_wp_link_turso()
    assert resultado.get("ok") is True or "erro" not in resultado

    artigo_id = _novo_artigo_id()
    v1 = _criar_versao_turso(artigo_id, MARKDOWN_V1)
    post_id = _novo_post_id(106000)

    # Primeiro vínculo válido
    registrar_vinculo_wp_versao_turso(
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        post_id=post_id,
        wp_status="publish",
    )
    contador_antes = len(listar_vinculos_wp_por_post_turso(post_id))
    assert contador_antes == 1

    # Tentar inserir vínculo duplicado (mesmo post + versão + hash)
    # Deve falhar pela constraint UNIQUE
    try:
        registrar_vinculo_wp_versao_turso(
            article_id=artigo_id,
            version_id=v1["version_id"],
            version_sha256=v1["version_sha256"],
            post_id=post_id,
            wp_status="publish",
        )
        raise AssertionError("Deveria ter falhado com constraint de unicidade")
    except ValueError:
        pass  # Falha esperada

    # O banco deve estar inalterado (rollback automático do turso_batch)
    contador_depois = len(listar_vinculos_wp_por_post_turso(post_id))
    assert contador_depois == contador_antes == 1


def test_rollback_evento_readback_falha_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    resultado = inicializar_esquema_wp_link_turso()
    assert resultado.get("ok") is True or "erro" not in resultado

    artigo_id = _novo_artigo_id()
    v1 = _criar_versao_turso(artigo_id, MARKDOWN_V1)
    post_id = _novo_post_id(107000)

    registrar_vinculo_wp_versao_turso(
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        post_id=post_id,
        wp_status="publish",
    )

    # Primeiro evento válido
    registrar_evento_readback_turso(
        post_id=post_id,
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        content_sha256=v1["content_sha256"],
        wp_content_sha256="j" * 64,
        hash_match=True,
        wp_status="publish",
    )
    contador_antes = len(listar_eventos_readback_turso(post_id=post_id))
    assert contador_antes == 1

    # Tentar inserir evento com dados inválidos (hash_match fora de 0/1 seria tratado como 1)
    # Mas o Turso aceitaria... Testar com constraint de validação de schema
    # Aqui testamos que falha de validação Python não persiste
    try:
        registrar_evento_readback_turso(
            post_id=post_id,
            article_id=artigo_id,  # Mesmo artigo
            version_id="00000000-0000-0000-0000-000000000000",  # UUID inválido para versão
            version_sha256=v1["version_sha256"],
            content_sha256=v1["content_sha256"],
            wp_content_sha256="k" * 64,
            hash_match=True,
            wp_status="publish",
        )
        raise AssertionError("Deveria ter falhado com validação")
    except ValueError:
        pass  # Falha esperada na validação Python (antes do Turso)

    # O banco deve estar inalterado
    contador_depois = len(listar_eventos_readback_turso(post_id=post_id))
    assert contador_depois == contador_antes == 1


# ============================================================================
# 10. Falhas de persistência não são interpretadas como sucesso
# ============================================================================
def test_falha_persistencia_nao_e_sucesso_turso():
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    resultado = inicializar_esquema_wp_link_turso()
    assert resultado.get("ok") is True or "erro" not in resultado

    artigo_id = _novo_artigo_id()
    v1 = _criar_versao_turso(artigo_id, MARKDOWN_V1)
    post_id = _novo_post_id(108000)

    # Tentar registrar vínculo com version_id inexistente
    # Deve falhar na validação Python ANTES de chamar Turso
    try:
        registrar_vinculo_wp_versao_turso(
            article_id=artigo_id,
            version_id="00000000-0000-0000-0000-000000000000",  # Inexistente
            version_sha256=v1["version_sha256"],
            post_id=post_id,
            wp_status="publish",
        )
        raise AssertionError("Deveria ter falhado com VERSAO_NAO_PERSISTIDA")
    except ValueError as exc:
        assert "VERSAO_NAO_PERSISTIDA" in str(exc)

    # Tentar registrar evento com article_id inválido
    try:
        registrar_evento_readback_turso(
            post_id=post_id,
            article_id="",  # Inválido
            version_id=v1["version_id"],
            version_sha256=v1["version_sha256"],
            content_sha256=v1["content_sha256"],
            wp_content_sha256="l" * 64,
            hash_match=True,
            wp_status="publish",
        )
        raise AssertionError("Deveria ter falhado com ARTIGO_ID_INVALIDO")
    except ValueError as exc:
        assert "ARTIGO_ID_INVALIDO" in str(exc)


# ============================================================================
# 11. Compatibilidade com fluxo 4D.2
# ============================================================================
def test_compatibilidade_fluxo_4d2_turso():
    """Verifica que as funções Turso são compatíveis com o fluxo da 4D.2."""
    _require_turso()
    resultado = inicializar_esquema_turso()
    assert resultado.get("ok") is True or "erro" not in resultado
    resultado = inicializar_esquema_wp_link_turso()
    assert resultado.get("ok") is True or "erro" not in resultado

    artigo_id = _novo_artigo_id()
    v1 = _criar_versao_turso(artigo_id, MARKDOWN_V1)
    post_id = _novo_post_id(109000)

    # Fluxo típico da 4D.2:
    # 1. Registrar vínculo após publicação
    vinculo = registrar_vinculo_wp_versao_turso(
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        post_id=post_id,
        wp_status="publish",
        wp_link=f"https://conexotech.com.br/?p={post_id}",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    # 2. Buscar vínculo para readback (como faz buscar_vinculo_wp_por_post)
    buscado = buscar_vinculo_wp_por_post_turso(post_id)
    assert buscado is not None
    assert buscado["link_id"] == vinculo["link_id"]

    # 3. Registrar readback bem-sucedido
    evento = registrar_evento_readback_turso(
        post_id=post_id,
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        content_sha256=v1["content_sha256"],
        wp_content_sha256=v1["content_sha256"],  # Mesmo hash = sucesso
        hash_match=True,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )
    assert evento["hash_match"] is True

    # 4. Atualizar linha de base (wp_content_sha256 no vínculo)
    atualizar_wp_content_sha256_vinculo_turso(post_id, v1["content_sha256"])
    atualizado = buscar_vinculo_wp_por_post_turso(post_id)
    assert atualizado["wp_content_sha256"] == v1["content_sha256"]

    # 5. Readback subsequente com divergência
    evento2 = registrar_evento_readback_turso(
        post_id=post_id,
        article_id=artigo_id,
        version_id=v1["version_id"],
        version_sha256=v1["version_sha256"],
        content_sha256=v1["content_sha256"],
        wp_content_sha256="m" * 64,  # Hash diferente
        hash_match=False,
        wp_status="publish",
        divergence_reason="conteudo_wp_alterado",
    )
    assert evento2["hash_match"] is False
    assert evento2["divergence_reason"] == "conteudo_wp_alterado"

    # 6. Histórico preserva ambos
    eventos = listar_eventos_readback_turso(post_id=post_id)
    assert len(eventos) == 2
    # O mais recente (evento2) vem primeiro
    assert eventos[0]["event_id"] == evento2["event_id"]
    assert eventos[1]["event_id"] == evento["event_id"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])