"""Pesquisa de palavras-chave gratuita via Autocomplete do Google.

Sem API key, sem custo. Prove dois níveis distintos:

- ``pesquisar_keywords``: uma consulta exata, envelope de proveniência.
- ``expandir_consultas``: expansão por modificadores de compra e de pergunta,
  cada keyword rastreada até a semente que a revelou.

Autocomplete é SUGESTÃO OBSERVADA, nunca volume de busca. O envelope sempre
carrega ``search_volume=None`` e ``seven_day_demand_verified=False``; medir
demanda exige Trends/Search Console e o contrato de ``opportunities``.
"""
import hashlib
import json
import logging
import os
import re
import time
import unicodedata
from pathlib import Path
from urllib.parse import quote_plus

import requests

logger = logging.getLogger("keyword_research")

_AUTOCOMPLETE_URL = "https://suggestqueries.google.com/complete/search?client=firefox&hl=pt-BR&gl=BR&q={q}"
_CACHE = {}
TTL_SEGUNDOS = 3600
HEADERS = {"User-Agent": "Mozilla/5.0 (MKT-Flow-P0 keywords)"}

# Cache em memória por processo + cache em disco opcional entre execuções.
_CACHE_DIR_ENV = "CONEXO_KEYWORD_CACHE_DIR"
_CACHE_TTL_ARQUIVO = 24 * 3600

MODIFICADORES_SUFIXO = (
    "vale a pena", "preço", "review", "melhor", "funciona", "é bom",
    "problema", "atualização", "como usar", "comparativo",
)
MODIFICADORES_PREFIXO = ("como", "qual", "melhor")
MODIFICADORES_COMPARACAO = ("vs", "ou")

_FALLBACK_SEEDS = ("{nome}", "{nome} vale a pena", "{nome} preço", "{nome} review")


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", str(texto or "").casefold())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", texto).strip()


def _cache_dir():
    raw = os.getenv(_CACHE_DIR_ENV, "").strip()
    if raw:
        return Path(raw)
    return Path(__file__).resolve().parents[1] / "output" / "keyword_cache"


def _arquivo_cache(termo):
    return _cache_dir() / (hashlib.sha256(termo.encode("utf-8")).hexdigest()[:24] + ".json")


def _ler_cache_disco(termo, agora):
    try:
        caminho = _arquivo_cache(termo)
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        if dados.get("termo") != termo or agora - float(dados["ts"]) >= _CACHE_TTL_ARQUIVO:
            return None
        sugestoes = dados.get("dados")
        if not isinstance(sugestoes, list):
            return None
        return [str(s) for s in sugestoes]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _gravar_cache_disco(termo, sugestoes, agora):
    try:
        caminho = _arquivo_cache(termo)
        caminho.parent.mkdir(parents=True, exist_ok=True)
        temporario = caminho.with_suffix(".tmp")
        temporario.write_text(json.dumps(
            {"termo": termo, "ts": agora, "dados": list(sugestoes)},
            ensure_ascii=False), encoding="utf-8")
        os.replace(str(temporario), str(caminho))
    except OSError:
        # Cache é ganho de produtividade, nunca requisito de funcionamento.
        return


def _autocomplete(termo, timeout=8):
    agora = time.time()
    entrada = _CACHE.get(termo)
    if entrada and (agora - entrada["ts"] < TTL_SEGUNDOS):
        return list(entrada["dados"])
    sugestoes = _ler_cache_disco(termo, agora)
    if sugestoes is not None:
        _CACHE[termo] = {"ts": agora, "dados": sugestoes}
        return list(sugestoes)
    try:
        resposta = requests.get(_AUTOCOMPLETE_URL.format(q=quote_plus(termo)),
                                timeout=timeout, headers=HEADERS)
        resposta.raise_for_status()
        dados = resposta.json()
        sugestoes = [str(s).strip() for s in (dados[1] if len(dados) > 1 else []) if str(s).strip()]
        _CACHE[termo] = {"ts": agora, "dados": sugestoes}
        _gravar_cache_disco(termo, sugestoes, agora)
        return sugestoes
    except requests.Timeout:
        logger.warning("keyword autocomplete timeout")
        return []
    except Exception as erro:
        logger.warning("keyword autocomplete falhou: %s", erro)
        return []


def classificar_intencao(consulta):
    """Classifica intenção lexical; não mede demanda nem competição."""
    texto = " " + _normalizar(consulta) + " "
    if any(m in texto for m in (" vs ", " ou ", " comparar ", " diferenca ")):
        return "comparacao"
    if any(m in texto for m in (" preco ", " comprar ", " barato ", " promocao ",
                                " onde comprar ", " desconto ", " cupom ")):
        return "compra"
    if any(m in texto for m in (" vale a pena ", " review ", " e bom ", " funciona ",
                                " opiniao ", " nota ")):
        return "avaliacao"
    if any(m in texto for m in (" problema ", " erro ", " nao funciona ",
                                " atualizacao ", " suporte ", " defeito ")):
        return "suporte"
    if texto.strip().startswith(("como ", "qual ", "o que ", "tutorial ")):
        return "como_fazer"
    return "descoberta"


