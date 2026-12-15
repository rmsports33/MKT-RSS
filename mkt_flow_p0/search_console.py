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
SCHEMA_CONSISTENCIA = "conexo-search-console-consistency/1"
SCHEMA_OBSERVACAO = "conexo-search-console-observacao/1"
MAX_LINHAS = 200000
FONTE_URL = "https://search.google.com/search-console"
MIN_DIAS_CONSISTENCIA = 3
LIMIAR_PICO = 0.60
LIMIAR_MODERADO = 55
LIMIAR_FORTE = 75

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
    chaves = bruta.get("keys")
    if isinstance(chaves, list) and len(chaves) == 2:
        try:
            _data(chaves[1])
        except ValueError:
            pass
        else:
            # Formato nativo da API: dimensions=["query","date"].
            bruta = {"query": chaves[0], "date": chaves[1],
                     "impressions": bruta.get("impressions", 0),
                     "clicks": bruta.get("clicks", 0)}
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


def normalizar_linhas(brutas):
    """Normaliza linhas brutas (export ou API) no formato interno estrito."""
    if len(brutas) > MAX_LINHAS:
        raise ValueError("EXPORTACAO_ACIMA_DO_LIMITE")
    return [_normalizar_linha(linha) for linha in brutas]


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
    return normalizar_linhas(brutas)


def agregar_por_consulta(linhas):
    """Agrupa por consulta normalizada; preserva o rótulo original do export."""
    agregado = {}
    for linha in linhas:
        chave = _chave(linha["consulta"])
        atual = agregado.setdefault(chave, {
            "consulta": linha["consulta"], "impressoes": 0.0, "cliques": 0.0, "dias": {}})
        atual["impressoes"] += linha["impressoes"]
        atual["cliques"] += linha["cliques"]
        atual["dias"][linha["data"]] = atual["dias"].get(linha["data"], 0.0) + linha["impressoes"]
    return agregado


def serie_demanda(linhas, consulta, now=None):
    """Monta demanda de 7 dias exatos ou recusa com motivo explícito."""
    agora = instant(now or datetime.now(timezone.utc))
    agregado = agregar_por_consulta(linhas).get(_chave(consulta))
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
    return resumo_linhas(carregar_export(caminho), limit=limit, now=now)


def resumo_linhas(linhas, limit=10, now=None):
    """Resumo a partir de linhas já normalizadas (export ou API OAuth)."""
    agregado = agregar_por_consulta(linhas)
    consultas = []
    for _chave_consulta, dados in sorted(
            agregado.items(), key=lambda par: par[1]["impressoes"],
            reverse=True)[:max(1, min(int(limit), 100))]:
        consulta = dados["consulta"]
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


def resumo_periodo(linhas, limit=10, now=None, janela=None):
    """Observação complementar multi-dia; NUNCA substitui a série estrita de 7.

    Mostra totais por consulta dentro do recorte pedido e diz explicitamente se
    a demanda de 7 dias foi verificada. Serve para ler 28 dias de um site
    pequeno sem afrouxar ``serie_demanda``.
    """
    agora = instant(now or datetime.now(timezone.utc))
    agregado = agregar_por_consulta(linhas)
    consultas = []
    for _chave_consulta, dados in sorted(
            agregado.items(), key=lambda par: par[1]["impressoes"],
            reverse=True)[:max(1, min(int(limit), 100))]:
        dias = dados["dias"]
        ultimo = max(dias)
        inicio = ultimo - timedelta(days=(janela - 1)) if janela else min(dias)
        recorte = {d: v for d, v in dias.items() if inicio <= d <= ultimo}
        estrito = serie_demanda(linhas, dados["consulta"], now=agora)
        impressoes = sum(recorte.values())
        consultas.append({
            "consulta": dados["consulta"],
            "impressoes_no_recorte": impressoes,
            "cliques_no_recorte": dados["cliques"],
            "dias_no_recorte": len(recorte),
            "primeiro_dia": min(recorte).isoformat(),
            "ultimo_dia": max(recorte).isoformat(),
            "media_diaria": round(impressoes / len(recorte), 2),
            "demanda_7d_verificada":
                estrito.get("avaliacao", {}).get("status") == "SINAL_OBSERVADO",
        })
    return {
        "schema": SCHEMA_OBSERVACAO,
        "fonte": "google_search_console_export",
        "contrato": "observacao_complementar",
        "e_demanda_7d": False,
        "nao_substitui_serie_estrita": True,
        "janela_dias": janela,
        "linhas": len(linhas),
        "consultas": consultas,
        "mede_somente_site_proprio": True,
        "market_search_volume": None,
        "publication_authorized": False,
    }


