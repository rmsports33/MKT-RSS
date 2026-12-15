import json
import os
import tempfile
import unittest
from datetime import date
from http.server import HTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlparse
from urllib.request import urlopen

from mkt_flow_p0.search_console import serie_demanda
from mkt_flow_p0.search_console_oauth import (
    ESCOPO, ClienteSearchConsole, _Receptor, _gravar_privado, access_token_valido,
    carregar_client_secret, carregar_token, extrair_codigo, montar_url_autorizacao,
    periodo_ultimos_dias, renovar_token, trocar_codigo)


class Resposta:
    def __init__(self, status=200, corpo=None):
        self.status_code = status
        self._corpo = corpo

    def json(self):
        if self._corpo is None:
            raise ValueError("sem json")
        return self._corpo


class TransporteFalso:
    def __init__(self, respostas):
        self.respostas = list(respostas)
        self.chamadas = []

    def _atender(self, metodo, url, **kwargs):
        self.chamadas.append({"metodo": metodo, "url": url, **kwargs})
        if not self.respostas:
            raise AssertionError("chamada inesperada: " + url)
        return self.respostas.pop(0)

    def post(self, url, **kwargs):
        return self._atender("POST", url, **kwargs)

    def get(self, url, **kwargs):
        return self._atender("GET", url, **kwargs)


CLIENTE = {"client_id": "id-publico.apps.googleusercontent.com",
           "client_secret": "segredo-que-nao-pode-vazar"}
TOKEN = {"refresh_token": "r1", "access_token": "a1", "expira_em": 2 ** 40}


class CredencialTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def arquivo(self, dados, nome="client_secret.json"):
        caminho = Path(self.dir.name) / nome
        caminho.write_text(json.dumps(dados), encoding="utf-8")
        return caminho

    def test_aceita_formato_installed_e_web(self):
        for forma in ("installed", "web"):
            caminho = self.arquivo({forma: {"client_id": "id", "client_secret": "s"}},
                                  nome="%s.json" % forma)
            self.assertEqual(carregar_client_secret(caminho),
                             {"client_id": "id", "client_secret": "s"})

    def test_credencial_ausente_explica_onde_salvar(self):
        with self.assertRaises(ValueError) as erro:
            carregar_client_secret(Path(self.dir.name) / "nao-existe.json")
        self.assertIn("CREDENCIAL_AUSENTE", str(erro.exception))
        self.assertIn("nao-existe.json", str(erro.exception))

    def test_credencial_sem_campos_e_recusada(self):
        with self.assertRaises(ValueError) as erro:
            carregar_client_secret(self.arquivo({"installed": {"client_id": "id"}}))
        self.assertEqual(str(erro.exception), "CREDENCIAL_INVALIDA: client_id/client_secret ausentes")

    def test_token_ausente_orienta_autorizar(self):
        with self.assertRaises(ValueError) as erro:
            carregar_token(Path(self.dir.name) / "token.json")
        self.assertIn("--autorizar", str(erro.exception))

    def test_gravacao_privada_e_fora_do_repo(self):
        caminho = _gravar_privado(Path(self.dir.name) / "sub" / "token.json",
                                 {"refresh_token": "r1"})
        self.assertEqual(json.loads(caminho.read_text(encoding="utf-8")),
                         {"refresh_token": "r1"})
        if os.name != "nt":
            self.assertEqual(caminho.stat().st_mode & 0o777, 0o600)


