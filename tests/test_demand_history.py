import json
import tempfile
import unittest
from pathlib import Path

from mkt_flow_p0.demand_history import (
    anterior, carregar, comparar, registrar)


class HistoricoTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.root = Path(self.dir.name)

    def test_grava_e_le_snapshot_imutavel(self):
        salvo = registrar("trends", "iphone 17", {"assessment": {"mean": 50}},
                          observed_at="2026-12-01T12:00:00Z", root=self.root)
        self.assertTrue(salvo["salvo"])
        repetido = registrar("trends", "iphone 17", {"assessment": {"mean": 50}},
                             observed_at="2026-12-01T12:00:00Z", root=self.root)
        self.assertFalse(repetido["salvo"])
        registros = carregar(self.root)
        self.assertEqual(len(registros), 1)
        self.assertEqual(registros[0]["query"], "iphone 17")

    def test_direcao_usa_indice_relativo_nunca_volume(self):
        registrar("trends", "iphone 17", {"assessment": {"mean": 50}},
                  observed_at="2026-12-01T12:00:00Z", root=self.root)
        base = anterior("iphone 17", source="trends", antes_de="2026-12-08T00:00:00Z",
                        root=self.root)
        atual = {"source": "trends", "query": "iphone 17",
                 "payload": {"assessment": {"mean": 60}}}
        resultado = comparar(base, atual)
        self.assertEqual(resultado["status"], "SUBINDO")
        self.assertEqual(resultado["delta_relativo"], 0.2)
        self.assertIsNone(resultado["volume_absoluto"])

    def test_variacao_pequena_e_estavel(self):
        registrar("trends", "x", {"assessment": {"mean": 50}},
                  observed_at="2026-12-01T12:00:00Z", root=self.root)
        base = anterior("x", root=self.root)
        resultado = comparar(base, {"source": "trends", "query": "x",
                                    "payload": {"assessment": {"mean": 52}}})
        self.assertEqual(resultado["status"], "ESTAVEL")

    def test_sem_base_e_fontes_diferentes(self):
        self.assertEqual(comparar(None, None)["status"], "SEM_BASE")
        base = {"source": "trends", "query": "x", "payload": {}}
        atual = {"source": "search_console", "query": "x", "payload": {}}
        self.assertEqual(comparar(base, atual)["status"], "NAO_COMPARAVEL")

    def test_conjunto_de_sugestoes_mede_ampliacao(self):
        base = {"source": "autocomplete", "query": "x",
                "payload": {"keywords": ["x preço", "x review"]}}
        atual = {"source": "autocomplete", "query": "x",
                 "payload": {"keywords": ["x preço", "x review", "x vale a pena"]}}
        resultado = comparar(base, atual)
        self.assertEqual(resultado["status"], "SUBINDO")
        self.assertEqual(resultado["novas"], ["x vale a pena"])

    def test_compara_pontuacao_de_consistencia(self):
        base = {"source": "search_console", "query": "x",
                "payload": {"pontuacao_consistencia": 50}}
        atual = {"source": "search_console", "query": "x",
                 "payload": {"pontuacao_consistencia": 70}}
        resultado = comparar(base, atual)
        self.assertEqual(resultado["status"], "SUBINDO")
        self.assertEqual(resultado["metric"], "pontuacao_de_consistencia")
        self.assertIsNone(resultado["volume_absoluto"])

    def test_historico_com_apenas_pontos_deriva_a_media(self):
        base = {"source": "trends", "query": "x",
                "payload": {"source": "trends", "points": [
                    {"at": "2026-12-01T00:00:00Z", "value": 50},
                    {"at": "2026-12-02T00:00:00Z", "value": 70}]}}
        atual = {"source": "trends", "query": "x",
                 "payload": {"source": "trends", "points": [
                     {"at": "2026-12-08T00:00:00Z", "value": 50},
                     {"at": "2026-12-09T00:00:00Z", "value": 70}]}}
        resultado = comparar(base, atual)
        self.assertEqual(resultado["status"], "ESTAVEL")
        self.assertEqual(resultado["metric"], "indice_relativo_medio")
        self.assertEqual(resultado["anterior"], 60.0)
        sc = {"source": "search_console", "query": "x",
              "payload": {"source": "search_console",
                          "points": [{"value": 10}, {"value": 20}]}}
        self.assertEqual(comparar(sc, sc)["metric"], "impressoes_medias_do_site")

    def test_arquivo_corrompido_e_ignorado(self):
        registrar("trends", "x", {"assessment": {"mean": 1}},
                  observed_at="2026-12-01T12:00:00Z", root=self.root)
        (self.root / "quebrado.json").write_text(json.dumps({"schema": "errado"}),
                                                 encoding="utf-8")
        self.assertEqual(len(carregar(self.root)), 1)


if __name__ == "__main__":
    unittest.main()
