"""Teste rápido da Fase 3 - Readback integrado ao Gate."""
import uuid
from pathlib import Path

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


def test_readback_conteudo_correspondente():
    """Readback com conteúdo correspondente deve ser válido."""
    db_path = str(Path("/tmp/test_readback_correto.db"))
    import os
    if os.path.exists(db_path):
        os.remove(db_path)

    inicializar_esquema(db_path)
    inicializar_esquema_wp_link(db_path)
    init_approval_schema(db_path)

    # Criar versão
    versao = criar_versao_persistida(
        "artigo_teste_001", "# Título\n\nConteúdo do artigo.", str(uuid.uuid4()), db_path
    )

    # Registrar aprovação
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

    # Converter markdown para HTML (o que seria gravado no WP)
    html_gravado = converter_markdown_para_html_comparacao(
        "# Título\n\nConteúdo do artigo."
    )

    # Registrar vínculo WP↔versão
    registrar_vinculo_wp_versao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_sha256=versao["version_sha256"],
        post_id=999,
        wp_status="publish",
        wp_link="https://conexotech.com.br/?p=999",
        wp_content_sha256=None,
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    # Readback com conteúdo correspondente
    resposta_wp = {
        "content": {"rendered": html_gravado},
        "id": 999,
        "status": "publish",
    }
    resultado = verificar_readback_wp_completo(
        db_path=db_path,
        post_id=999,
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
    print("Resultado readback correto:", resultado["valido"])
    print("Bloqueios:", resultado["bloqueios"])
    assert resultado["valido"] is True, f"Esperava válido, obteve bloqueios: {resultado['bloqueios']}"
    assert resultado["hash_match"] is True


def test_readback_conteudo_alterado():
    """Readback com conteúdo alterado deve ser bloqueado."""
    db_path = str(Path("/tmp/test_readback_alterado.db"))
    import os
    if os.path.exists(db_path):
        os.remove(db_path)

    inicializar_esquema(db_path)
    inicializar_esquema_wp_link(db_path)
    init_approval_schema(db_path)

    versao = criar_versao_persistida(
        "artigo_teste_002", "# Título\n\nConteúdo original.", str(uuid.uuid4()), db_path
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

    html_gravado = converter_markdown_para_html_comparacao(
        "# Título\n\nConteúdo original."
    )
    registrar_vinculo_wp_versao(
        db_path,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_sha256=versao["version_sha256"],
        post_id=1000,
        wp_status="publish",
        wp_content_sha256=None,
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )

    # Primeiro readback: estabelece linha de base (conteúdo correto)
    resposta_wp_base = {
        "content": {"rendered": html_gravado},
        "id": 1000,
        "status": "publish",
    }
    resultado_base = verificar_readback_wp_completo(
        db_path=db_path,
        post_id=1000,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        resposta_wp=resposta_wp_base,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )
    assert resultado_base["valido"] is True

    # Segundo readback: conteúdo ALTERADO deve ser detectado
    resposta_wp_alterado = {
        "content": {"rendered": "<p>Conteúdo alterado manualmente!</p>"},
        "id": 1000,
        "status": "publish",
    }
    resultado = verificar_readback_wp_completo(
        db_path=db_path,
        post_id=1000,
        article_id=versao["article_id"],
        version_id=versao["version_id"],
        version_number=versao["version_number"],
        version_sha256=versao["version_sha256"],
        content_sha256=versao["content_sha256"],
        resposta_wp=resposta_wp_alterado,
        wp_status="publish",
        operator_id="operador_01",
        operator_name="Reinaldo Mendes",
    )
    print("Resultado readback alterado:", resultado["valido"])
    print("Bloqueios:", resultado["bloqueios"])
    assert resultado["valido"] is False
    assert "WP_CONTENT_SHA256_DIVERGENTE" in resultado["bloqueios"]
    assert resultado["hash_match"] is False


def test_readback_post_inexistente():
    """Readback de post sem vínculo deve ser bloqueado."""
    db_path = str(Path("/tmp/test_readback_inexistente.db"))
    import os
    if os.path.exists(db_path):
        os.remove(db_path)

    inicializar_esquema(db_path)
    inicializar_esquema_wp_link(db_path)
    init_approval_schema(db_path)

    resposta_wp = {
        "content": {"rendered": "<p>Qualquer coisa</p>"},
        "id": 5555,
        "status": "publish",
    }
    resultado = verificar_readback_wp_completo(
        db_path=db_path,
        post_id=5555,
        article_id="artigo_inexistente",
        version_id=str(uuid.uuid4()),
        version_number=1,
        version_sha256="a" * 64,
        content_sha256="b" * 64,
        resposta_wp=resposta_wp,
        wp_status="publish",
    )
    print("Resultado post inexistente:", resultado["valido"])
    print("Bloqueios:", resultado["bloqueios"])
    assert resultado["valido"] is False
    assert "POST_NAO_VINCULADO" in resultado["bloqueios"]


if __name__ == "__main__":
    test_readback_conteudo_correspondente()
    test_readback_conteudo_alterado()
    test_readback_post_inexistente()
    print("\nTodos os testes da Fase 3 passaram!")
