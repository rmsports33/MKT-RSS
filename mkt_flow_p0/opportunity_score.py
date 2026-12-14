"""Pontuação multi-sinal de oportunidades editoriais.

Versão explícita, pesos explícitos e cobertura explícita. Sinal ausente vale
``None`` e reduz a cobertura; nunca é substituído por número inventado.
Não mede audiência, não verifica fatos e não autoriza publicação.
"""
from datetime import datetime, timezone

from mkt_flow_p0.opportunities import instant, recent

VERSAO = "opportunity-score/2"
PESOS = {"demanda": 35, "editorial": 25, "produto": 20, "frescor": 10, "afiliado": 10}
LIMIAR_COBERTURA = 0.5


def _demanda(avaliacao):
    if not isinstance(avaliacao, dict):
        return None
    status = avaliacao.get("status")
    if status == "SINAL_OBSERVADO":
        return 1.0
    if status == "SINAL_PARCIAL_CONSISTENTE":
        # Evidência de 3..7 dias nunca alcança uma série completa de 7 dias.
        pontuacao = avaliacao.get("pontuacao_consistencia")
        if (type(pontuacao) in (int, float) and not isinstance(pontuacao, bool)
                and 0 <= pontuacao <= 100):
            return round(min(0.85, pontuacao / 100.0), 4)
        return None
    if status == "SEM_SINAL_NA_AMOSTRA":
        return 0.2
    return None


def _editorial(relatorio):
    if not isinstance(relatorio, dict):
        return None
    nota = relatorio.get("nota")
    if type(nota) is not int or not 1 <= nota <= 10:
        return None
    return (nota - 1) / 9.0


def _produto(registro):
    if not isinstance(registro, dict):
        return None
    status = registro.get("status")
    comercial = registro.get("commercial_status")
    if status in {"EXISTS", "CANDIDATE_MATCH"}:
        base = 1.0
    elif status == "REVIEW":
        base = 0.5
    elif status in {"NEW_CANDIDATE", "NO_MATCH"}:
        base = 0.3
    else:
        return None
    if comercial in {"discontinued", "residual", "unavailable"}:
        return 0.0
    if comercial == "active":
        base = min(1.0, base + 0.1)
    elif comercial is None:
        base = base * 0.9
    return round(base, 4)


def _frescor(observed_at, now):
    if not observed_at:
        return None
    try:
        if recent(observed_at, now, 24):
            return 1.0
        if recent(observed_at, now, 168):
            return 0.5
        if instant(observed_at) <= now:
            return 0.0
    except (ValueError, TypeError):
        return None
    return None


def _afiliado(valor):
    if valor is True:
        return 1.0
    if valor is False:
        return 0.0
    return None


def avaliar(*, demanda=None, editorial=None, produto=None, frescor=None,
            afiliado=None, now=None):
    """Combina somente sinais presentes e devolve o breakdown auditável."""
    agora = instant(now or datetime.now(timezone.utc))
    sinais = {
        "demanda": _demanda(demanda),
        "editorial": _editorial(editorial),
        "produto": _produto(produto),
        "frescor": _frescor(frescor, agora),
        "afiliado": _afiliado(afiliado),
    }
    presentes = {k: v for k, v in sinais.items() if v is not None}
    ausentes = sorted(k for k, v in sinais.items() if v is None)
    peso_presente = sum(PESOS[k] for k in presentes)
    score = round(100.0 * sum(PESOS[k] * v for k, v in presentes.items()) / peso_presente, 1) \
        if peso_presente else 0.0
    cobertura = round(peso_presente / float(sum(PESOS.values())), 4)
    return {
        "schema": "conexo-opportunity-score/2",
        "versao": VERSAO,
        "score": score,
        "cobertura": cobertura,
        "confiavel": cobertura >= LIMIAR_COBERTURA,
        "sinais": sinais,
        "origem_demanda": (demanda or {}).get("status") if isinstance(demanda, dict) else None,
        "pesos": dict(PESOS),
        "ausentes": ausentes,
        "breakdown": {k: {"peso": PESOS[k], "valor": v,
                          "contribuicao": round(PESOS[k] * v, 2)}
                      for k, v in presentes.items()},
        "avaliado_em": agora.isoformat(),
        "audiencia_medida": False,
        "volume_busca": None,
        "publication_authorized": False,
    }
