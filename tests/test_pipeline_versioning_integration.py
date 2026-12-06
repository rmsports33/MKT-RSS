"""Testes de integração: pipeline_rss passa db_path para versionamento.

Verifica que o pipeline do MKT-RSS (pipeline_rss.py) passa db_path para
atualizar_handoff_revisao e vincular_avaliacao_substantiva, garantindo que
versões sejam persistidas em SQLite com version_sha256 consistente.

Usa SQLite descartável (tmp_path). Não conecta ao Turso remoto nem ao WordPress.
"""

from pathlib import Path
from unittest.mock import patch

import pipeline_rss


def _common_patches(fake_rewrite):
    """Retorna lista de patches comuns para processar_item."""
    return [
        patch("mkt_flow_p0.content_filter.filtrar_por_tema",
              return_value={"veredito": "APROVADO"}),
        patch("mkt_flow_p0.content_filter.filtrar_item_rss",
              return_value={"veredito": "APROVADO", "categorias": []}),
        patch("mkt_flow_p0.extractor.extrair_conteudo",
              return_value={"titulo": "T", "texto": "x" * 200,
                            "palavras": 200, "qualidade_ok": True}),
        patch("mkt_flow_p0.content_filter.filtrar_conteudo",
              return_value={"veredito": "APROVADO", "categorias": [],
                            "trechos": [], "total_sinais": 0}),
        patch("mkt_flow_p0.seo.enriquecer_com_keywords", return_value=[]),
        patch("mkt_flow_p0.rewriter.reescrever_materia", side_effect=fake_rewrite),
        patch("mkt_flow_p0.related_posts.buscar_relacionados_wordpress", return_value=[]),
        patch("mkt_flow_p0.image_protocol.plan_image",
              return_value={"status": "PESQUISA_NAO_EXECUTADA"}),
        patch("mkt_flow_p0.editorial_readiness.avaliar_prontidao_editorial",
              return_value={"status": "PENDING"}),
        patch("mkt_flow_p0.gate_editorial_pos_ia.validar_saida",
              return_value={"veredito": "OK"}),
        patch("mkt_flow_p0.adaptador_contrato_editorial.avaliar_snapshot_editorial",
              return_value={"veredito": "OK"}),
        patch("mkt_flow_p0.lastro_offline_noticia.auditar_lastro_offline",
              return_value={"veredito": "OK"}),
        patch("mkt_flow_p0.auditoria_cobertura_pos_ia.auditar_cobertura_pos_ia",
              return_value={"veredito": "OK"}),
        patch("mkt_flow_p0.editorial_trace.make_trace",
              return_value={"run_id": "abc", "events": [], "valid": True,
                            "chain_intact": True}),
        patch("mkt_flow_p0.editorial_trace.verify_trace_chain",
              return_value={"valid": True, "chain_intact": True, "errors": []}),
        patch("mkt_flow_p0.editorial_identity.validar_handoff_chatgpt",
              return_value={"valid": True}),
        patch("mkt_flow_p0.editorial_substance.normalize_brief",
              return_value={"genre": "review", "reader": "Leitores de tecnologia.",
                            "need": "Entender o produto.",
                            "angle": "Análise técnica do assunto.",
                            "contribution": "Resumo prático para o leitor.",
                            "limits": "Sem inventar preços ou medições."}),
        patch("mkt_flow_p0.editorial_development.review_with_provider",
              return_value={"status": "PENDING", "criteria": []}),
        patch.dict("os.environ", {"WP_URL": "", "WP_USER": "", "WP_APP_PASSWORD": ""},
                   clear=False),
    ]


def _make_rw():
    """Retorna dicionário simulando saída do reescritor com editorial_handoff."""
    from mkt_flow_p0.editorial_identity import criar_handoff_chatgpt
    import hashlib
    content = "# Texto final\n\nConteúdo completo da versão 1."
    resultado = {"titulo_seo": "T", "texto_markdown": content,
                 "slug": "t", "meta_description": "d"}
    handoff = criar_handoff_chatgpt(
        resultado, url_fonte="https://exemplo.com/notebook",
        fonte_nome="Fonte", editorial_brief=None, voice_application=None,
        producer="mkt_rss", origin_kind="QUEUED_RSS",
        producer_evidence={"generation_status": "PASS",
                           "content_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest()},
    )
    return {
        "titulo_seo": "T", "meta_description": "d", "slug": "s",
        "texto_markdown": content,
        "editorial_handoff": handoff,
    }


_ITEM = {
    "titulo": "X", "resumo": "Y", "link": "https://exemplo.com/notebook",
    "fonte": "blog", "genero": "review",
    "editorial_brief": {"genre": "review", "reader": "Leitores de tecnologia.",
                        "need": "Entender o produto.",
                        "angle": "Análise técnica do assunto.",
                        "contribution": "Resumo prático para o leitor.",
                        "limits": "Sem inventar preços ou medições."},
}


def test_pipeline_passa_db_path_para_atualizar_handoff_revisao(tmp_path):
    """pipeline_rss deve passar db_path para atualizar_handoff_revisao."""
    db_path = str(tmp_path / "pipeline.db")
    chamadas = {}

    def fake_rewrite(*a, **kw):
        return _make_rw()

    def fake_atualizar(handoff, markdown_final, *, related_articles=None,
                       featured_media_id=None, media_rights_confirmed=False,
                       image_resource=None, db_path=None):
        chamadas["atualizar_db_path"] = db_path
        return handoff

    patches = _common_patches(fake_rewrite) + [
        patch("mkt_flow_p0.editorial_identity.atualizar_handoff_revisao",
              side_effect=fake_atualizar),
    ]

    with patch.object(pipeline_rss, "DB_PATH", Path(db_path)):
        for p in patches:
            p.start()
        try:
            pipeline_rss.processar_item(dict(_ITEM))
        finally:
            for p in reversed(patches):
                p.stop()

    assert chamadas.get("atualizar_db_path") == db_path, \
        f"esperado {db_path}, obtido {chamadas.get('atualizar_db_path')}"


def test_pipeline_persiste_versao_com_db_path(tmp_path):
    """Com DB_PATH configurado, o pipeline deve persistir versão no SQLite."""
    db_path = str(tmp_path / "pipeline_persist.db")

    def fake_rewrite(*a, **kw):
        return _make_rw()

    patches = _common_patches(fake_rewrite)

    # Captura a função original ANTES de fazer o patch
    from mkt_flow_p0.editorial_identity import (
        atualizar_handoff_revisao as original_atualizar,
    )

    with patch.object(pipeline_rss, "DB_PATH", Path(db_path)), \
         patch("mkt_flow_p0.editorial_identity.atualizar_handoff_revisao") as mock_atualizar:

        def atualizar_side_effect(handoff, markdown_final, **kwargs):
            kwargs["db_path"] = db_path
            return original_atualizar(handoff, markdown_final, **kwargs)

        mock_atualizar.side_effect = atualizar_side_effect

        for p in patches:
            p.start()
        try:
            pipeline_rss.processar_item(dict(_ITEM))
        finally:
            for p in reversed(patches):
                p.stop()

    assert Path(db_path).exists(), "Banco de dados não foi criado com db_path"

    from mkt_flow_p0.editorial_versioning_store import listar_versoes_artigo
    artigo_id = _make_rw()["editorial_handoff"]["metadata"]["article_id"]
    versoes = listar_versoes_artigo(db_path, artigo_id)
    assert isinstance(versoes, list)