def _sementes(nome, categoria=""):
    sufixos = [f"{nome} {m}" for m in MODIFICADORES_SUFIXO]
    prefixos = [f"{m} {nome}" for m in MODIFICADORES_PREFIXO]
    comparacoes = [f"{nome} {m}" for m in MODIFICADORES_COMPARACAO]
    lista = [nome] + sufixos + prefixos + comparacoes
    if categoria:
        lista.append(f"{nome} {categoria}")
    vistas, saida = set(), []
    for semente in lista:
        chave = _normalizar(semente)
        if chave and chave not in vistas:
            vistas.add(chave)
            saida.append(semente)
    return saida


def expandir_consultas(nome_produto, limit=20, categoria="", fetcher=None, max_sementes=12):
    """Expande uma semente em sugestões observadas, com rastreabilidade por semente.

    Não inventa termos: se o provedor não responder, ``keywords`` fica vazio e
    ``status`` é ``SEM_DADOS``. As sementes sintéticas nunca entram no resultado.
    """
    nome = (nome_produto or "").strip()
    if not 1 <= int(limit) <= 50:
        raise ValueError("limite de keywords deve ser 1..50")
    if not 1 <= int(max_sementes) <= 24:
        raise ValueError("limite de sementes deve ser 1..24")
    consultar = fetcher or _autocomplete
    sementes = _sementes(nome, categoria) if nome else []
    usadas, vistas, observadas, origem = [], {}, [], {}
    for semente in sementes[:int(max_sementes)]:
        if len(observadas) >= int(limit):
            break
        usadas.append(semente)
        try:
            sugestoes = consultar(semente) or []
        except Exception as erro:  # provedor nunca derruba o chamador
            logger.warning("expansao de keywords falhou em %r: %s", semente, erro)
            sugestoes = []
        for sugestao in sugestoes:
            texto = str(sugestao).strip()
            chave = _normalizar(texto)
            if not chave or chave in vistas or chave == _normalizar(nome):
                continue
            vistas[chave] = True
            observadas.append(texto)
            origem[texto] = semente
            if len(observadas) >= int(limit):
                break
    return {
        "source": "google_autocomplete",
        "geo": "BR",
        "language": "pt-BR",
        "status": "SUGESTOES_OBSERVADAS" if observadas else "SEM_DADOS",
        "observed_at": time.time(),
        "keywords": observadas,
        "intencoes": {k: classificar_intencao(k) for k in observadas},
        "origem_por_keyword": origem,
        "sementes_consultadas": usadas,
        "sementes_planejadas": len(sementes),
        "search_volume": None,
        "seven_day_demand_verified": False,
        "fallback_sintetico": False,
    }


def sugerir_keywords_review(nome_produto, limit=8, categoria="", usar_fallback=False, fetcher=None):
    """Sugere keywords reais de review a partir do autocomplete expandido.

    ``usar_fallback`` existe apenas para consumidores legados que preferem
    sementes a uma lista vazia. Em qualquer seleção editorial o padrão (False)
    é obrigatório: semente sintética não é sugestão observada.
    """
    nome = (nome_produto or "").strip()
    if not nome:
        return []
    envelope = expandir_consultas(nome, limit=limit, categoria=categoria,
                                  fetcher=fetcher, max_sementes=6)
    if envelope["keywords"]:
        return envelope["keywords"][:int(limit)]
    if usar_fallback:
        return [s.format(nome=nome) for s in _FALLBACK_SEEDS][:int(limit)]
    return []


def package_record(keywords, consultado_em=None, origem="google_autocomplete"):
    """Registro honesto para o campo ``keyword_research`` do pacote canônico.

    ``SUGESTOES_OBSERVADAS`` não é ``PASS``: sem medição de 7 dias a pauta não
    fica completa e o estágio permanece ``research``.
    """
    lista = [str(k).strip() for k in (keywords or []) if str(k).strip()]
    return {
        "status": "SUGESTOES_OBSERVADAS" if lista else "SEM_DADOS",
        "decision": ("enriquecimento de prompt; sugestao nao comprova demanda"
                     if lista else "autocomplete indisponivel ou sem sugestoes"),
        "evidence": "google_autocomplete pt-BR/BR: " + "; ".join(lista[:8]) if lista else "",
        "origin": origem,
        "geo": "BR",
        "checked_at": consultado_em or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "volume": None,
    }


def limpar_cache():
    _CACHE.clear()


def pesquisar_keywords(nome_produto, limit=8):
    """Proveniência explícita; sugestões não comprovam procura nos últimos 7d.

    Mantém o contrato legado da lista para SEO. Consumidores de seleção devem
    usar este envelope e nunca tratar sementes sintéticas como buscas observadas.
    """
    nome = (nome_produto or "").strip()
    if not 1 <= limit <= 20:
        raise ValueError("limite de keywords deve ser 1..20")
    values = list(dict.fromkeys(_autocomplete(nome)))[:limit] if nome else []
    return {"source": "google_autocomplete", "geo": "BR", "language": "pt-BR",
            "status": "SUGESTOES_OBSERVADAS" if values else "SEM_DADOS",
            "observed_at": time.time(), "keywords": values,
            "search_volume": None, "seven_day_demand_verified": False}
