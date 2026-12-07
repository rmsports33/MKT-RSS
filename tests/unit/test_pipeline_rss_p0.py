"""
Testes P0 — pipeline_rss (tudo mockado, sem rede/LLM/WP)
pytest tests/test_pipeline_rss_p0.py -v
"""
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).parent.parent))
import pipeline_rss


TEST_EDITORIAL_BRIEF = {
    "genre": "noticia",
    "reader": "Leitores que precisam interpretar documentação técnica disponível.",
    "need": "Identificar consequências e limites dos fatos fornecidos nas fontes.",
    "angle": "Distinguir informação documentada de hipótese ainda não demonstrada.",
    "contribution": "Explicar critérios práticos sustentados pelos documentos fornecidos.",
    "limits": "Não inventar testes próprios, preços, medições ou experiências de uso."
}

ITEM = {"titulo": "Novo notebook", "resumo": "Review", "link": "https://x/n", "fonte": "blog", "editorial_brief": TEST_EDITORIAL_BRIEF}


def _fluxo_ok(**kw):
    return {"acao": "publicado_rascunho", "run_id": "abc", "titulo_seo": "T", "palavras": 500, "wp": {}}


def test_bloqueado_na_pauta():
    with patch("mkt_flow_p0.content_filter.filtrar_item_rss",
               return_value={"veredito": "BLOQUEADO", "categorias": ["apostas"]}):
        import pipeline_rss as P
        r = P.processar_item(ITEM)
        assert r["acao"] == "bloqueado"


def test_falha_texto_curto():
    with patch("mkt_flow_p0.content_filter.filtrar_item_rss",
               return_value={"veredito": "APROVADO", "categorias": []}), \
         patch("mkt_flow_p0.extractor.extrair_conteudo",
               return_value={"palavras": 30, "qualidade_ok": False, "texto": "curto"}):
        import pipeline_rss as P
        assert P.processar_item(ITEM)["acao"] == "falha"


def test_dry_run_ok():
    ext = {"titulo": "T", "texto": "corpo " * 500, "palavras": 500, "qualidade_ok": True, "imagem": ""}
    with patch("mkt_flow_p0.content_filter.filtrar_item_rss",
               return_value={"veredito": "APROVADO", "categorias": []}), \
         patch("mkt_flow_p0.extractor.extrair_conteudo", return_value=ext), \
         patch("mkt_flow_p0.content_filter.filtrar_conteudo",
               return_value={"veredito": "APROVADO", "categorias": [], "trechos": [], "total_sinais": 0}):
        import pipeline_rss as P
        r = P.processar_item(ITEM, dry_run=True)
        assert r["acao"] == "dry_run_ok" and r["palavras"] == 500


def test_publicado_rascunho_mockado(tmp_path, monkeypatch):
    import pipeline_rss as P
    monkeypatch.setattr(P, "DB_PATH", tmp_path / "rss.db")
    ext = {"titulo": "T", "texto": "corpo " * 500, "palavras": 500, "qualidade_ok": True, "imagem": ""}
    rw = {"titulo_seo": "Titulo SEO", "meta_description": "m", "slug": "s", "tags": ["t"],
          "texto_markdown": "texto " * 300, "palavras": 300}
    with patch("mkt_flow_p0.content_filter.filtrar_item_rss",
               return_value={"veredito": "APROVADO", "categorias": []}), \
         patch("mkt_flow_p0.extractor.extrair_conteudo", return_value=ext), \
         patch("mkt_flow_p0.content_filter.filtrar_conteudo",
               return_value={"veredito": "APROVADO", "categorias": [], "trechos": [], "total_sinais": 0}), \
         patch("mkt_flow_p0.seo.enriquecer_com_keywords", return_value=["kw1", "kw2"]), \
         patch("mkt_flow_p0.rewriter.reescrever_materia", return_value=rw), \
         patch("mkt_flow_p0.wp_publisher.garantir_categoria", return_value=1), \
         patch("mkt_flow_p0.wp_publisher.garantir_tag", return_value=2), \
         patch("mkt_flow_p0.wp_publisher.publicar_no_wordpress", return_value={"post_id": 123, "status": "draft", "link": "https://example.com/?p=123"}), \
         patch.dict("os.environ", {}, clear=False):
        monkeypatch.setenv("WP_URL", "https://example.com")
        monkeypatch.setenv("WP_USER", "tester")
        monkeypatch.setenv("WP_APP_PASSWORD", "test-only")
        r = P.processar_item(ITEM)
        # Sem pacote de revisão no mock, o pipeline recusa criar rascunho:
        # é o contrato atual, mais seguro que escrever texto não revisado.
        assert r["acao"] == "falha" and r["motivo"] == "handoff_editorial_ausente"
        assert r["escreveu"] is False


