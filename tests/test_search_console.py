import json
import tempfile
import unittest
from pathlib import Path

from mkt_flow_p0.search_console import (
    avaliar_consistencia, carregar_export, resumo, serie_demanda)

NOW = "2026-12-09T12:00:00Z"


def csv_linhas(dias, consulta="galaxy s26 fe", inicio="2026-12-01", impressoes=100):
    from datetime import date, timedelta
    base = date.fromisoformat(inicio)
    linhas = ["query,date,impressions,clicks"]
    for i in range(dias):
        linhas.append("%s,%s,%s,%s" % (consulta, (base + timedelta(days=i)).isoformat(),
                                      impressoes + i, 2))
    return "\n".join(linhas) + "\n"


class SearchConsoleTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def arquivo(self, texto, sufixo=".csv"):
        caminho = Path(self.dir.name) / ("export" + sufixo)
        caminho.write_text(texto, encoding="utf-8")
        return caminho

    def test_sete_dias_completos_viram_demanda_observada(self):
        linhas = carregar_export(self.arquivo(csv_linhas(7)))
        resultado = serie_demanda(linhas, "galaxy s26 fe", now=NOW)
        self.assertEqual(resultado["avaliacao"]["status"], "SINAL_OBSERVADO")
        self.assertEqual(resultado["avaliacao"]["metric"], "site_impressions")
        self.assertEqual(len(resultado["demanda"]["points"]), 7)
        self.assertIsNone(resultado["avaliacao"]["market_search_volume"])

    def test_periodo_incompleto_permanece_incompleto(self):
        linhas = carregar_export(self.arquivo(csv_linhas(5)))
        resultado = serie_demanda(linhas, "galaxy s26 fe", now=NOW)
        self.assertEqual(resultado["status"], "NAO_VERIFICADA")
        self.assertEqual(resultado["reason"], "PERIODO_INCOMPLETO")
        self.assertNotIn("demanda", resultado)

    def test_buraco_no_meio_nao_e_preenchido(self):
        texto = csv_linhas(8).replace("galaxy s26 fe,2026-12-03,102,2\n", "")
        linhas = carregar_export(self.arquivo(texto))
        resultado = serie_demanda(linhas, "galaxy s26 fe", now=NOW)
        self.assertEqual(resultado["reason"], "PERIODO_NAO_CONSECUTIVO")
        self.assertEqual(resultado["dias_ausentes"], ["2026-12-03"])

    def test_periodo_vencido_nao_recupera_elegibilidade(self):
        linhas = carregar_export(self.arquivo(csv_linhas(7)))
        resultado = serie_demanda(linhas, "galaxy s26 fe", now="2026-12-20T12:00:00Z")
        self.assertEqual(resultado["reason"], "PERIODO_VENCIDO")

    def test_exportacao_json_e_colunas_obrigatorias(self):
        caminho = self.arquivo(json.dumps([
            {"query": "a", "date": "2026-12-01", "impressions": 10},
        ]), sufixo=".json")
        self.assertEqual(carregar_export(caminho)[0]["consulta"], "a")
        with self.assertRaises(ValueError):
            carregar_export(self.arquivo("query,date\nx,2026-12-01\n"))

    def test_numero_brasileiro_com_milhar_e_decimal(self):
        caminho = self.arquivo(json.dumps([
            {"query": "a", "date": "2026-12-01", "impressions": "1.234,5"},
        ]), sufixo=".json")
        self.assertEqual(carregar_export(caminho)[0]["impressoes"], 1234.5)

    def test_json_nativo_da_api_com_keys_e_metricas(self):
        caminho = self.arquivo(json.dumps({"rows": [
            {"keys": ["galaxy s26 fe", "2026-12-07"], "clicks": 2,
             "impressions": 120, "ctr": 0.016, "position": 8.1},
            {"keys": ["galaxy s26 fe", "2026-12-08"], "clicks": 3,
             "impressions": 130},
        ]}), sufixo=".json")
        linhas = carregar_export(caminho)
        self.assertEqual(linhas[0]["consulta"], "galaxy s26 fe")
        self.assertEqual(linhas[0]["data"].isoformat(), "2026-12-07")
        self.assertEqual(linhas[0]["impressoes"], 120.0)

    def test_resumo_ordena_por_impressoes_sem_volume_de_mercado(self):
        texto = csv_linhas(7, consulta="produto a") + csv_linhas(
            7, consulta="produto b", impressoes=10).replace(
            "query,date,impressions,clicks\n", "")
        dados = resumo(self.arquivo(texto), now=NOW)
        self.assertEqual(dados["consultas"][0]["consulta"], "produto a")
        self.assertIsNone(dados["market_search_volume"])
        self.assertTrue(dados["mede_somente_site_proprio"])
        self.assertFalse(dados["publication_authorized"])

    def test_consistencia_de_3_dias_e_moderada_e_elegivel(self):
        linhas = carregar_export(self.arquivo(csv_linhas(3)))
        resultado = avaliar_consistencia(linhas, "galaxy s26 fe",
                                         now="2026-12-05T12:00:00Z")
        self.assertEqual(resultado["status"], "CONSISTENTE_MODERADO")
        self.assertTrue(resultado["elegivel_para_pesquisa"])
        self.assertFalse(resultado["demanda_7d_verificada"])
        self.assertEqual(resultado["sinal_para_score"]["status"],
                         "SINAL_PARCIAL_CONSISTENTE")
        self.assertIsNone(resultado["search_volume"])

    def test_consistencia_de_7_dias_uniformes_e_forte(self):
        linhas = carregar_export(self.arquivo(csv_linhas(7)))
        resultado = avaliar_consistencia(linhas, "galaxy s26 fe", now=NOW)
        self.assertEqual(resultado["status"], "CONSISTENTE_FORTE")
        self.assertTrue(resultado["demanda_7d_verificada"])

    def test_pico_de_um_dia_nao_e_elegivel_mesmo_com_sete_dias(self):
        from datetime import date, timedelta
        texto = ["query,date,impressions,clicks"]
        base = date(2026, 12, 1)
        for i, valor in enumerate([1000] + [10] * 6):
            texto.append("galaxy s26 fe,%s,%s,1" % (
                (base + timedelta(days=i)).isoformat(), valor))
        linhas = carregar_export(self.arquivo("\n".join(texto) + "\n"))
        resultado = avaliar_consistencia(linhas, "galaxy s26 fe", now=NOW)
        self.assertEqual(resultado["status"], "PICO_ISOLADO")
        self.assertTrue(resultado["demanda_7d_verificada"])
        self.assertFalse(resultado["elegivel_para_pesquisa"])
        self.assertIsNone(resultado["sinal_para_score"])

    def test_consistencia_desatualizada_e_ausente(self):
        linhas = carregar_export(self.arquivo(csv_linhas(7)))
        vencida = avaliar_consistencia(linhas, "galaxy s26 fe",
                                       now="2026-12-20T12:00:00Z")
        self.assertEqual(vencida["status"], "DESATUALIZADO")
        self.assertFalse(vencida["elegivel_para_pesquisa"])
        ausente = avaliar_consistencia(linhas, "outra consulta", now=NOW)
        self.assertEqual(ausente["status"], "EVIDENCIA_INSUFICIENTE")

    def test_consulta_casa_sem_diferenciar_maiusculas(self):
        linhas = carregar_export(self.arquivo(csv_linhas(7)))
        resultado = avaliar_consistencia(linhas, "GALAXY S26 FE", now=NOW)
        self.assertEqual(resultado["dias_presentes"], 7)


if __name__ == "__main__":
    unittest.main()
