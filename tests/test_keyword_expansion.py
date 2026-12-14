import unittest

from mkt_flow_p0.keyword_research import (
    classificar_intencao, expandir_consultas, package_record, sugerir_keywords_review)


def fake_fetcher(semente):
    tabela = {
        "fone jbl": ["fone jbl bluetooth", "fone jbl preço"],
        "fone jbl vale a pena": ["fone jbl vale a pena"],
        "fone jbl preço": ["fone jbl preço"],
        "fone jbl review": ["fone jbl review"],
        "fone jbl melhor": ["melhor fone jbl"],
    }
    return tabela.get(semente, [])


class ExpansaoTests(unittest.TestCase):
    def test_expande_com_proveniencia_e_sem_semente_sintetica(self):
        env = expandir_consultas("fone jbl", limit=5, fetcher=fake_fetcher)
        self.assertEqual(env["status"], "SUGESTOES_OBSERVADAS")
        self.assertIn("fone jbl bluetooth", env["keywords"])
        self.assertEqual(len(env["keywords"]), len(set(k.casefold() for k in env["keywords"])))
        self.assertLessEqual(len(env["keywords"]), 5)
        self.assertNotIn("fone jbl", env["keywords"])
        self.assertEqual(env["origem_por_keyword"]["fone jbl bluetooth"], "fone jbl")
        self.assertIsNone(env["search_volume"])
        self.assertFalse(env["seven_day_demand_verified"])
        self.assertFalse(env["fallback_sintetico"])

    def test_sem_resposta_nao_inventa_termos(self):
        env = expandir_consultas("produto xyz", limit=5, fetcher=lambda s: [])
        self.assertEqual(env["status"], "SEM_DADOS")
        self.assertEqual(env["keywords"], [])

    def test_limite_invalido_recusado(self):
        for limite in (0, 51):
            with self.assertRaises(ValueError):
                expandir_consultas("x", limit=limite, fetcher=lambda s: [])

    def test_intencao_lexical(self):
        casos = {"iphone 17 vs galaxy s26": "comparacao",
                 "iphone 17 preço": "compra",
                 "iphone 17 vale a pena": "avaliacao",
                 "como usar iphone 17": "como_fazer",
                 "iphone 17 problema de bateria": "suporte",
                 "iphone 17 novidades": "descoberta"}
        for consulta, esperado in casos.items():
            self.assertEqual(classificar_intencao(consulta), esperado, consulta)


class CompatibilidadeTests(unittest.TestCase):
    def test_fallback_sintetico_agora_e_opt_in(self):
        self.assertEqual(sugerir_keywords_review("abc xyz", limit=3, fetcher=lambda s: []), [])
        legado = sugerir_keywords_review("abc xyz", limit=3, usar_fallback=True,
                                         fetcher=lambda s: [])
        self.assertEqual(legado[0], "abc xyz")

    def test_registro_de_pacote_nunca_promete_pass(self):
        registro = package_record(["fone jbl preço"])
        self.assertEqual(registro["status"], "SUGESTOES_OBSERVADAS")
        self.assertIsNone(registro["volume"])
        self.assertEqual(set(registro), {"status", "decision", "evidence", "origin",
                                         "geo", "checked_at", "volume"})
        self.assertEqual(package_record([])["status"], "SEM_DADOS")


if __name__ == "__main__":
    unittest.main()