def test_keywords_chegam_ao_rewriter(tmp_path, monkeypatch):
    """KW do Autocomplete (mockado, sem rede) deve chegar ao reescrever_materia."""
    import pipeline_rss as P
    monkeypatch.setattr(P, "DB_PATH", tmp_path / "rss.db")
    ext = {"titulo": "Galaxy X", "texto": "corpo " * 500, "palavras": 500,
           "qualidade_ok": True, "imagem": ""}
    rw = {"titulo_seo": "T", "meta_description": "m", "slug": "s", "tags": ["t"],
          "texto_markdown": "texto " * 300, "palavras": 300}
    chamadas = {}
    def fake_rewrite(*a, **kw):
        chamadas.update(kw)
        return rw
    with patch("mkt_flow_p0.content_filter.filtrar_item_rss",
               return_value={"veredito": "APROVADO", "categorias": []}), \
         patch("mkt_flow_p0.extractor.extrair_conteudo", return_value=ext), \
         patch("mkt_flow_p0.content_filter.filtrar_conteudo",
               return_value={"veredito": "APROVADO", "categorias": [], "trechos": [], "total_sinais": 0}), \
         patch("mkt_flow_p0.seo.enriquecer_com_keywords", return_value=["galaxy x preço"]), \
         patch("mkt_flow_p0.rewriter.reescrever_materia", side_effect=fake_rewrite), \
         patch("mkt_flow_p0.wp_publisher.garantir_categoria", return_value=1), \
         patch("mkt_flow_p0.wp_publisher.garantir_tag", return_value=2), \
         patch("mkt_flow_p0.wp_publisher.publicar_no_wordpress", return_value={"post_id": 123, "status": "draft", "link": "https://example.com/?p=123"}), \
         patch.dict("os.environ", {}, clear=False):
        monkeypatch.setenv("WP_URL", "https://example.com")
        monkeypatch.setenv("WP_USER", "tester")
        monkeypatch.setenv("WP_APP_PASSWORD", "test-only")
        r = P.processar_item(ITEM)
        # Sem pacote de revisão no mock, o pipeline recusa criar rascunho:
        # é o contrato atual, mais seguro que escrever texto não revisado.
        assert r["acao"] == "falha" and r["motivo"] == "handoff_editorial_ausente"
        assert r["escreveu"] is False
        assert chamadas.get("keywords") == ["galaxy x preço"]


def test_keywords_falha_nao_trava(tmp_path, monkeypatch):
    """Se o Autocomplete falhar, a pauta segue sem keywords (falha limpa)."""
    import pipeline_rss as P
    monkeypatch.setattr(P, "DB_PATH", tmp_path / "rss.db")
    ext = {"titulo": "T", "texto": "corpo " * 500, "palavras": 500, "qualidade_ok": True, "imagem": ""}
    rw = {"titulo_seo": "T", "meta_description": "m", "slug": "s", "tags": ["t"],
          "texto_markdown": "texto " * 300, "palavras": 300}
    chamadas = {}
    def fake_rewrite(*a, **kw):
        chamadas.update(kw)
        return rw
    with patch("mkt_flow_p0.content_filter.filtrar_item_rss",
               return_value={"veredito": "APROVADO", "categorias": []}), \
         patch("mkt_flow_p0.extractor.extrair_conteudo", return_value=ext), \
         patch("mkt_flow_p0.content_filter.filtrar_conteudo",
               return_value={"veredito": "APROVADO", "categorias": [], "trechos": [], "total_sinais": 0}), \
         patch("mkt_flow_p0.seo.enriquecer_com_keywords", side_effect=RuntimeError("sem rede")), \
         patch("mkt_flow_p0.rewriter.reescrever_materia", side_effect=fake_rewrite), \
         patch("mkt_flow_p0.wp_publisher.garantir_categoria", return_value=1), \
         patch("mkt_flow_p0.wp_publisher.garantir_tag", return_value=2), \
         patch("mkt_flow_p0.wp_publisher.publicar_no_wordpress", return_value={"post_id": 123, "status": "draft", "link": "https://example.com/?p=123"}), \
         patch.dict("os.environ", {}, clear=False):
        monkeypatch.setenv("WP_URL", "https://example.com")
        monkeypatch.setenv("WP_USER", "tester")
        monkeypatch.setenv("WP_APP_PASSWORD", "test-only")
        r = P.processar_item(ITEM)
        # Sem pacote de revisão no mock, o pipeline recusa criar rascunho:
        # é o contrato atual, mais seguro que escrever texto não revisado.
        assert r["acao"] == "falha" and r["motivo"] == "handoff_editorial_ausente"
        assert r["escreveu"] is False
        assert chamadas.get("keywords") == []
