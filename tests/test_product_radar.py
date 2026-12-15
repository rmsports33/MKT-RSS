import hashlib
import os
import sqlite3
import unittest
from unittest.mock import patch

from mkt_flow_p0.live_queue_demand import choose_existing
from mkt_flow_p0.product_radar import deduplicar, montar_relatorio, radar_de_titulos

CATALOG = {"schema": "conexo-product-catalog/1", "products": [
    {"id": "samsung-galaxy-s26-fe", "brand": "Samsung", "model": "Galaxy S26 FE",
     "aliases": ["Samsung Galaxy S26 FE"], "variants": []},
    {"id": "samsung-galaxy-tab-s10-fe", "brand": "Samsung", "model": "Galaxy Tab S10 FE",
     "aliases": ["Samsung Galaxy Tab S10 FE"], "variants": []},
]}
NOW = "2026-12-14T12:00:00Z"


class RadarProdutoTests(unittest.TestCase):
    def test_relatorio_completa_sinais_sem_autorizar_publicacao(self):
        rel = montar_relatorio(
            "Samsung Galaxy S26 FE", catalog=CATALOG,
            consultas=["Samsung Galaxy S26 FE preço",
                       "Samsung Galaxy S26 FE vale a pena",
                       "Samsung Galaxy S26 FE vs Galaxy S25"],
            fila_titulos=["Samsung Galaxy S26 FE chega ao Brasil"],
            now=NOW)
        self.assertEqual(rel["catalogo"]["status"], "EXISTS")
        self.assertEqual(rel["cobertura_existente"]["status"], "JA_COBERTO")
        self.assertFalse(rel["publication_authorized"])
        self.assertTrue(rel["human_review_required"])
        self.assertTrue(rel["prioridade_heuristica"])
        self.assertFalse(rel["demanda_medida"])
        self.assertIn("comparacao", [c["intencao"] for c in rel["clusters"]])
        self.assertIsNone(rel["consultas"]["search_volume"])
        self.assertEqual(rel["score"]["sinais"]["demanda"], None)
        self.assertIn("demanda", rel["score"]["ausentes"])

    def test_variante_distinta_nao_marca_cobertura(self):
        resultado = deduplicar("Samsung Galaxy S26 FE",
                               ["Samsung Galaxy S26 Ultra chega"], catalog=CATALOG)
        self.assertEqual(resultado["status"], "NOVO")

    def test_radar_de_titulos_agrega_e_preserva_ambiguridade(self):
        dados = radar_de_titulos(
            ["Samsung Galaxy S26 FE chega", "Samsung Galaxy S26 FE de novo",
             "Roteador novo", "Samsung Galaxy S26 FE ou Samsung Galaxy Tab S10 FE"],
            CATALOG)
        self.assertEqual(dados["produtos"][0]["product_id"], "samsung-galaxy-s26-fe")
        self.assertEqual(dados["produtos"][0]["mencoes"], 2)
        self.assertEqual(dados["sem_correspondencia"], 1)
        self.assertEqual(dados["ambiguos"], 1)
        self.assertFalse(dados["publication_authorized"])
        self.assertNotIn("exemplos", dados["produtos"][0])
        self.assertTrue(dados["prioridade_heuristica"])
        self.assertFalse(dados["demanda_medida"])
        self.assertEqual(dados["rotulo_prioridade"], "HEURISTICA_NAO_E_DEMANDA_MEDIDA")

    def test_radar_da_fila_classifica_estado_e_nota(self):
        dados = radar_de_titulos([
            {"titulo": "Samsung Galaxy S26 FE chega", "estado": "DESCOBERTA"},
            {"titulo": "Samsung Galaxy S26 FE de novo", "estado": "EM_REVISAO"},
        ], CATALOG)
        produto = dados["produtos"][0]
        self.assertEqual(produto["estados"], {"DESCOBERTA": 1, "EM_REVISAO": 1})
        self.assertEqual(produto["nota_editorial"]["origem"], "HEURISTICA_PROVISORIA")
        self.assertFalse(produto["nota_editorial"]["audiencia_medida"])

    def test_consistencia_parcial_entra_no_score_como_sinal_menor(self):
        from datetime import date
        linhas = [{"consulta": "Samsung Galaxy S26 FE preço",
                   "data": date(2026, 12, 10 + i), "impressoes": 100.0 + i,
                   "cliques": 1.0} for i in range(3)]
        rel = montar_relatorio(
            "Samsung Galaxy S26 FE", catalog=CATALOG,
            consultas=["Samsung Galaxy S26 FE preço"],
            search_console_linhas=linhas, now=NOW)
        self.assertEqual(rel["demanda"]["melhor"]["status"],
                         "SINAL_PARCIAL_CONSISTENTE")
        self.assertEqual(rel["score"]["origem_demanda"],
                         "SINAL_PARCIAL_CONSISTENTE")
        self.assertLessEqual(rel["score"]["sinais"]["demanda"], 0.85)
        self.assertEqual(rel["demanda"]["consistencia"]["melhor"]["status"],
                         "CONSISTENTE_MODERADO")


class LiveQueueCatalogoTests(unittest.TestCase):
    def test_catalogo_tem_precedencia_sobre_regex(self):
        env = {"TURSO_DATABASE_URL": "libsql://daily-fixture.turso.io",
               "TURSO_AUTH_TOKEN": "fixture"}
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE rss_pautas(id TEXT,url TEXT,titulo TEXT,publicada_em TEXT,"
                   "estado TEXT,fonte TEXT,created_at TEXT)")
        url = "https://tecnoblog.net/noticias/galaxy-tab-s10-fe/"
        uid = hashlib.sha256(url.encode()).hexdigest()[:32]
        db.execute("INSERT INTO rss_pautas VALUES (?,?,?,?,?,?,?)",
                   (uid, url, "Samsung Galaxy Tab S10 FE chega ao Brasil",
                    "2026-11-09T12:00:00Z", "DESCOBERTA", "tecnoblog",
                    "2026-11-09T12:00:00Z"))

        def execute(sql, args=()):
            return {"rows": [list(r) for r in db.execute(sql, args).fetchall()]}

        with patch.dict(os.environ, env):
            resultado = choose_existing(execute=execute, now="2026-11-09T18:00:00Z",
                                        catalog=CATALOG)
        self.assertEqual(resultado["query"], "Samsung Galaxy Tab S10 FE")
        self.assertEqual(resultado["query_origin"], "product_catalog_exact_alias")
        self.assertEqual(resultado["pauta_id"], uid)
        self.assertFalse(resultado["queue_changed"])


if __name__ == "__main__":
    unittest.main()
