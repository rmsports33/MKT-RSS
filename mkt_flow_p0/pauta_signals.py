"""Ponte entre sinais de demanda e pautas. Nunca aprova publicação.

Quatro tipos nunca se misturam: sugestão observada (autocomplete), interesse
relativo (Trends), audiência própria (Search Console do site) e volume estimado
de mercado (provedor pago). Cada registro guarda fonte, consulta, país, janela,
data de coleta, valor bruto, unidade, método, hash, validade e revisão.
"""
import hashlib
import json
import os
import re
import unicodedata
from datetime import date, datetime, timedelta, timezone

from mkt_flow_p0.opportunities import instant, source_url

SCHEMA = "conexo-pauta-signal/1"
SCHEMA_VINCULO = "conexo-pauta-signal-link/1"
MAX_BYTES = 64 * 1024

TIPOS = ("sugestao_observada", "interesse_relativo", "audiencia_propria",
         "volume_estimado")
UNIDADES = {
    "sugestao_observada": ("sugestao",),
    "interesse_relativo": ("indice_0_100",),
    "audiencia_propria": ("impressoes", "cliques"),
    "volume_estimado": ("buscas_mes",),
}
PESO_DECISAO = {
    "sugestao_observada": "informativo_titulo_texto",
    "interesse_relativo": "comparativo_entre_produtos",
    "audiencia_propria": "prioritario_do_proprio_site",
    "volume_estimado": "estimativa_separada",
}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False)


def normalizar_termo(texto):
    valor = unicodedata.normalize("NFKD", str(texto or "").strip().casefold())
    return "".join(c for c in valor if not unicodedata.combining(c))


def _janela(valor):
    if not isinstance(valor, dict) or set(valor) != {"inicio", "fim"}:
        raise ValueError("JANELA_INVALIDA")
    try:
        inicio = date.fromisoformat(str(valor["inicio"])[:10])
        fim = date.fromisoformat(str(valor["fim"])[:10])
    except ValueError:
        raise ValueError("JANELA_INVALIDA") from None
    if inicio > fim:
        raise ValueError("JANELA_INVERTIDA")
    return {"inicio": inicio.isoformat(), "fim": fim.isoformat()}


def montar_sinal(tipo, *, fonte, consulta, janela, coletado_em, valor_bruto,
                 unidade=None, metodo="", validade_dias=7, pais="BR", revisao=None):
    if tipo not in TIPOS:
        raise ValueError("TIPO_INVALIDO")
    fonte = str(fonte or "").strip()
    if not fonte or len(fonte) > 80:
        raise ValueError("FONTE_OBRIGATORIA")
    consulta = str(consulta or "").strip()
    if not 1 <= len(consulta) <= 200:
        raise ValueError("CONSULTA_INVALIDA")
    recorte = _janela(janela)
    coletado = instant(coletado_em)
    if coletado > datetime.now(timezone.utc) + timedelta(hours=1):
        raise ValueError("COLETA_NO_FUTURO")
    unidade = unidade or UNIDADES[tipo][0]
    if unidade not in UNIDADES[tipo]:
        raise ValueError("UNIDADE_INCOMPATIVEL: %s nao mede %s" % (unidade, tipo))
    if not isinstance(validade_dias, int) or not 1 <= validade_dias <= 90:
        raise ValueError("VALIDADE_INVALIDA")
    if not isinstance(pais, str) or not re.fullmatch(r"[A-Z]{2}", pais):
        raise ValueError("PAIS_INVALIDO")
    metodo = str(metodo or "").strip()
    if tipo == "volume_estimado" and not metodo:
        raise ValueError("METODO_OBRIGATORIO_PARA_ESTIMATIVA")
    if len(canonical(valor_bruto).encode()) > 32 * 1024:
        raise ValueError("VALOR_BRUTO_MUITO_GRANDE")
    if revisao is not None:
        if (not isinstance(revisao, dict) or set(revisao) != {"reviewer", "reason", "reviewed_at"}
                or any(not isinstance(revisao[k], str) or not revisao[k].strip()
                       for k in ("reviewer", "reason"))
                or len(revisao["reviewer"]) > 128 or len(revisao["reason"]) > 1000
                or not coletado <= instant(revisao["reviewed_at"]) <= datetime.now(timezone.utc)):
            raise ValueError("REVISAO_INVALIDA")
        revisao = dict(revisao, status="DECLARADA_NAO_AUTENTICADA")
    else:
        revisao = {"status": "PENDENTE"}
    payload = {
        "schema": SCHEMA,
        "tipo": tipo,
        "fonte": fonte,
        "consulta": consulta,
        "pais": pais,
        "janela": recorte,
        "coletado_em": coletado.isoformat(),
        "valor_bruto": valor_bruto,
        "unidade": unidade,
        "metodo": metodo,
        "validade_dias": validade_dias,
        "expira_em": (coletado + timedelta(days=validade_dias)).isoformat(),
        "estimativa": tipo == "volume_estimado",
        "peso_decisao": PESO_DECISAO[tipo],
        "revisao": revisao,
        "publication_authorized": False,
    }
    bundle = {"sha256": hashlib.sha256(canonical(payload).encode()).hexdigest(),
              "payload": payload}
    if len(canonical(bundle).encode()) > MAX_BYTES:
        raise ValueError("SINAL_MUITO_GRANDE")
    return bundle


