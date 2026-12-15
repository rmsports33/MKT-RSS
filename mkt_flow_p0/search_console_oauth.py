"""Conector OAuth do Google Search Console (somente leitura).

Complementa ``search_console.py`` (importação de arquivo exportado): autoriza
uma vez no navegador, guarda o token em arquivo privado FORA do repositório e
consulta a API oficial. Escopo apenas de leitura (``webmasters.readonly``):
nunca publica, nunca altera o site.

Segredos nunca entram no repositório nem na saída do CLI. O JSON do OAuth é
baixado do Google Cloud pelo proprietário e apontado por variável de ambiente
ou por ``--credential``.
"""
import json
import os
import secrets
import time
import webbrowser
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, quote, urlencode, urlparse

import requests

from mkt_flow_p0.search_console import MAX_LINHAS, normalizar_linhas

ESCOPO = "https://www.googleapis.com/auth/webmasters.readonly"
AUTORIZACAO_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
API_BASE = "https://www.googleapis.com/webmasters/v3"
TIMEOUT = 20
ROW_LIMIT = 25000
MAX_PAGINAS = 10
ATRASO_PADRAO_DIAS = 2

ENV_CLIENT_SECRET = "CONEXO_SEARCH_CONSOLE_CLIENT_SECRET"
ENV_TOKEN = "CONEXO_SEARCH_CONSOLE_TOKEN"
DIR_PADRAO = Path.home() / ".conexo" / "search-console"

DIMENSOES = ("query", "date", "page", "country", "device")


def caminho_credencial_padrao():
    return Path(os.environ.get(ENV_CLIENT_SECRET) or (DIR_PADRAO / "client_secret.json"))


def caminho_token_padrao():
    return Path(os.environ.get(ENV_TOKEN) or (DIR_PADRAO / "token.json"))


def carregar_client_secret(caminho=None):
    """Lê o JSON baixado do Google Cloud (formato ``installed`` ou ``web``)."""
    caminho = Path(caminho or caminho_credencial_padrao())
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise ValueError(
            "CREDENCIAL_AUSENTE: salve o JSON do OAuth em " + str(caminho)) from None
    except (OSError, json.JSONDecodeError):
        raise ValueError("CREDENCIAL_INVALIDA: JSON ilegível em " + str(caminho)) from None
    bloco = dados.get("installed") or dados.get("web") if isinstance(dados, dict) else None
    bloco = bloco or dados
    client_id = str(bloco.get("client_id") or "").strip()
    client_secret = str(bloco.get("client_secret") or "").strip()
    if not client_id or not client_secret:
        raise ValueError("CREDENCIAL_INVALIDA: client_id/client_secret ausentes")
    return {"client_id": client_id, "client_secret": client_secret}


def _gravar_privado(caminho, dados):
    """Grava JSON com permissão 0600 (melhor esforço no Windows)."""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    texto = json.dumps(dados, ensure_ascii=False, indent=2) + "\n"
    descritor = os.open(caminho, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descritor, "w", encoding="utf-8") as stream:
        stream.write(texto)
    try:
        caminho.chmod(0o600)
    except OSError:
        pass
    return caminho


def montar_url_autorizacao(client_id, redirect_uri, state, escopo=ESCOPO):
    parametros = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": escopo,
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "state": state,
    }
    return AUTORIZACAO_URL + "?" + urlencode(parametros)


def extrair_codigo(query_string, state):
    """Valida o ``state`` anti-CSRF e devolve o ``code`` do redirecionamento."""
    parametros = parse_qs(query_string or "")
    if parametros.get("state", [""])[0] != state:
        raise ValueError("STATE_INVALIDO")
    if parametros.get("error"):
        raise ValueError("AUTORIZACAO_RECUSADA: " + parametros["error"][0][:60])
    codigo = parametros.get("code", [""])[0]
    if not codigo:
        raise ValueError("CODIGO_AUSENTE")
    return codigo


def _post_token(transport, dados):
    resposta = transport.post(TOKEN_URL, data=dados, timeout=TIMEOUT)
    status = getattr(resposta, "status_code", 0)
    if status != 200:
        # Nunca repetir o corpo: pode conter detalhes sensíveis.
        raise ValueError("TOKEN_RECUSADO_HTTP_%s" % status)
    try:
        corpo = resposta.json()
    except Exception:
        raise ValueError("TOKEN_RESPOSTA_INVALIDA") from None
    if not isinstance(corpo, dict) or not corpo.get("access_token"):
        raise ValueError("TOKEN_INVALIDO")
    return corpo