class AutorizacaoTests(unittest.TestCase):
    def test_url_pede_offline_e_escopo_somente_leitura(self):
        url = montar_url_autorizacao("id", "http://127.0.0.1:9", "estado")
        parametros = parse_qs(urlparse(url).query)
        self.assertEqual(parametros["access_type"], ["offline"])
        self.assertEqual(parametros["scope"], [ESCOPO])
        self.assertEqual(parametros["state"], ["estado"])
        self.assertEqual(parametros["prompt"], ["consent"])
        self.assertEqual(parametros["redirect_uri"], ["http://127.0.0.1:9"])

    def test_codigo_valida_state_e_recusa_erro(self):
        self.assertEqual(extrair_codigo("code=abc&state=s1", "s1"), "abc")
        with self.assertRaises(ValueError) as erro:
            extrair_codigo("code=abc&state=outro", "s1")
        self.assertEqual(str(erro.exception), "STATE_INVALIDO")
        with self.assertRaises(ValueError) as erro:
            extrair_codigo("error=access_denied&state=s1", "s1")
        self.assertIn("AUTORIZACAO_RECUSADA", str(erro.exception))

    def test_servidor_local_captura_codigo(self):
        servidor = HTTPServer(("127.0.0.1", 0), _Receptor)
        servidor.resultado = {}
        servidor.state = "s1"
        thread = Thread(target=servidor.handle_request, daemon=True)
        thread.start()
        url = "http://127.0.0.1:%d/?code=xyz&state=s1" % servidor.server_address[1]
        with urlopen(url, timeout=5) as resposta:
            self.assertEqual(resposta.status, 200)
        thread.join(5)
        servidor.server_close()
        self.assertEqual(servidor.resultado, {"codigo": "xyz"})


class TokenTests(unittest.TestCase):
    def test_troca_de_codigo_guarda_refresh(self):
        transporte = TransporteFalso([Resposta(corpo={
            "access_token": "a1", "refresh_token": "r1", "expires_in": 3600})])
        token = trocar_codigo(transporte, CLIENTE, "codigo", "http://127.0.0.1:9", now=1000)
        self.assertEqual(token["refresh_token"], "r1")
        self.assertEqual(token["expira_em"], 4600)
        self.assertNotIn("client_secret", token)
        corpo = transporte.chamadas[0]["data"]
        self.assertEqual(corpo["grant_type"], "authorization_code")
        self.assertEqual(corpo["code"], "codigo")
        self.assertEqual(corpo["redirect_uri"], "http://127.0.0.1:9")

    def test_sem_refresh_token_orienta_reautorizar(self):
        transporte = TransporteFalso([Resposta(corpo={"access_token": "a1"})])
        with self.assertRaises(ValueError) as erro:
            trocar_codigo(transporte, CLIENTE, "codigo", "http://127.0.0.1:9")
        self.assertIn("SEM_REFRESH_TOKEN", str(erro.exception))

    def test_renovacao_preserva_refresh_e_usa_grant_refresh(self):
        token = {"refresh_token": "r1", "access_token": "velho", "expira_em": 0}
        transporte = TransporteFalso([Resposta(corpo={
            "access_token": "novo", "expires_in": 120})])
        novo = renovar_token(transporte, CLIENTE, token, now=500)
        self.assertEqual(novo["access_token"], "novo")
        self.assertEqual(novo["refresh_token"], "r1")
        self.assertEqual(novo["expira_em"], 620)
        self.assertEqual(transporte.chamadas[0]["data"]["grant_type"], "refresh_token")
        self.assertEqual(transporte.chamadas[0]["data"]["refresh_token"], "r1")

    def test_token_fresco_nao_chama_rede(self):
        transporte = TransporteFalso([])
        token, renovado = access_token_valido(
            transporte, CLIENTE, {"access_token": "a1", "expira_em": 2000}, now=1000)
        self.assertFalse(renovado)
        self.assertEqual(token["access_token"], "a1")

    def test_erro_de_token_nao_repete_corpo(self):
        transporte = TransporteFalso([Resposta(status=400, corpo={"erro": "segredo"})])
        with self.assertRaises(ValueError) as erro:
            trocar_codigo(transporte, CLIENTE, "codigo", "http://127.0.0.1:9")
        self.assertEqual(str(erro.exception), "TOKEN_RECUSADO_HTTP_400")
        self.assertNotIn("segredo", str(erro.exception))


