import sqlite3
import tempfile
import unittest
from pathlib import Path

from mkt_flow_p0.pauta_promotion import propor

CANDIDATO = {
    "titulo": "Samsung Galaxy S26 FE: vale a pena?",
    "url": "https://exemplo.org/pautas/galaxy-s26-fe",
    "fonte": "radar",
    "evidence_sha256": "a" * 64,
    "fonte_sinal": "autocomplete",
}
RAZAO = "Evidencia de autocomplete e produto confirmado no catalogo."


class PromocaoTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.db = Path(self.dir.name) / "fila.db"

    def test_sem_confirmacao_nao_grava(self):
        chamadas = []
        resultado = propor(CANDIDATO, registrar=lambda *a, **k: chamadas.append(a))
        self.assertEqual(resultado["status"], "AGUARDA_CONFIRMACAO_HUMANA")
        self.assertIn("CONFIRMACAO_EXPLICITA", resultado["pendencias"])
        self.assertEqual(chamadas, [])
        self.assertFalse(resultado["publication_authorized"])

    def test_confirmado_grava_na_fila_com_evidencia_no_motivo(self):
        resultado = propor(CANDIDATO, confirm=True, reviewer="Reinaldo",
                           reason=RAZAO, db_path=self.db)
        self.assertEqual(resultado["status"], "REGISTRADA_NA_FILA")
        self.assertEqual(resultado["estado"], "DESCOBERTA")
        con = sqlite3.connect(self.db)
        try:
            motivo = con.execute("SELECT motivo FROM rss_pautas WHERE id=?",
                                 (resultado["id"],)).fetchone()[0]
        finally:
            con.close()
        self.assertIn("evidencia_sha256=" + "a" * 64, motivo)
        self.assertIn("revisor=Reinaldo", motivo)

    def test_idempotente_por_url(self):
        primeiro = propor(CANDIDATO, confirm=True, reviewer="Reinaldo",
                          reason=RAZAO, db_path=self.db)
        segundo = propor(CANDIDATO, confirm=True, reviewer="Reinaldo",
                         reason=RAZAO, db_path=self.db)
        self.assertEqual(segundo["id"], primeiro["id"])
        self.assertEqual(segundo["status"], "JA_EXISTENTE_NA_FILA")

    def test_candidato_invalido_recusado(self):
        with self.assertRaisesRegex(ValueError, "URL_HTTPS_OBRIGATORIA"):
            propor({"titulo": "x", "url": "http://inseguro"}, confirm=True,
                   reviewer="r", reason=RAZAO)
        with self.assertRaisesRegex(ValueError, "DIGEST_DE_EVIDENCIA_INVALIDO"):
            propor(dict(CANDIDATO, evidence_sha256="xyz"), confirm=True,
                   reviewer="r", reason=RAZAO)
        with self.assertRaisesRegex(ValueError, "TITULO_OBRIGATORIO"):
            propor({"url": CANDIDATO["url"]}, confirm=True, reviewer="r", reason=RAZAO)

    def test_justificativa_curta_nao_autoriza(self):
        resultado = propor(CANDIDATO, confirm=True, reviewer="Reinaldo", reason="ok")
        self.assertEqual(resultado["status"], "AGUARDA_CONFIRMACAO_HUMANA")
        self.assertIn("JUSTIFICATIVA_MINIMA_10_CHARS", resultado["pendencias"])

    def test_sinal_do_radar_indica_a_ponte(self):
        forte = dict(CANDIDATO, consistencia={
            "status": "CONSISTENTE_MODERADO",
            "pontuacao_consistencia": 70, "source": "search_console"})
        resultado = propor(forte, confirm=True, reviewer="Reinaldo",
                           reason=RAZAO, db_path=self.db)
        self.assertEqual(resultado["recomendacao"], "PROSSEGUIR")
        self.assertEqual(resultado["sinal"]["pontuacao"], 70.0)
        fraco = dict(CANDIDATO, url="https://exemplo.org/pautas/outro",
                     consistencia={"pontuacao_consistencia": 30})
        resultado2 = propor(fraco, confirm=True, reviewer="Reinaldo",
                            reason=RAZAO, db_path=self.db)
        self.assertEqual(resultado2["recomendacao"], "COLETAR_MAIS_DIAS")

    def test_pontuacao_fora_da_faixa_recusada(self):
        with self.assertRaisesRegex(ValueError, "PONTUACAO_INVALIDA"):
            propor(dict(CANDIDATO, score={"score": 150}), confirm=True,
                   reviewer="r", reason=RAZAO)


if __name__ == "__main__":
    unittest.main()