def trocar_codigo(transport, client, codigo, redirect_uri, now=None):
    corpo = _post_token(transport, {
        "code": codigo,
        "client_id": client["client_id"],
        "client_secret": client["client_secret"],
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
    })
    refresh = str(corpo.get("refresh_token") or "")
    if not refresh:
        raise ValueError(
            "SEM_REFRESH_TOKEN: revogue o acesso em myaccount.google.com e autorize de novo")
    agora = int(now if now is not None else time.time())
    return {
        "refresh_token": refresh,
        "access_token": corpo["access_token"],
        "expira_em": agora + int(corpo.get("expires_in") or 0),
        "scope": corpo.get("scope", ESCOPO),
        "token_type": corpo.get("token_type", "Bearer"),
    }


def renovar_token(transport, client, token, now=None):
    refresh = token.get("refresh_token")
    if not refresh:
        raise ValueError("TOKEN_SEM_REFRESH: rode --autorizar de novo")
    corpo = _post_token(transport, {
        "client_id": client["client_id"],
        "client_secret": client["client_secret"],
        "refresh_token": refresh,
        "grant_type": "refresh_token",
    })
    agora = int(now if now is not None else time.time())
    novo = dict(token)
    novo.update(access_token=corpo["access_token"],
                expira_em=agora + int(corpo.get("expires_in") or 0))
    return novo


def access_token_valido(transport, client, token, now=None, margem=60):
    """Devolve ``(token, renovado)``; renova só quando expirado ou perto disso."""
    agora = float(now if now is not None else time.time())
    atual = token.get("access_token")
    expira = float(token.get("expira_em") or 0)
    if atual and expira > agora + margem:
        return token, False
    return renovar_token(transport, client, token, now=agora), True


def carregar_token(caminho=None):
    caminho = Path(caminho or caminho_token_padrao())
    if not caminho.exists():
        raise ValueError("TOKEN_AUSENTE: rode --autorizar primeiro")
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        raise ValueError("TOKEN_INVALIDO: arquivo ilegível; rode --autorizar") from None
    if not isinstance(dados, dict) or not dados.get("refresh_token"):
        raise ValueError("TOKEN_INVALIDO: rode --autorizar")
    return dados


def autorizar(client, token_path=None, transport=None, abrir=webbrowser.open,
              timeout_s=180):
    """Fluxo único no navegador (loopback); salva o refresh token privado."""
    transport = transport or requests.Session()
    servidor = HTTPServer(("127.0.0.1", 0), _Receptor)
    porta = servidor.server_address[1]
    redirect_uri = "http://127.0.0.1:%d" % porta
    state = secrets.token_urlsafe(24)
    servidor.resultado = {}
    servidor.state = state

    thread = Thread(target=servidor.handle_request, daemon=True)
    thread.start()
    url = montar_url_autorizacao(client["client_id"], redirect_uri, state)
    try:
        if not abrir(url):
            raise ValueError("NAVEGADOR_NAO_ABRIU: abra manualmente " + url)
        thread.join(timeout_s)
        if thread.is_alive():
            raise ValueError("AUTORIZACAO_EXPIRADA: nenhuma resposta em %ss" % timeout_s)
        if servidor.resultado.get("erro"):
            raise ValueError(servidor.resultado["erro"])
        codigo = servidor.resultado.get("codigo")
        if not codigo:
            raise ValueError("AUTORIZACAO_SEM_CODIGO")
    finally:
        servidor.server_close()
    token = trocar_codigo(transport, client, codigo, redirect_uri)
    return _gravar_privado(token_path or caminho_token_padrao(), token)