def avaliar_consistencia(linhas, consulta, *, now=None, janela=7):
    """Pontua busca sustentada em 3..7 dias, separando consistência de pico.

    A série estrita de 7 dias consecutivos continua sendo o único caminho para
    ``SINAL_OBSERVADO`` (``serie_demanda``). Aqui, evidência parcial recebe
    status e pontuação próprios, sempre abaixo da série completa:
    cobertura (40%), sustentação acima de metade do pico (35%) e equilíbrio
    entre os dias (25%). Um único dia dominante vira ``PICO_ISOLADO``.
    """
    if not isinstance(janela, int) or not 3 <= janela <= 7:
        raise ValueError("JANELA_DEVE_SER_3_A_7")
    agora = instant(now or datetime.now(timezone.utc))
    agregado = agregar_por_consulta(linhas).get(_chave(consulta))
    base = {"schema": SCHEMA_CONSISTENCIA, "consulta": consulta,
            "fonte": "google_search_console_export", "geo": "BR",
            "mede_somente_site_proprio": True,
            "volume_absoluto": None, "search_volume": None,
            "publication_authorized": False, "janela_dias": janela,
            "avaliado_em": agora.isoformat(), "human_review_required": True}
    if not agregado:
        return dict(base, status="EVIDENCIA_INSUFICIENTE",
                    motivo="CONSULTA_AUSENTE_NA_EXPORTACAO", dias_presentes=0,
                    pontuacao_consistencia=None, elegivel_para_pesquisa=False,
                    demanda_7d_verificada=False, sinal_para_score=None)
    dias = agregado["dias"]
    ultimo = max(dias)
    inicio = ultimo - timedelta(days=janela - 1)
    recorte = {d.isoformat(): dias[d] for d in sorted(dias) if inicio <= d <= ultimo}
    presentes = len(recorte)
    total = sum(recorte.values())
    period_end = datetime(ultimo.year, ultimo.month, ultimo.day,
                          tzinfo=timezone.utc) + timedelta(days=1)
    idade_horas = round(max(0.0, (agora - period_end).total_seconds() / 3600.0), 1)
    completo = serie_demanda(linhas, consulta, now=agora)
    demanda_7d = (completo.get("avaliacao", {}).get("status") == "SINAL_OBSERVADO")
    if presentes < MIN_DIAS_CONSISTENCIA or total <= 0:
        return dict(base, status="EVIDENCIA_INSUFICIENTE",
                    motivo=("SEM_IMPRESSOES" if total <= 0 else "DIAS_INSUFICIENTES"),
                    dias_presentes=presentes, dias_no_recorte=recorte,
                    idade_horas=idade_horas, pontuacao_consistencia=None,
                    elegivel_para_pesquisa=False,
                    demanda_7d_verificada=demanda_7d, sinal_para_score=None)
    valores = list(recorte.values())
    maximo = max(valores)
    concentracao_maxima = maximo / total
    dias_fortes = sum(1 for v in valores if v >= 0.5 * maximo)
    cobertura = presentes / float(janela)
    sustentacao = dias_fortes / float(presentes)
    if presentes == 1:
        equilibrio = 0.0
    else:
        excedente = max(0.0, concentracao_maxima - 1.0 / presentes)
        equilibrio = 1.0 - excedente / (1.0 - 1.0 / presentes)
    pontuacao = round(100.0 * (0.40 * cobertura + 0.35 * sustentacao
                              + 0.25 * equilibrio), 1)
    if concentracao_maxima >= LIMIAR_PICO or dias_fortes <= 1:
        status, motivo = "PICO_ISOLADO", "CONCENTRACAO_EM_UM_DIA"
    elif idade_horas > 72:
        status, motivo = "DESATUALIZADO", "ULTIMO_DIA_ACIMA_DE_72H"
    elif pontuacao >= LIMIAR_FORTE and presentes >= 5:
        status, motivo = "CONSISTENTE_FORTE", "BUSCA_SUSTENTADA_NO_PERIODO"
    elif pontuacao >= LIMIAR_MODERADO:
        status, motivo = "CONSISTENTE_MODERADO", "BUSCA_SUSTENTADA_NO_PERIODO"
    else:
        status, motivo = "CONSISTENTE_FRACO", "POUCOS_DIAS_OU_DISTRIBUICAO_DESIGUAL"
    elegivel = status in {"CONSISTENTE_MODERADO", "CONSISTENTE_FORTE"}
    sinal = ({"status": "SINAL_PARCIAL_CONSISTENTE",
              "pontuacao_consistencia": pontuacao,
              "classificacao": status, "dias_presentes": presentes,
              "janela_dias": janela, "metric": "site_impressions",
              "source": "search_console", "query": consulta,
              "volume_absoluto": None}
             if elegivel else None)
    return dict(base, status=status, motivo=motivo, dias_presentes=presentes,
                dias_fortes=dias_fortes, dias_no_recorte=recorte,
                concentracao_maxima=round(concentracao_maxima, 4),
                idade_horas=idade_horas,
                pontuacao_consistencia=pontuacao,
                elegivel_para_pesquisa=elegivel,
                demanda_7d_verificada=demanda_7d, sinal_para_score=sinal)
