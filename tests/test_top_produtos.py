"""Testes do Top 10 por segmento: sinais separados, sem volume inventado."""

from datetime import date, datetime, timedelta, timezone

from mkt_flow_p0.product_catalog import load as load_catalog, normalize
from mkt_flow_p0.top_produtos import montar_top10

HOJE = date(2026, 12, 15)
AGORA = datetime(2026, 12, 15, 12, tzinfo=timezone.utc).isoformat()


def _catalogo():
    return {"schema": "conexo-product-catalog/1", "products": [
        {"id": "a", "brand": "Samsung", "model": "Galaxy A57", "segmento": "smartphones",
         "aliases": ["Samsung Galaxy A57"], "editorial_score_preliminary": 9,
         "article_ids": [], "content_links": []},
        {"id": "b", "brand": "Xiaomi", "model": "Redmi Note 13", "segmento": "smartphones",
         "aliases": ["Xiaomi Redmi Note 13"], "editorial_score_preliminary": 8,
         "article_ids": ["x"], "content_links": []},
        {"id": "c", "brand": "Samsung", "model": "ViewFinity S7", "segmento": "monitores",
         "aliases": ["Samsung ViewFinity S7"], "editorial_score_preliminary": 8.5,
         "article_ids": [], "content_links": []},
    ]}


def _linhas_sc():
    linhas = []
    for delta in range(7):
        dia = HOJE - timedelta(days=7 + delta)
        linhas.append({"consulta": "Samsung Galaxy A57 preço", "data": dia,
                       "impressoes": 20.0, "cliques": 2.0})
    return linhas


def _demandas():
    def serie(query, valores):
        inicio = datetime(2026, 12, 7, tzinfo=timezone.utc)
        return {"source": "trends", "query": query, "geo": "BR",
                "source_url": "https://trends.google.com/trends/explore?q=x",
                "period_start": inicio.isoformat(),
                "period_end": (inicio + timedelta(days=7)).isoformat(),
                "observed_at": datetime(2026, 12, 14, tzinfo=timezone.utc).isoformat(),
                "comparison_group": "lote-smartphones",
                "_lote": "lote-smartphones",
                "_produto_id": "a" if "A57" in query else "b",
                "points": [{"at": (inicio + timedelta(days=i)).isoformat(),
                             "value": v, "partial": False}
                            for i, v in enumerate(valores)]}
    return [serie("Samsung Galaxy A57", [10, 20, 30, 40, 50, 60, 70]),
            serie("Xiaomi Redmi Note 13", [70, 60, 50, 40, 30, 20, 10])]


def test_top10_separa_segmento_faixa_e_cobertura():
    precos = {"a": {"preco": 1500, "data_captura": "2026-12-14", "fonte": "loja"},
              "b": {"preco": 3000, "data_captura": "2026-12-14", "fonte": "loja"},
              "c": {"preco": 2500}}
    rel = montar_top10(_catalogo(), search_console_linhas=_linhas_sc(),
                       demandas=_demandas(), precos=precos, now=AGORA)
    seg = {s["segmento"]: s for s in rel["segmentos"]}
    assert rel["ranking_eh_volume_absoluto"] is False
    assert rel["publication_authorized"] is False
    assert [p["product_id"] for p in seg["smartphones"]["produtos"]] == ["a", "b"]
    assert seg["smartphones"]["produtos"][0]["sinais"]["search_console"]["impressoes"] == 140
    assert seg["smartphones"]["produtos"][0]["sinais"]["trends"]["percentil_no_lote"] == 1.0
    assert seg["smartphones"]["produtos"][1]["proxima_acao"].startswith("atualizar")
    assert seg["monitores"]["produtos"][0]["faixa_preco"] == "sem_preco_datado"
    assert seg["smartphones"]["comparativos_sugeridos"]


def test_sem_sinais_nao_inventa_score_de_demanda():
    rel = montar_top10(_catalogo(), now=AGORA)
    a = rel["segmentos"][0]["produtos"][0]
    anterior = next(
        p for s in rel["segmentos"] for p in s["produtos"] if p["product_id"] == "a")
    assert anterior["score_orientacao"] == 90.0  # so o componente editorial existe
    assert anterior["sinais"]["search_console"]["status"] == "NAO_COLETADO"
    assert anterior["sinais"]["trends"] is None


def test_catalogo_real_tem_segmento_e_fontes_curadas():
    catalogo = load_catalog()
    assert len(catalogo["products"]) >= 18
    assert all(p.get("segmento") for p in catalogo["products"])
    com_fonte = [p for p in catalogo["products"] if p.get("fonte_oficial_url")]
    assert len(com_fonte) >= 27
    assert all(p["fonte_oficial_url"].startswith("https://") for p in com_fonte)
    assert sum(1 for p in catalogo["products"]
               if p.get("disponibilidade_brasil") == "confirmada") >= 5


def test_alias_de_variante_nao_vaza_para_modelo_base():
    assert normalize("Samsung Galaxy A57") != normalize("Samsung Galaxy A57 Plus")