class ApiTests(unittest.TestCase):
    def cliente(self, transporte):
        return ClienteSearchConsole(CLIENTE, dict(TOKEN), transport=transporte)

    @staticmethod
    def linha(dia, impressoes=100):
        return {"keys": ["galaxy s26 fe", dia], "clicks": 2,
                "impressions": impressoes, "ctr": 0.02, "position": 8.0}

    def test_consulta_real_alimenta_o_radar(self):
        dias = ["2026-12-0%d" % i for i in range(1, 8)]
        transporte = TransporteFalso([
            Resposta(corpo={"rows": [self.linha(d) for d in dias]}),
        ])
        linhas = self.cliente(transporte).linhas(
            "https://conexotech.com/", "2026-12-01", "2026-12-07")
        self.assertEqual(len(linhas), 7)
        resultado = serie_demanda(linhas, "galaxy s26 fe", now="2026-12-09T12:00:00Z")
        self.assertEqual(resultado["avaliacao"]["status"], "SINAL_OBSERVADO")
        chamada = transporte.chamadas[0]
        self.assertTrue(chamada["url"].endswith(
            "/sites/https%3A%2F%2Fconexotech.com%2F/searchAnalytics/query"))
        self.assertEqual(chamada["json"]["dimensions"], ["query", "date"])
        self.assertEqual(chamada["json"]["dataState"], "final")
        self.assertEqual(chamada["json"]["startRow"], 0)
        self.assertEqual(chamada["headers"]["Authorization"], "Bearer a1")

    def test_pagina_quando_lote_vem_cheio(self):
        transporte = TransporteFalso([
            Resposta(corpo={"rows": [self.linha("2026-12-01"), self.linha("2026-12-02")]}),
            Resposta(corpo={"rows": [self.linha("2026-12-03")]}),
        ])
        linhas = self.cliente(transporte).consultar(
            "sc-domain:conexotech.com", "2026-12-01", "2026-12-07", row_limit=2)
        self.assertEqual(len(linhas), 3)
        self.assertEqual([c["json"]["startRow"] for c in transporte.chamadas], [0, 2])

    def test_lista_sites(self):
        transporte = TransporteFalso([Resposta(corpo={"siteEntry": [
            {"siteUrl": "https://conexotech.com/", "permissionLevel": "siteOwner"}]})])
        self.assertEqual(self.cliente(transporte).listar_sites(),
                         [{"site": "https://conexotech.com/", "nivel": "siteOwner"}])

    def test_erro_http_nao_vaza_corpo_e_explica_403(self):
        transporte = TransporteFalso([Resposta(status=500, corpo={"erro": "segredo"})])
        with self.assertRaises(ValueError) as erro:
            self.cliente(transporte).listar_sites()
        self.assertEqual(str(erro.exception), "LISTAR_SITES_HTTP_500")
        self.assertNotIn("segredo", str(erro.exception))
        transporte = TransporteFalso([Resposta(status=403)])
        with self.assertRaises(ValueError) as erro:
            self.cliente(transporte).listar_sites()
        self.assertIn("SEM_PERMISSAO_HTTP_403", str(erro.exception))

    def test_site_invalido_e_periodo_invertido(self):
        cliente = self.cliente(TransporteFalso([]))
        with self.assertRaises(ValueError):
            cliente.consultar("conexotech.com", "2026-12-01", "2026-12-07")
        with self.assertRaises(ValueError) as erro:
            cliente.consultar("https://conexotech.com/", "2026-12-07", "2026-12-01")
        self.assertEqual(str(erro.exception), "PERIODO_INVERTIDO")


class PeriodoTests(unittest.TestCase):
    def test_janela_de_sete_dias_com_atraso_da_api(self):
        self.assertEqual(periodo_ultimos_dias(7, hoje=date(2026, 12, 14)),
                         ("2026-12-06", "2026-12-12"))

    def test_dias_invalidos(self):
        with self.assertRaises(ValueError):
            periodo_ultimos_dias(0)


if __name__ == "__main__":
    unittest.main()
