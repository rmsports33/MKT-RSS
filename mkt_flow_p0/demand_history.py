"""Histórico privado e imutável de sinais de pesquisa.

Cada registro é um arquivo JSON exclusivo (0600) com hash SHA-256 do payload.
O histórico permite comparar duas medições do MESMO termo sem transformar
índice relativo em volume. Nada aqui aprova pauta ou publica conteúdo.
"""
import hashlib
import json
import os
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from mkt_flow_p0.opportunities import instant

SCHEMA = "conexo-demand-history/1"
FONTES = frozenset(("trends", "autocomplete", "search_console"))
MAX_BYTES = 512 * 1024
LIMIAR_ESTAVEL = 0.10  # 10% de variação no índice médio


def _canonical(valor):
    return json.dumps(valor, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False)


def _slug(texto):
    valor = unicodedata.normalize("NFKD", str(texto or "").casefold())
    valor = "".join(c for c in valor if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", valor).strip("-")[:60] or "termo"


def _root(root=None):
    if root is not None:
        return Path(root)
    return Path(__file__).resolve().parents[1] / "output" / "demand_history"


def _validar(registro):
    if not isinstance(registro, dict) or registro.get("schema") != SCHEMA:
        raise ValueError("INVALID_HISTORY_SCHEMA")
    if registro.get("source") not in FONTES:
        raise ValueError("INVALID_HISTORY_SOURCE")
    for campo in ("query", "geo", "observed_at"):
        if not isinstance(registro.get(campo), str) or not registro[campo].strip():
            raise ValueError("INVALID_HISTORY_FIELD: " + campo)
    if registro["geo"] != "BR":
        raise ValueError("INVALID_HISTORY_GEO")
    payload = registro.get("payload")
    if not isinstance(payload, dict):
        raise ValueError("INVALID_HISTORY_PAYLOAD")
    digest = hashlib.sha256(_canonical(payload).encode()).hexdigest()
    if registro.get("sha256") != digest:
        raise ValueError("HISTORY_DIGEST_MISMATCH")
    if len(_canonical(registro).encode()) > MAX_BYTES:
        raise ValueError("HISTORY_TOO_LARGE")
    return registro


def registrar(source, query, payload, *, observed_at=None, geo="BR", root=None):
    """Grava um snapshot imutável. Repetir o mesmo payload é idempotente."""
    if source not in FONTES:
        raise ValueError("INVALID_HISTORY_SOURCE")
    if not isinstance(query, str) or not query.strip():
        raise ValueError("INVALID_HISTORY_QUERY")
    if not isinstance(payload, dict):
        raise ValueError("INVALID_HISTORY_PAYLOAD")
    momento = instant(observed_at or datetime.now(timezone.utc)).isoformat()
    digest = hashlib.sha256(_canonical(payload).encode()).hexdigest()
    registro = {"schema": SCHEMA, "source": source, "query": query.strip()[:200],
                "geo": geo, "observed_at": momento, "sha256": digest,
                "payload": payload}
    _validar(registro)
    base = _root(root)
    base.mkdir(parents=True, exist_ok=True)
    compacto = re.sub(r"[^0-9]", "", momento)[:14]
    caminho = base / ("%s-%s-%s-%s.json" % (source, _slug(query), compacto, digest[:12]))
    dados = _canonical(registro).encode()
    try:
        fd = os.open(str(caminho), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return {"salvo": False, "path": str(caminho), "sha256": digest,
                "motivo": "SNAPSHOT_IDENTICO_JA_EXISTE"}
    with os.fdopen(fd, "wb") as stream:
        stream.write(dados)
    return {"salvo": True, "path": str(caminho), "sha256": digest}


def carregar(root=None):
    base = _root(root)
    if not base.exists():
        return []
    registros = []
    for caminho in sorted(base.glob("*.json")):
        try:
            if caminho.stat().st_size > MAX_BYTES:
                continue
            registro = _validar(json.loads(caminho.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError, KeyError):
            continue
        registro["_path"] = str(caminho)
        registros.append(registro)
    return sorted(registros, key=lambda r: (r["observed_at"], r["query"]))


def anterior(query, *, source=None, antes_de=None, root=None):
    """Último snapshot do termo anterior ao instante informado (ou ao agora)."""
    limite = instant(antes_de) if antes_de else datetime.now(timezone.utc)
    candidatos = [r for r in carregar(root)
                  if r["query"] == query and (source is None or r["source"] == source)
                  and instant(r["observed_at"]) < limite]
    return candidatos[-1] if candidatos else None


def _metrica(registro):
    """(nome, valor) da métrica comparável; nunca volume absoluto."""
    payload = registro.get("payload", {})
    for caminho, nome in ((("assessment", "mean"), "indice_relativo_medio"),
                          (("avaliacao", "mean"), "indice_relativo_medio"),
                          (("pontuacao_consistencia",), "pontuacao_de_consistencia")):
        valor = payload
        for chave in caminho:
            valor = valor.get(chave) if isinstance(valor, dict) else None
        if isinstance(valor, (int, float)) and not isinstance(valor, bool):
            return nome, float(valor)
    # Histórico antigo guardou só a série normalizada: a média dos pontos
    # observados é a mesma métrica do assessment, sem inventar valor.
    pontos = payload.get("points")
    if isinstance(pontos, list) and pontos:
        valores = [p.get("value") for p in pontos if isinstance(p, dict)]
        if valores and all(isinstance(v, (int, float)) and not isinstance(v, bool)
                           for v in valores):
            rotulo = ("indice_relativo_medio" if payload.get("source") == "trends"
                      else "impressoes_medias_do_site")
            return rotulo, round(sum(valores) / len(valores), 3)
    return None, None


def _keywords(registro):
    payload = registro.get("payload", {})
    lista = payload.get("keywords")
    if isinstance(lista, list):
        return {str(k).strip().casefold() for k in lista if str(k).strip()}
    return None


def comparar(anterior_registro, atual_registro):
    """Direção entre dois snapshots; nunca alega volume absoluto."""
    if not anterior_registro or not atual_registro:
        return {"status": "SEM_BASE", "comparavel": False,
                "motivo": "NECESSITA_DOIS_SNAPSHOTS"}
    if anterior_registro["source"] != atual_registro["source"]:
        return {"status": "NAO_COMPARAVEL", "comparavel": False,
                "motivo": "FONTES_DIFERENTES"}
    if anterior_registro["query"] != atual_registro["query"]:
        return {"status": "NAO_COMPARAVEL", "comparavel": False,
                "motivo": "CONSULTAS_DIFERENTES"}
    nome_antes, antes = _metrica(anterior_registro)
    nome_depois, depois = _metrica(atual_registro)
    if (antes is not None and depois is not None and nome_antes == nome_depois):
        base = max(abs(antes), 1e-9)
        delta = (depois - antes) / base
        status = ("SUBINDO" if delta > LIMIAR_ESTAVEL
                  else "CAINDO" if delta < -LIMIAR_ESTAVEL else "ESTAVEL")
        return {"status": status, "comparavel": True,
                "metric": nome_depois, "anterior": antes,
                "atual": depois, "delta_relativo": round(delta, 4),
                "limiar_estavel": LIMIAR_ESTAVEL, "volume_absoluto": None}
    antes_kw, depois_kw = _keywords(anterior_registro), _keywords(atual_registro)
    if antes_kw is not None and depois_kw is not None:
        novas, perdidas = depois_kw - antes_kw, antes_kw - depois_kw
        uniao = depois_kw | antes_kw
        status = ("SUBINDO" if len(novas) > len(perdidas)
                  else "CAINDO" if len(perdidas) > len(novas) else "ESTAVEL")
        return {"status": status, "comparavel": True,
                "metric": "conjunto_de_sugestoes",
                "novas": sorted(novas), "perdidas": sorted(perdidas),
                "jaccard": round(len(depois_kw & antes_kw) / len(uniao), 4) if uniao else 1.0,
                "volume_absoluto": None}
    return {"status": "NAO_COMPARAVEL", "comparavel": False,
            "motivo": "PAYLOADS_SEM_METRICA_COMUM"}


def registrar_demanda(demand, *, root=None, source=None):
    """Atalho para guardar um dict ``demand`` já normalizado."""
    if not isinstance(demand, dict):
        raise ValueError("INVALID_DEMAND")
    origem = source or demand.get("source")
    consulta = demand.get("query")
    if origem not in FONTES:
        raise ValueError("INVALID_HISTORY_SOURCE")
    if not isinstance(consulta, str) or not consulta.strip():
        raise ValueError("INVALID_HISTORY_QUERY")
    return registrar(origem, consulta, demand,
                     observed_at=demand.get("observed_at"), root=root)
