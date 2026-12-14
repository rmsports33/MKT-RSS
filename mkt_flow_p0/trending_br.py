"""Tendências do momento no Brasil via RSS público do Google Trends.

É um sinal de DESCOBERTA: mostra termos em alta agora, não uma série de sete
dias e não volume absoluto. O campo ``approx_traffic`` do provedor é preservado
como texto e nunca promovido a ``search_volume``. Falha de rede é estado
explícito, jamais uma lista vazia interpretada como "nada em alta".

Sem chave, sem custo, sem IA. Nada aqui cria pauta ou publica.
"""
import json
import re
import unicodedata
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit

import requests

FEED_URL = "https://trends.google.com/trending/rss?geo=BR"
NS = {"ht": "https://trends.google.com/trending/rss"}
HEADERS = {"User-Agent": "Mozilla/5.0 (MKT-RSS radar)"}
MAX_ITENS = 100
MAX_NOTICIAS = 5
MAX_XML = 2 * 1024 * 1024
TEMA_PATH = Path(__file__).resolve().parent / "tema_keywords.json"


def _normalizar(texto):
    valor = unicodedata.normalize("NFKD", str(texto or "").casefold())
    return re.sub(r"\s+", " ", "".join(
        c for c in valor if not unicodedata.combining(c))).strip()


def _https(url):
    try:
        p = urlsplit(str(url or ""))
        return (p.scheme == "https" and bool(p.hostname)
                and p.username is None and p.password is None)
    except ValueError:
        return False


def _data_rss(texto):
    if not texto:
        return None
    try:
        momento = parsedate_to_datetime(texto)
    except (TypeError, ValueError, IndexError, OverflowError):
        return None
    if momento is None or momento.tzinfo is None:
        return None
    return momento.astimezone(timezone.utc).isoformat()


def parse_feed(conteudo):
    """Converte o XML do Trends em itens limitados; não confia no tamanho."""
    if isinstance(conteudo, str):
        conteudo = conteudo.encode("utf-8")
    if not isinstance(conteudo, (bytes, bytearray)) or len(conteudo) > MAX_XML:
        raise ValueError("FEED_INVALIDO_OU_GRANDE")
    try:
        raiz = ET.fromstring(bytes(conteudo))
    except ET.ParseError:
        raise ValueError("FEED_XML_INVALIDO") from None
    canal = raiz.find("channel")
    if canal is None:
        raise ValueError("FEED_SEM_CANAL")
    itens = []
    for item in canal.findall("item")[:MAX_ITENS]:
        termo = (item.findtext("title") or "").strip()
        if not termo:
            continue
        noticias = []
        for noticia in item.findall("ht:news_item", NS)[:MAX_NOTICIAS]:
            url = (noticia.findtext("ht:news_item_url", namespaces=NS) or "").strip()
            if not _https(url):
                continue
            noticias.append({
                "titulo": (noticia.findtext("ht:news_item_title", namespaces=NS) or "").strip()[:300],
                "url": url[:2048],
                "fonte": (noticia.findtext("ht:news_item_source", namespaces=NS) or "").strip()[:100],
            })
        itens.append({
            "termo": termo[:200],
            "trafego_aproximado_texto": (item.findtext(
                "ht:approx_traffic", namespaces=NS) or "").strip()[:20],
            "publicado_em": _data_rss(item.findtext("pubDate")),
            "noticias": noticias,
        })
    return itens


def coletar(fetcher=None, timeout=10, agora=None):
    """Uma leitura do feed; estado explícito quando indisponível."""
    consultar = fetcher or requests.get
    observado = (agora or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()
    base = {"source": "google_trends_trending_rss", "geo": "BR",
            "observed_at": observado, "search_volume": None,
            "seven_day_demand_verified": False,
            "metric": "trafego_aproximado_do_provedor_texto"}
    try:
        resposta = consultar(FEED_URL, timeout=timeout, headers=HEADERS)
        resposta.raise_for_status()
        conteudo = getattr(resposta, "content", None) or getattr(resposta, "text", "")
        termos = parse_feed(conteudo)
    except ValueError as erro:
        return dict(base, status="FEED_INVALIDO", error_type=str(erro), termos=[])
    except Exception as erro:
        return dict(base, status="INDISPONIVEL", error_type=type(erro).__name__, termos=[])
    return dict(base, status="OBSERVADO" if termos else "SEM_DADOS", termos=termos)


def _contem(texto, termo):
    """Casamento por palavra: 'ia' não pode casar dentro de 'diario'."""
    if not termo:
        return False
    return re.search(r"(?<![a-z0-9])" + re.escape(termo) + r"(?![a-z0-9])",
                     texto) is not None


def _temas():
    try:
        dados = json.loads(TEMA_PATH.read_text(encoding="utf-8"))
        return ([_normalizar(t) for t in dados.get("incluir", []) if str(t).strip()],
                [_normalizar(t) for t in dados.get("excluir", []) if str(t).strip()])
    except (OSError, ValueError, TypeError):
        return [], []


def relevancia(termo, catalog=None):
    """Classifica um termo em alta contra catálogo e tema editorial existentes."""
    texto = _normalizar(termo)
    if not texto:
        return {"relevante": False, "motivo": "TERMO_VAZIO"}
    if catalog:
        try:
            from mkt_flow_p0.product_catalog import identify_in_headline
            ident = identify_in_headline(termo, catalog)
        except (OSError, ValueError, KeyError, TypeError):
            ident = {"status": "NO_MATCH"}
        if ident.get("status") == "CANDIDATE_MATCH":
            return {"relevante": True, "motivo": "catalogo",
                    "produto_id": ident.get("product_id")}
        if ident.get("status") == "REVIEW":
            return {"relevante": True, "motivo": "catalogo_ambiguo",
                    "candidatos": ident.get("candidate_ids", [])}
    incluir, excluir = _temas()
    if any(_contem(texto, t) for t in excluir):
        return {"relevante": False, "motivo": "TEMA_EXCLUIDO"}
    if any(_contem(texto, t) for t in incluir):
        return {"relevante": True, "motivo": "tema_editorial"}
    return {"relevante": False, "motivo": "FORA_DO_TEMA"}


def filtrar(envelope, catalog=None, apenas_relevantes=True):
    """Anota relevância sem descartar a proveniência do feed."""
    if not isinstance(envelope, dict) or not isinstance(envelope.get("termos"), list):
        raise ValueError("ENVELOPE_INVALIDO")
    anotados, mantidos = [], []
    for item in envelope["termos"]:
        if not isinstance(item, dict) or not isinstance(item.get("termo"), str):
            continue
        anotado = dict(item, relevancia=relevancia(item["termo"], catalog))
        anotados.append(anotado)
        if anotado["relevancia"]["relevante"]:
            mantidos.append(anotado)
    resultado = dict(envelope)
    resultado["termos"] = mantidos if apenas_relevantes else anotados
    resultado["total_recebidos"] = len(anotados)
    resultado["total_relevantes"] = len(mantidos)
    resultado["filtro"] = "apenas_relevantes" if apenas_relevantes else "todos"
    resultado["publication_authorized"] = False
    return resultado
