import io
import json
import unittest
from types import SimpleNamespace

import research


class ConsoleCp1252(io.StringIO):
    encoding = "cp1252"


class EmissaoTests(unittest.TestCase):
    def _emitir(self, dados, **kwargs):
        args = SimpleNamespace(json=True, output=None, **kwargs)
        original = research.sys.stdout
        research.sys.stdout = ConsoleCp1252()
        try:
            research._emitir(dados, args)
            return research.sys.stdout.getvalue()
        finally:
            research.sys.stdout = original

    def test_json_com_caractere_fora_do_console_nao_quebra(self):
        saida = self._emitir({"titulo": "monitor 34\u2033", "preco": None})
        self.assertEqual(json.loads(saida)["titulo"], "monitor 34\u2033")

    def test_ascii_puro_continua_legivel(self):
        saida = self._emitir({"produto": "Galaxy S26 FE", "score": 79.6})
        self.assertIn("Galaxy S26 FE", saida)
        self.assertEqual(json.loads(saida)["score"], 79.6)


if __name__ == "__main__":
    unittest.main()
