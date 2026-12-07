"""
Testes — custo real (8): rpc mede usage e grava no DB
pytest tests/unit/test_custo_real.py -v
"""
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import pipeline_rss as P


TEST_EDITORIAL_BRIEF = {
    "genre": "noticia",
    "reader": "Leitores que precisam interpretar documentação técnica disponível.",
    "need": "Identificar consequências e limites dos fatos fornecidos nas fontes.",
    "angle": "Distinguir informação documentada de hipótese ainda não demonstrada.",
    "contribution": "Explicar critérios práticos sustentados pelos documentos fornecidos.",
    "limits": "Não inventar testes próprios, preços, medições ou experiências de uso."
}


def test_custo_gravado(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "DB_PATH", tmp_path / "c.db")
    ext = {"titulo": "T", "texto": "corpo " * 500, "palavras": 500, "qualidade_ok": True, "imagem": ""}
    rw = {"titulo_seo": "T", "meta_description": "m", "slug": "s", "tags": [], "texto_markdown": "x " * 300,
          "palavras": 300, "uso_tokens": {"total": 1234}, "custo_usd_estimado": 0.0015}
    with patch("mkt_flow_p0.content_filter.filtrar_por_tema", return_value={"veredito": "APROVADO"}), \
         patch("mkt_flow_p0.content_filter.filtrar_item_rss", return_value={"veredito": "APROVADO", "categorias": []}), \
         patch("mkt_flow_p0.extractor.extrair_conteudo", return_value=ext), \
         patch("mkt_flow_p0.content_filter.filtrar_conteudo", return_value={"veredito": "APROVADO", "categorias": [], "trechos": [], "total_sinais": 0}), \
         patch("mkt_flow_p0.rewriter.reescrever_materia", return_value=rw), \
         patch("mkt_flow_p0.image_protocol.plan_image", return_value={"status": "PESQUISA_NAO_EXECUTADA"}), \
         patch("mkt_flow_p0.wp_publisher.garantir_categoria", return_value=1), \
         patch("mkt_flow_p0.wp_publisher.garantir_tag", return_value=2), \
         patch("mkt_flow_p0.wp_publisher.publicar_no_wordpress", return_value={"post_id": 123, "status": "draft", "link": "https://example.com/?p=123"}), \
         patch.dict("os.environ", {}, clear=False):
        # Sem credenciais WordPress não há caminho de escrita: o resultado
        # bloqueado ainda deve carregar custo e tokens medidos.
        monkeypatch.delenv("WP_URL", raising=False)
        monkeypatch.delenv("WP_USER", raising=False)
        monkeypatch.delenv("WP_APP_PASSWORD", raising=False)
        r = P.processar_item({"titulo": "T", "resumo": "t", "link": "https://x", "fonte": "blog", "editorial_brief": TEST_EDITORIAL_BRIEF})
        assert r["acao"] == "bloqueado" and r["escreveu"] is False
        assert r["custo_usd"] == 0.0015 and r["tokens"] == 1234
    # C19: custo real permanece no resultado; nao registrar como publicacao.
    assert not (tmp_path / "c.db").exists()