def verificar(bundle):
    if not isinstance(bundle, dict) or set(bundle) != {"sha256", "payload"}:
        raise ValueError("SINAL_INVALIDO")
    if len(canonical(bundle).encode()) > MAX_BYTES:
        raise ValueError("SINAL_MUITO_GRANDE")
    payload = bundle["payload"]
    if hashlib.sha256(canonical(payload).encode()).hexdigest() != bundle["sha256"]:
        raise ValueError("SINAL_DIGEST_MISMATCH")
    if not isinstance(payload, dict) or payload.get("schema") != SCHEMA:
        raise ValueError("SINAL_SCHEMA_INVALIDO")
    if payload.get("tipo") not in TIPOS:
        raise ValueError("TIPO_INVALIDO")
    if payload.get("publication_authorized") is not False:
        raise ValueError("SINAL_NAO_PODE_AUTORIZAR_PUBLICACAO")
    return payload


def expirado(bundle, now=None):
    payload = verificar(bundle)
    return instant(payload["expira_em"]) <= instant(
        now or datetime.now(timezone.utc))


def salvar(bundle, caminho):
    verificar(bundle)
    dados = canonical(bundle).encode()
    with os.fdopen(os.open(caminho, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
                   "wb") as stream:
        stream.write(dados)
    return {"sha256": bundle["sha256"], "bytes": len(dados)}


def carregar(caminho):
    with open(caminho, "rb") as stream:
        dados = stream.read(MAX_BYTES + 1)
    if len(dados) > MAX_BYTES:
        raise ValueError("SINAL_MUITO_GRANDE")
    bundle = json.loads(dados)
    verificar(bundle)
    return bundle


def de_consistencia(consistencia, *, fonte, janela, metodo="api_search_console",
                    coletado_em=None, validade_dias=7):
    """Converte o parecer de consistência do Search Console em sinal auditável."""
    if not isinstance(consistencia, dict):
        raise ValueError("CONSISTENCIA_INVALIDA")
    consulta = consistencia.get("consulta")
    valor = {"pontuacao_consistencia": consistencia.get("pontuacao_consistencia"),
             "status": consistencia.get("status"),
             "motivo": consistencia.get("motivo"),
             "dias_presentes": consistencia.get("dias_presentes")}
    return montar_sinal(
        "audiencia_propria", fonte=fonte, consulta=consulta, janela=janela,
        coletado_em=coletado_em or consistencia.get("avaliado_em"),
        valor_bruto=valor, unidade="impressoes", metodo=metodo,
        validade_dias=validade_dias)


def vincular_pauta(bundle, *, pauta_id, pauta_url, consulta_pauta,
                   pontuacao=None, now=None):
    """Liga o sinal a uma pauta; divergência de termo bloqueia.

    Devolve um candidato compatível com ``pauta_promotion.propor``, que continua
    exigindo ``confirm``, revisor e justificativa humanos.
    """
    payload = verificar(bundle)
    if expirado(bundle, now=now):
        raise ValueError("SINAL_EXPIRADO")
    if not isinstance(pauta_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", pauta_id):
        raise ValueError("PAUTA_ID_INVALIDO")
    if not source_url(pauta_url):
        raise ValueError("PAUTA_URL_INVALIDA")
    consulta_pauta = str(consulta_pauta or "").strip()
    if not 1 <= len(consulta_pauta) <= 200:
        raise ValueError("CONSULTA_DA_PAUTA_INVALIDA")
    alvo = normalizar_termo(consulta_pauta)
    medida = normalizar_termo(payload["consulta"])
    if alvo == medida:
        correspondencia = "EXATA"
    elif alvo and medida and (alvo in medida or medida in alvo):
        correspondencia = "PARCIAL"
    else:
        raise ValueError("TERMO_DIVERGENTE_DA_PAUTA")
    if pontuacao is None and isinstance(payload["valor_bruto"], dict):
        bruto = payload["valor_bruto"]
        pontuacao = bruto.get("pontuacao_consistencia", bruto.get("score"))
    if pontuacao is not None:
        if (type(pontuacao) not in (int, float) or isinstance(pontuacao, bool)
                or not 0 <= pontuacao <= 100):
            raise ValueError("PONTUACAO_INVALIDA")
        pontuacao = round(float(pontuacao), 1)
    candidato = {
        "titulo": consulta_pauta,
        "url": pauta_url,
        "evidence_sha256": bundle["sha256"],
        "fonte_sinal": "search_console:" + payload["tipo"],
        "requer_revisao_humana": True,
        "publication_authorized": False,
    }
    if pontuacao is not None:
        candidato["consistencia"] = {
            "pontuacao_consistencia": pontuacao,
            "status": (payload["valor_bruto"].get("status")
                       if isinstance(payload["valor_bruto"], dict) else None),
            "source": "search_console",
        }
    return {
        "schema": SCHEMA_VINCULO,
        "pauta_id": pauta_id,
        "pauta_url": pauta_url,
        "consulta_pauta": consulta_pauta,
        "correspondencia": correspondencia,
        "revisao_humana_obrigatoria": True,
        "sinal": {"tipo": payload["tipo"], "fonte": payload["fonte"],
                  "consulta": payload["consulta"], "sha256": bundle["sha256"],
                  "expira_em": payload["expira_em"],
                  "estimativa": payload["estimativa"]},
        "volume_estimado": (payload["valor_bruto"]
                            if payload["tipo"] == "volume_estimado" else None),
        "candidato": candidato,
        "publication_authorized": False,
    }
