import json
import tempfile
import unittest
from pathlib import Path

from mkt_flow_p0.pauta_promotion import propor
from mkt_flow_p0.pauta_signals import (
    carregar, de_consistencia, expirado, montar_sinal, salvar, vincular_pauta)

COLETADO = "2026-12-14T12:00:00Z"
JANELA = {"inicio": "2026-12-07", "fim": "2026-12-13"}
PAUTA = {"pauta_id": "pauta_001", "pauta_url": "https://conexotech.com.br/artigo/",
         "consulta_pauta": "soundbar com hdmi arc"}


def sinal(tipo="audiencia_propria", **kwargs):
    base = dict(tipo=tipo, fonte="google_search_console_api",
                consulta="soundbar com hdmi arc", janela=JANELA,
                coletado_em=COLETADO, valor_bruto={"pontuacao_consistencia": 70},
                metodo="api_search_console")
    if tipo == "volume_estimado":
        base["valor_bruto"] = 12000
    base.update(kwargs)
    return montar_sinal(**base)


class SinalTests(unittest.TestCase):
    def test_quatro_tipos_com_unidades_proprias(self):
        unidades = {
            "sugestao_observada": ("sugestao", "informativo_titulo_texto"),
            "interesse_relativo": ("indice_0_100", "comparativo_entre_produtos"),
            "audiencia_propria": ("impressoes", "prioritario_do_proprio_site"),
            "volume_estimado": ("buscas_mes", "estimativa_separada"),
        }
        for tipo, (unidade, peso) in unidades.items():
            payload = sinal(tipo)["payload"]
            self.assertEqual(payload["unidade"], unidade)
            self.assertEqual(payload["peso_decisao"], peso)
            self.assertFalse(payload["publication_authorized"])
            self.assertEqual(payload["estimativa"], tipo == "volume_estimado")

    def test_unidade_de_outro_tipo_e_recusada(self):
        with self.assertRaises(ValueError) as erro:
            sinal("audiencia_propria", unidade="buscas_mes")
        self.assertIn("UNIDADE_INCOMPATIVEL", str(erro.exception))

    def test_estimativa_exige_metodo(self):
        with self.assertRaises(ValueError) as erro:
            sinal("volume_estimado", metodo="")
        self.assertEqual(str(erro.exception), "METODO_OBRIGATORIO_PARA_ESTIMATIVA")

    def test_hash_detecta_adulteracao(self):
        bundle = sinal()
        bundle["payload"]["consulta"] = "outra"
        with self.assertRaises(ValueError) as erro:
            vincular_pauta(bundle, now=COLETADO, **PAUTA)
        self.assertEqual(str(erro.exception), "SINAL_DIGEST_MISMATCH")

    def test_janela_invertida_e_revisao_invalida(self):
        with self.assertRaises(ValueError):
            sinal(janela={"inicio": "2026-12-13", "fim": "2026-12-07"})
        with self.assertRaises(ValueError):
            sinal(revisao={"reviewer": "", "reason": "x", "reviewed_at": COLETADO})

    def test_expiracao(self):
        bundle = sinal(validade_dias=7)
        self.assertFalse(expirado(bundle, now="2026-12-20T12:00:00Z"))
        self.assertTrue(expirado(bundle, now="2026-12-22T12:00:00Z"))
        with self.assertRaises(ValueError) as erro:
            vincular_pauta(bundle, now="2026-12-30T12:00:00Z", **PAUTA)
        self.assertEqual(str(erro.exception), "SINAL_EXPIRADO")

    def test_termo_exato_parcial_e_divergente(self):
        exato = vincular_pauta(sinal(), now=COLETADO, **PAUTA)
        self.assertEqual(exato["correspondencia"], "EXATA")
        parcial = vincular_pauta(sinal(), now=COLETADO, pauta_id="p1",
                                 pauta_url=PAUTA["pauta_url"],
                                 consulta_pauta="hdmi arc")
        self.assertEqual(parcial["correspondencia"], "PARCIAL")
        with self.assertRaises(ValueError) as erro:
            vincular_pauta(sinal(), now=COLETADO, pauta_id="p1",
                           pauta_url=PAUTA["pauta_url"], consulta_pauta="geladeira")
        self.assertEqual(str(erro.exception), "TERMO_DIVERGENTE_DA_PAUTA")

    def test_vinculo_alimenta_promocao_sem_aprovar(self):
        link = vincular_pauta(sinal(), now=COLETADO, **PAUTA)
        self.assertTrue(link["revisao_humana_obrigatoria"])
        self.assertFalse(link["publication_authorized"])
        proposta = propor(link["candidato"])
        self.assertEqual(proposta["status"], "AGUARDA_CONFIRMACAO_HUMANA")
        self.assertIn("REVISOR_HUMANO", proposta["pendencias"])
        self.assertIn("CONFIRMACAO_EXPLICITA", proposta["pendencias"])

    def test_volume_estimado_fica_separado_do_sinal_de_audiencia(self):
        link = vincular_pauta(sinal("volume_estimado"), now=COLETADO, **PAUTA)
        self.assertEqual(link["volume_estimado"], 12000)
        self.assertNotIn("demanda", json.dumps(link["candidato"]).lower())
        self.assertTrue(link["sinal"]["estimativa"])

    def test_de_consistencia_usa_contrato_do_search_console(self):
        consistencia = {"consulta": "soundbar com hdmi arc",
                        "avaliado_em": COLETADO, "status": "CONSISTENTE_MODERADO",
                        "motivo": "BUSCA_SUSTENTADA_NO_PERIODO",
                        "pontuacao_consistencia": 61.5, "dias_presentes": 4}
        bundle = de_consistencia(consistencia, fonte="google_search_console_api",
                                 janela=JANELA)
        payload = bundle["payload"]
        self.assertEqual(payload["tipo"], "audiencia_propria")
        self.assertEqual(payload["valor_bruto"]["pontuacao_consistencia"], 61.5)
        self.assertEqual(payload["valor_bruto"]["status"], "CONSISTENTE_MODERADO")

    def test_salvar_e_carregar(self):
        with tempfile.TemporaryDirectory() as diretorio:
            caminho = Path(diretorio) / "sinal.json"
            salvar(sinal(), caminho)
            self.assertEqual(carregar(caminho)["payload"]["tipo"], "audiencia_propria")
            with self.assertRaises(FileExistsError):
                salvar(sinal(), caminho)


if __name__ == "__main__":
    unittest.main()
