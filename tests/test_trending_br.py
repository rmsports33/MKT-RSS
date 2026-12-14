import unittest

from mkt_flow_p0.trending_br import coletar, filtrar, parse_feed, relevancia

XML = """<?xml version="1.0" encoding="UTF-8"?>
<rss xmlns:ht="https://trends.google.com/trending/rss" version="2.0">
<channel><title>Daily Search Trends</title>
<item>
  <title>Samsung Galaxy S26 FE</title>
  <ht:approx_traffic>2000+</ht:approx_traffic>
  <pubDate>Mon, 14 Dec 2026 04:00:00 -0800</pubDate>
  <ht:news_item>
    <ht:news_item_title>Noticia do produto</ht:news_item_title>
    <ht:news_item_url>https://exemplo.org/a</ht:news_item_url>
    <ht:news_item_source>Exemplo</ht:news_item_source>
  </ht:news_item>
  <ht:news_item>
    <ht:news_item_url>http://inseguro.example/b</ht:news_item_url>
  </ht:news_item>
</item>
<item><title>festa</title><ht:approx_traffic>200+</ht:approx_traffic></item>
<item><title>iPhone 17 preço</title></item>
</channel></rss>"""

CATALOG = {"schema": "conexo-product-catalog/1", "products": [
    {"id": "samsung-galaxy-s26-fe", "brand": "Samsung", "model": "Galaxy S26 FE",
     "aliases": ["Samsung Galaxy S26 FE"], "variants": []},
]}


class Resposta:
    def __init__(self, conteudo):
        self.content = conteudo
        self.text = conteudo.decode("utf-8")

    def raise_for_status(self):
        return None


class TrendingTests(unittest.TestCase):
    def test_parse_limita_e_valida(self):
        itens = parse_feed(XML)
        self.assertEqual([i["termo"] for i in itens],
                         ["Samsung Galaxy S26 FE", "festa", "iPhone 17 preço"])
        self.assertEqual(itens[0]["trafego_aproximado_texto"], "2000+")
        self.assertTrue(itens[0]["publicado_em"].startswith("2026-12-14T12:00:00"))
        self.assertEqual(len(itens[0]["noticias"]), 1)
        self.assertEqual(itens[0]["noticias"][0]["url"], "https://exemplo.org/a")
        with self.assertRaises(ValueError):
            parse_feed(b"<rss><channel>")

    def test_coleta_declara_indice_sem_volume(self):
        envelope = coletar(fetcher=lambda *a, **k: Resposta(XML.encode("utf-8")))
        self.assertEqual(envelope["status"], "OBSERVADO")
        self.assertIsNone(envelope["search_volume"])
        self.assertFalse(envelope["seven_day_demand_verified"])

    def test_falha_de_rede_e_estado_explicito(self):
        def falhar(*a, **k):
            raise OSError("sem rede")
        envelope = coletar(fetcher=falhar)
        self.assertEqual(envelope["status"], "INDISPONIVEL")
        self.assertEqual(envelope["termos"], [])
        self.assertEqual(envelope["error_type"], "OSError")

    def test_relevancia_usa_catalogo_e_tema(self):
        self.assertTrue(relevancia("Samsung Galaxy S26 FE", CATALOG)["relevante"])
        self.assertEqual(relevancia("Samsung Galaxy S26 FE", CATALOG)["motivo"], "catalogo")
        self.assertTrue(relevancia("iPhone 17 preço", CATALOG)["relevante"])
        self.assertFalse(relevancia("festa", CATALOG)["relevante"])
        self.assertEqual(relevancia("festa", CATALOG)["motivo"], "FORA_DO_TEMA")
        self.assertFalse(relevancia("diario digital", CATALOG)["relevante"])

    def test_filtro_preserva_contagens(self):
        envelope = coletar(fetcher=lambda *a, **k: Resposta(XML.encode("utf-8")))
        dados = filtrar(envelope, CATALOG)
        self.assertEqual(dados["total_recebidos"], 3)
        self.assertEqual(dados["total_relevantes"], 2)
        self.assertEqual(len(dados["termos"]), 2)
        self.assertFalse(dados["publication_authorized"])
        todos = filtrar(envelope, CATALOG, apenas_relevantes=False)
        self.assertEqual(len(todos["termos"]), 3)


if __name__ == "__main__":
    unittest.main()
