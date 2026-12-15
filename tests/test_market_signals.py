import json
import unittest

from mkt_flow_p0.market_signals import consultar, consultar_varios, resumo


class MercadoTests(unittest.TestCase):
    def test_bing_osjson_vira_sugestoes_unicas_sem_volume(self):
        def fetcher(url, timeout=8):
            self.assertIn("api.bing.com", url)
            self.assertIn("soundbar", url)
            return ["soundbar", ["soundbar samsung", "soundbar lg", "soundbar samsung"]]

        r = consultar("soundbar", provedor="bing", fetcher=fetcher)
        self.assertEqual(r["status"], "SUGESTOES_OBSERVADAS")
        self.assertEqual(r["sugestoes"], ["soundbar samsung", "soundbar lg"])
        self.assertTrue(r["proxy_de_mercado"])
        self.assertIsNone(r["volume_absoluto"])
        self.assertIsNone(r["search_volume"])

    def test_duckduckgo_com_objetos_phrase(self):
        r = consultar("tv", provedor="duckduckgo",
                      fetcher=lambda url, timeout=8: ["tv", [{"phrase": "tv 4k"},
                                                             {"phrase": "tv 50"}]] )
        self.assertEqual(r["sugestoes"], ["tv 4k", "tv 50"])

    def test_falha_fecha_sem_vazar_mensagem(self):
        def falha(url, timeout=8):
            raise RuntimeError("segredo-do-provedor")
        r = consultar("tv", provedor="bing", fetcher=falha)
        self.assertEqual(r["status"], "INDISPONIVEL")
        self.assertEqual(r["error_type"], "RuntimeError")
        self.assertNotIn("segredo", json.dumps(r))

    def test_sem_sugestao_nao_e_demanda_zero(self):
        r = consultar("xyz", provedor="youtube",
                      fetcher=lambda url, timeout=8: ["xyz", []])
        self.assertEqual(r["status"], "SEM_SUGESTOES")
        self.assertIsNone(r["search_volume"])

    def test_timeout_e_429_falham_uma_vez_sem_retry(self):
        for erro in (TimeoutError("timeout"), RuntimeError("HTTP 429")):
            chamadas = []

            def falha(url, timeout=8, _erro=erro):
                chamadas.append(url)
                raise _erro

            r = consultar("tv", provedor="bing", fetcher=falha)
            self.assertEqual(r["status"], "INDISPONIVEL")
            self.assertEqual(len(chamadas), 1)
            self.assertNotIn("429", json.dumps(r))

    def test_termo_e_provedor_invalidos(self):
        with self.assertRaises(ValueError):
            consultar("", provedor="bing")
        with self.assertRaises(ValueError):
            consultar("tv", provedor="inexistente")

    def test_resumo_separa_provedores_sem_somar_metricas(self):
        resultados = consultar_varios(
            "tv", provedores=("bing", "duckduckgo"),
            fetcher=lambda url, timeout=8: ["tv", ["tv 4k", "tv 50"]])
        dados = resumo(resultados)
        self.assertEqual([p["status"] for p in dados["provedores"]],
                         ["SUGESTOES_OBSERVADAS", "SUGESTOES_OBSERVADAS"])
        self.assertEqual(dados["sugestoes_unicas"], ["tv 4k", "tv 50"])
        self.assertIsNone(dados["volume_absoluto"])
        self.assertFalse(dados["publication_authorized"])


if __name__ == "__main__":
    unittest.main()
