"""Importação gratuita de exportações do Google Search Console.

Lê CSV/JSON exportados pelo próprio Search Console (sem OAuth, sem rede) e
converte somente séries de 7 dias completos em ``demand`` aceita pelo contrato
de ``opportunities.demand_report``. Período incompleto permanece incompleto:
nunca preencher dia ausente, nunca inventar impressões.

Search Console mede apenas a exposição do PRÓPRIO site. Não é volume de mercado.
"""
import csv
import io
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from mkt_flow_p0.opportunities import demand_report, instant

SCHEMA = "conexo-search-console-import/1"
MAX_LINHAS = 200000
FONTE_URL = "https://search.google.com/search-console"

_ALIASES = {
    "consulta": ("query", "consulta", "palavra-chave", "palavra chave", "termo"),
    "data": ("date", "data", "dia"),
    "impressoes": ("impressions", "impressoes", "impressões", "exibicoes", "exibições"),
    "cliques": ("clicks", "cliques"),
}


def _chave(texto):
    import unicodedata
    valor = unicodedata.normalize("NFKD", str(texto or "").strip().casefold())
    return "".join(c for c in valor if not unicodedata.combining(c))


def _campo(linha, nome):
    for alias in _ALIASES[nome]:
        if alias in linha:
            return linha[alias]
    return None


def _data(valor):
    texto = str(valor or "").strip()
    for formato in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(texto[:10], formato).date()
        except ValueError:
            continue
    raise ValueError("DATA_INVALIDA: " + texto[:20])


def _numero(valor, campo):
    if isinstance(valor, bool):
        raise ValueError("VALOR_INVALIDO: " + campo)
    if isinstance(valor, (int, float)):
        numero = float(valor)
    else:
        texto = str(valor or "").strip()
        if "," in texto and "." in texto:
            texto = texto.replace(".", "").replace(",", ".")
        elif "," in texto:
            texto = texto.replace(",", ".")
        try:
            numero = float(texto)
        except ValueError:
            raise ValueError("VALOR_INVALIDO: " + campo) from None
    if numero < 0:
        raise ValueError("VALOR_NEGATIVO: " + campo)
    return numero


def _normalizar_linha(bruta):
    if not isinstance(bruta, dict):
        raise ValueError("LINHA_INVALIDA")
    linha = {_chave(k): v for k, v in bruta.items()}
    consulta = _campo(linha, "consulta")
    data = _campo(linha, "data")
    impressoes = _campo(linha, "impressoes")
    if consulta is None or data is None or impressoes is None:
        raise ValueError("COLUNAS_OBRIGATORIAS: query,date,impressions")
    consulta = str(consulta).strip()
    if not consulta:
        raise ValueError("CONSULTA_VAZIA")
    cliques = _campo(linha, "cliques")
    return {"consulta": consulta[:200], "data": _data(data),
            "impressoes": _numero(impressoes, "impressions"),
            "cliques": _numero(cliques, "clicks") if cliques is not None else 0.0}


def carregar_export(caminho):
    """Carrega CSV ou JSON exportado pelo Search Console, com validação estrita."""
    caminho = Path(caminho)
    if caminho.stat().st_size > 20 * 1024 * 1024:
        raise ValueError("EXPORTACAO_MAIOR_QUE_20MIB")
    texto = caminho.read_text(encoding="utf-8-sig")
    if caminho.suffix.lower() == ".json":
        dados = json.loads(texto)
        if isinstance(dados, dict):
            dados = dados.get("rows", dados.get("linhas", []))
        if not isinstance(dados, list):
            raise ValueError("JSON_EXIGE_LISTA_DE_LINHAS")
        brutas = dados
    else:
        brutas = list(csv.DictReader(io.StringIO(texto)))
    if len(brutas) > MAX_LINHAS:
        raise ValueError("EXPORTACAO_ACIMA_DO_LIMITE")
    return [_normalizar_linha(linha) for linha in brutas]


def agregar_por_consulta(linhas):
    agregado = {}
    for linha in linhas:
        atual = agregado.setdefault(linha["consulta"], {
            "impressoes": 0.0, "cliques": 0.0, "dias": {}})
        atual["impressoes"] += linha["impressoes"]
        atual["cliques"] += linha["cliques"]
        atual["dias"][linha["data"]] = atual["dias"].get(linha["data"], 0.0) + linha["impressoes"]
    return agregado


def serie_demanda(linhas, consulta, now=None):
    """Monta demanda de 7 dias exatos ou recusa com motivo explícito."""
    agora = instant(now or datetime.now(timezone.utc))
    agregado = agregar_por_consulta(linhas).get(consulta)
    if not agregado:
        return {"status": "NAO_VERIFICADA", "reason": "CONSULTA_AUSENTE_NA_EXPORTACAO"}
    dias = agregado["dias"]
    if len(dias) < 7:
        return {"status": "NAO_VERIFICADA", "reason": "PERIODO_INCOMPLETO",
                "dias_presentes": len(dias)}
    ultimo = max(dias)
    inicio = ultimo - timedelta(days=6)
    esperados = [inicio + timedelta(days=i) for i in range(7)]
    ausentes = [d.isoformat() for d in esperados if d not in dias]
    if ausentes:
        return {"status": "NAO_VERIFICADA", "reason": "PERIODO_NAO_CONSECUTIVO",
                "dias_ausentes": ausentes}
    period_start = datetime(inicio.year, inicio.month, inicio.day, tzinfo=timezone.utc)
    period_end = datetime(ultimo.year, ultimo.month, ultimo.day, tzinfo=timezone.utc) + timedelta(days=1)
    if agora - period_end > timedelta(hours=72):
        return {"status": "NAO_VERIFICADA", "reason": "PERIODO_VENCIDO",
                "period_end": period_end.isoformat()}
    pontos = [{"at": (period_start + timedelta(days=i)).isoformat(),
               "value": dias[inicio + timedelta(days=i)], "partial": False}
              for i in range(7)]
    demanda = {
        "source": "search_console", "query": consulta, "geo": "BR",
        "source_url": FONTE_URL, "period_start": period_start.isoformat(),
        "period_end": period_end.isoformat(), "observed_at": agora.isoformat(),
        "points": pontos,
    }
    return {"demanda": demanda, "avaliacao": demand_report(demanda, agora)}


def resumo(caminho, limit=10, now=None):
    """Resumo importável: exposição do site por consulta, sem volume de mercado."""
    linhas = carregar_export(caminho)
    agregado = agregar_por_consulta(linhas)
    consultas = []
    for consulta, dados in sorted(agregado.items(),
                                  key=lambda par: par[1]["impressoes"], reverse=True)[:max(1, min(int(limit), 100))]:
        serie = serie_demanda(linhas, consulta, now=now)
        consultas.append({
            "consulta": consulta,
            "impressoes": dados["impressoes"],
            "cliques": dados["cliques"],
            "dias_com_dados": len(dados["dias"]),
            "avaliacao_demanda": serie.get("avaliacao") or {
                "status": "NAO_VERIFICADA", "reason": serie.get("reason")},
        })
    return {
        "schema": SCHEMA,
        "fonte": "google_search_console_export",
        "linhas": len(linhas),
        "consultas": consultas,
        "mede_somente_site_proprio": True,
        "market_search_volume": None,
        "publication_authorized": False,
    }