class _Receptor(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            codigo = extrair_codigo(urlparse(self.path).query, self.server.state)
            self.server.resultado["codigo"] = codigo
            status, corpo = 200, "Autorização recebida. Você já pode fechar esta aba."
        except ValueError as erro:
            self.server.resultado["erro"] = str(erro)
            status, corpo = 400, "Não foi possível concluir: " + str(erro)
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(("<!doctype html><meta charset='utf-8'><p>%s</p>" % corpo)
                         .encode("utf-8"))

    def log_message(self, *args):
        pass


def periodo_ultimos_dias(dias=7, hoje=None, atraso_dias=ATRASO_PADRAO_DIAS):
    """Janela fechada terminando alguns dias atrás (a API tem atraso de dados)."""
    if not isinstance(dias, int) or not 1 <= dias <= 365:
        raise ValueError("DIAS_DEVE_SER_1_A_365")
    if not isinstance(atraso_dias, int) or not 0 <= atraso_dias <= 30:
        raise ValueError("ATRASO_INVALIDO")
    referencia = hoje or datetime.now(timezone.utc).date()
    if isinstance(referencia, str):
        referencia = date.fromisoformat(referencia[:10])
    fim = referencia - timedelta(days=atraso_dias)
    inicio = fim - timedelta(days=dias - 1)
    return inicio.isoformat(), fim.isoformat()


class ClienteSearchConsole:
    """Cliente mínimo da API webmasters v3 com token renovável."""

    def __init__(self, client, token, token_path=None, transport=None,
                 base=API_BASE, timeout=TIMEOUT):
        self.client = client
        self.token = dict(token)
        self.token_path = Path(token_path) if token_path else None
        self.transport = transport or requests.Session()
        self.base = base.rstrip("/")
        self.timeout = timeout

    def _access_token(self):
        self.token, renovado = access_token_valido(self.transport, self.client, self.token)
        if renovado and self.token_path:
            _gravar_privado(self.token_path, self.token)
        return self.token["access_token"]

    def _headers(self):
        return {"Authorization": "Bearer " + self._access_token(),
                "Content-Type": "application/json"}

    @staticmethod
    def _json(resposta, contexto):
        status = getattr(resposta, "status_code", 0)
        if status == 401:
            raise ValueError("TOKEN_RECUSADO_HTTP_401")
        if status == 403:
            raise ValueError("SEM_PERMISSAO_HTTP_403: confira o site na conta dona da credencial")
        if status == 429:
            raise ValueError("LIMITE_DE_REQUISICOES_HTTP_429")
        if status != 200:
            raise ValueError("%s_HTTP_%s" % (contexto, status))
        try:
            dados = resposta.json()
        except Exception:
            raise ValueError(contexto + "_RESPOSTA_INVALIDA") from None
        if not isinstance(dados, dict):
            raise ValueError(contexto + "_RESPOSTA_INVALIDA")
        return dados

    def listar_sites(self):
        resposta = self.transport.get(self.base + "/sites",
                                      headers=self._headers(), timeout=self.timeout)
        dados = self._json(resposta, "LISTAR_SITES")
        entradas = dados.get("siteEntry") or []
        if not isinstance(entradas, list):
            raise ValueError("LISTAR_SITES_RESPOSTA_INVALIDA")
        return [{"site": str(item.get("siteUrl")),
                 "nivel": item.get("permissionLevel")}
                for item in entradas
                if isinstance(item, dict) and item.get("siteUrl")]

    def consultar(self, site, inicio, fim, dimensoes=DIMENSOES[:2],
                  row_limit=ROW_LIMIT, max_paginas=MAX_PAGINAS):
        site = str(site or "").strip()
        if not (site.startswith("https://") or site.startswith("http://")
                or site.startswith("sc-domain:")):
            raise ValueError(
                "SITE_INVALIDO: use a URL exata como aparece no Search Console")
        try:
            inicial = date.fromisoformat(str(inicio)[:10])
            final = date.fromisoformat(str(fim)[:10])
        except ValueError:
            raise ValueError("DATA_INVALIDA: use AAAA-MM-DD") from None
        if inicial > final:
            raise ValueError("PERIODO_INVERTIDO")
        dimensoes = tuple(dimensoes or ())
        if not dimensoes or any(d not in DIMENSOES for d in dimensoes):
            raise ValueError("DIMENSOES_INVALIDAS")
        if not isinstance(row_limit, int) or not 1 <= row_limit <= ROW_LIMIT:
            raise ValueError("ROW_LIMIT_INVALIDO")

        url = self.base + "/sites/" + quote(site, safe="") + "/searchAnalytics/query"
        linhas, pagina = [], 0
        while pagina < max_paginas and len(linhas) < MAX_LINHAS:
            corpo = {"startDate": inicial.isoformat(), "endDate": final.isoformat(),
                     "dimensions": list(dimensoes), "rowLimit": row_limit,
                     "startRow": len(linhas), "dataState": "final"}
            resposta = self.transport.post(url, json=corpo,
                                           headers=self._headers(), timeout=self.timeout)
            dados = self._json(resposta, "CONSULTAR")
            lote = dados.get("rows") or []
            if not isinstance(lote, list):
                raise ValueError("CONSULTAR_RESPOSTA_INVALIDA")
            linhas.extend(item for item in lote if isinstance(item, dict))
            pagina += 1
            if len(lote) < row_limit:
                break
        return linhas[:MAX_LINHAS]

    def linhas(self, site, inicio, fim):
        """Linhas no mesmo formato do export, prontas para ``search_console``."""
        return normalizar_linhas(self.consultar(site, inicio, fim,
                                               dimensoes=("query", "date")))


def abrir_cliente(credential=None, token_path=None, transport=None):
    client = carregar_client_secret(credential)
    caminho_token = Path(token_path) if token_path else caminho_token_padrao()
    token = carregar_token(caminho_token)
    return ClienteSearchConsole(client, token, token_path=caminho_token,
                                transport=transport)
