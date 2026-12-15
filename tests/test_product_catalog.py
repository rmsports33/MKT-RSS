import unittest
from mkt_flow_p0.product_catalog import load, match, register_candidate, identify_in_headline
from scripts.product_catalog_triage import triage

class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load()
    def test_eighteen_unique(self):
        ids = [p["id"] for p in self.catalog["products"]]
        self.assertGreaterEqual(len(ids), 18)
        self.assertEqual(len(ids), len(set(ids)))
    def test_existing_alias(self):
        self.assertEqual(match("TCL C6K 65", self.catalog)["product_id"], "tcl-c6k")
    def test_existing_case(self):
        self.assertEqual(match("  samsung Galaxy S26 FE ", self.catalog)["status"], "EXISTS")
    def test_unknown_is_not_automatically_approved(self):
        self.assertEqual(match("Novo Produto 999", self.catalog)["status"], "NEW_CANDIDATE")
    def test_no_duplicate_on_register(self):
        p = {"id":"samsung-galaxy-s26-fe","brand":"Samsung","model":"Galaxy S26 FE"}
        new, result = register_candidate(self.catalog, p)
        self.assertEqual(len(new["products"]), len(self.catalog["products"]))
        self.assertEqual(result["status"], "EXISTS")
    def test_rss_headline_matches_known_product(self):
        result = identify_in_headline("TCL C6K 65 ganha nova oferta", self.catalog)
        self.assertEqual(result["product_id"], "tcl-c6k")
        self.assertFalse(result["publication_authorized"])
    def test_rss_unknown_headline_not_registered(self):
        self.assertEqual(identify_in_headline("Novo roteador Wi-Fi", self.catalog)["status"], "NO_MATCH")
    def test_offline_batch(self):
        result = triage(["TCL C6K 55", "TCL C6K 65", "Produto desconhecido"], self.catalog)
        self.assertEqual([r["status"] for r in result],
                         ["EXISTS", "EXISTS", "NEW_CANDIDATE"])
        self.assertEqual(result[0]["product_id"], result[1]["product_id"])
        self.assertTrue(all(r["publication_authorized"] is False for r in result))
    def test_offline_batch_invalid(self):
        self.assertEqual(triage([{"produto": ""}], self.catalog)[0]["status"], "REVIEW")
    def test_link_statuses_are_explicit_and_distinct(self):
        by_id = {p["id"]: p for p in self.catalog["products"]}
        review = by_id["samsung-galaxy-a57"]["content_links"][0]
        draft = by_id["apple-iphone-17"]["content_links"][0]
        mention = by_id["lenovo-ideapad-slim-3"]["content_links"][0]
        self.assertEqual((review["status"], review["relation"], review["source"]),
                         ("publicado", "review_dedicado", "site_publico"))
        self.assertEqual((draft["post_id"], draft["status"], draft["relation"]),
                         (9589, "draft", "artigo_dedicado"))
        self.assertEqual((mention["post_id"], mention["relation"]),
                         (9251, "mencao_em_guia"))
        self.assertEqual(by_id["apple-iphone-17"]["article_ids"], [])
        self.assertEqual(by_id["samsung-galaxy-a57"]["article_ids"], [])

    def test_content_links_do_not_autorize_publication(self):
        for product in self.catalog["products"]:
            for link in product.get("content_links", []):
                self.assertIn(link["source"], {"wordpress", "site_publico"})
                self.assertIn(link["status"], {"draft", "publicado"})
                self.assertTrue(link["url"].startswith("https://conexotech.com.br/"))
                self.assertNotIn("publication_authorized", link)

    def test_commercial_variants_are_not_model_base(self):
        cases = [
            "Comparativo Apple iPhone 17 Pro e concorrentes",
            "Oferta Galaxy Tab S10 FE Plus",
            "Análise Apple iPhone 17 Pro Max",
        ]
        for headline in cases:
            with self.subTest(headline=headline):
                self.assertEqual(identify_in_headline(headline, self.catalog)["status"], "NO_MATCH")

    def test_base_models_still_match(self):
        self.assertEqual(identify_in_headline("iPhone 17 recebe atualização", self.catalog)["product_id"],
                         "apple-iphone-17")
        self.assertEqual(identify_in_headline("Galaxy Tab S10 FE chega ao varejo", self.catalog)["product_id"],
                         "samsung-galaxy-tab-s10-fe")

    def test_variants_preserved(self):
        p = next(p for p in self.catalog["products"] if p["id"] == "tcl-c6k")
        self.assertEqual({v["size_inches"] for v in p["variants"]}, {55, 65})

if __name__ == "__main__":
    unittest.main()
