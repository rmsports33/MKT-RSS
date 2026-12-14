import unittest

from mkt_flow_p0.opportunity_score import PESOS, avaliar

NOW = "2026-12-14T12:00:00Z"


class ScoreTests(unittest.TestCase):
    def test_todos_os_sinais(self):
        resultado = avaliar(
            demanda={"status": "SINAL_OBSERVADO"},
            editorial={"nota": 10},
            produto={"status": "EXISTS", "commercial_status": "active"},
            frescor="2026-12-14T11:00:00Z",
            afiliado=True, now=NOW)
        self.assertEqual(resultado["cobertura"], 1.0)
        self.assertEqual(resultado["ausentes"], [])
        self.assertTrue(0 <= resultado["score"] <= 100)
        self.assertFalse(resultado["publication_authorized"])
        self.assertFalse(resultado["audiencia_medida"])
        self.assertIsNone(resultado["volume_busca"])

    def test_sinal_ausente_reduz_cobertura_e_nao_inventa_valor(self):
        resultado = avaliar(editorial={"nota": 8}, now=NOW)
        self.assertEqual(resultado["ausentes"],
                         ["afiliado", "demanda", "frescor", "produto"])
        self.assertEqual(resultado["cobertura"], PESOS["editorial"] / 100.0)
        self.assertFalse(resultado["confiavel"])
        self.assertEqual(resultado["sinais"]["demanda"], None)

    def test_demanda_nao_verificada_nao_vira_sinal(self):
        resultado = avaliar(demanda={"status": "NAO_VERIFICADA",
                                     "reason": "DEMANDA_INCOMPLETA_OU_VENCIDA"},
                            now=NOW)
        self.assertIsNone(resultado["sinais"]["demanda"])
        self.assertIn("demanda", resultado["ausentes"])

    def test_produto_descontinuado_zera_sinal(self):
        resultado = avaliar(produto={"status": "EXISTS",
                                     "commercial_status": "discontinued"}, now=NOW)
        self.assertEqual(resultado["sinais"]["produto"], 0.0)

    def test_sem_sinais_nao_pontua(self):
        resultado = avaliar(now=NOW)
        self.assertEqual(resultado["score"], 0.0)
        self.assertEqual(resultado["cobertura"], 0.0)
        self.assertFalse(resultado["confiavel"])


if __name__ == "__main__":
    unittest.main()
