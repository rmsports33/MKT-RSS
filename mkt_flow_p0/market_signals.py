"""Sugestões públicas de busca como proxy de mercado. Nunca mede volume.

Cada provedor é um autocomplete público, consultado UMA vez por termo, sem
retry e sem laço. Falha vira ``INDISPONIVEL``; ausência de sugestão não vira
demanda zero. O resultado nunca autoriza pauta nem publicação sozinho.
"""
import json
from datetime import datetime, timezone
from urllib.parse import quote

PROVEDORES = {
    "bing": "https://api.bing.com/osjson.aspx?query={q}",
    "duckduckgo": "https://duckduckgo.com/ac/?q={q}&type=list",
    "youtube": ("https://suggestqueries.google.com/complete/search"
                "?client=firefox&ds=yt&hl=pt-BR&gl=BR&q={q}"),
}
MAX_SUGESTOES = 20
TIMEOUT = 8
AGENTE = "Mozilla/5.0 (compatible; ConexoResearch/1.0)"


def _fetcher_padrao(url, timeout=TIMEOUT):
    import requests
    resposta = requests.get(url, timeout=timeout, headers={"User-Agent": AGENTE})
    resposta.raise_for_status()
    return resposta.json()


def _sugestoes(dados):
    """Aceita ``[termo, [sug...]]`` e ``[[termo, score], ...]``; ignora o resto."""
    if isinstance(dados, list) and dados and isinstance(dados[0], list):
        itens = dados
    elif isinstance(dados, list) and len(dados) >= 2:
        itens = dados[1] if isinstance(dados[1], list) else []
    else:
        return []
    saida = []
    for item in itens:
        if isinstance(item, str):
            saida.append(item)
        elif isinstance(item, dict) and isinstance(item.get("phrase"), str):
            saida.append(item["phrase"])
    return saida


def consultar(termo, *, provedor="bing", fetcher=None, timeout=TIMEOUT):
    termo = str(termo or "").strip()
    if not 1 <= len(termo) <= 200:
        raise ValueError("TERMO_INVALIDO")
    if provedor not in PROVEDORES:
        raise ValueError("PROVEDOR_DESCONHECIDO")
    base = {
        "source": "autocomplete_" + provedor,
        "termo": termo,
        "geo": "BR",
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "proxy_de_mercado": True,
        "volume_absoluto": None,
        "search_volume": None,
        "unidade": "sugestao",
    }
    try:
        dados = (fetcher or _fetcher_padrao)(
            PROVEDORES[provedor].format(q=quote(termo)), timeout=timeout)
    except Exception as erro:
        return dict(base, status="INDISPONIVEL", error_type=type(erro).__name__)
    sugestoes = list(dict.fromkeys(
        s.strip() for s in _sugestoes(dados) if s.strip()))[:MAX_SUGESTOES]
    if not sugestoes:
        return dict(base, status="SEM_SUGESTOES", sugestoes=[])
    return dict(base, status="SUGESTOES_OBSERVADAS", sugestoes=sugestoes)


def consultar_varios(termo, *, provedores=None, fetcher=None):
    provedores = tuple(provedores or PROVEDORES)
    return [consultar(termo, provedor=provedor, fetcher=fetcher)
            for provedor in provedores]


def resumo(resultados):
    """Consolida sem somar fontes diferentes em um número único falso."""
    sugestoes = []
    for resultado in resultados:
        sugestoes.extend(resultado.get("sugestoes") or [])
    return {
        "schema": "conexo-market-signals/1",
        "provedores": [{"source": r["source"], "status": r["status"]}
                       for r in resultados],
        "sugestoes_unicas": list(dict.fromkeys(sugestoes))[:MAX_SUGESTOES],
        "proxy_de_mercado": True,
        "volume_absoluto": None,
        "search_volume": None,
        "publication_authorized": False,
        "human_review_required": True,
    }
