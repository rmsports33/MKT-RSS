"""Ponte revisada entre evidência de pesquisa e a fila de pautas.

Não promove nada sozinha: sem ``confirm=True`` e sem revisor/justificativa
humanos retorna ``AGUARDA_CONFIRMACAO_HUMANA``. A pauta entra como
``DESCOBERTA`` (nunca publicada) e guarda o digest da evidência no motivo.
"""
import json
import re
from pathlib import Path

SCHEMA = "conexo-pauta-promotion/1"


def _erros(candidato):
    erros = []
    if not isinstance(candidato, dict):
        return ["CANDIDATO_INVALIDO"]
    titulo = candidato.get("titulo")
    if not isinstance(titulo, str) or not titulo.strip():
        erros.append("TITULO_OBRIGATORIO")
    url = candidato.get("url")
    if not isinstance(url, str) or not re.fullmatch(r"https://[^\s]+", url.strip()):
        erros.append("URL_HTTPS_OBRIGATORIA")
    digest = candidato.get("evidence_sha256")
    if digest is not None and (not isinstance(digest, str)
                               or not re.fullmatch(r"[0-9a-f]{64}", digest)):
        erros.append("DIGEST_DE_EVIDENCIA_INVALIDO")
    return erros


def _motivo(candidato, revisor, justificativa):
    partes = ["pesquisa"]
    if candidato.get("evidence_sha256"):
        partes.append("evidencia_sha256=" + candidato["evidence_sha256"])
    if candidato.get("fonte_sinal"):
        partes.append("sinal=" + str(candidato["fonte_sinal"])[:40])
    partes.append("revisor=" + revisor.strip()[:60])
    partes.append(justificativa.strip()[:200])
    return "; ".join(partes)[:500]


def propor(candidato, *, confirm=False, reviewer="", reason="", db_path=None,
           registrar=None):
    """Propõe uma pauta; só grava na fila com confirmação e revisão explícitas."""
    erros = _erros(candidato)
    if erros:
        raise ValueError("CANDIDATO_INVALIDO: " + ",".join(erros))
    pendencias = []
    if not confirm:
        pendencias.append("CONFIRMACAO_EXPLICITA")
    if not isinstance(reviewer, str) or not reviewer.strip():
        pendencias.append("REVISOR_HUMANO")
    if not isinstance(reason, str) or len(reason.strip()) < 10:
        pendencias.append("JUSTIFICATIVA_MINIMA_10_CHARS")
    base = {"schema": SCHEMA, "candidato": {
                "titulo": candidato["titulo"].strip()[:300],
                "url": candidato["url"].strip(),
                "evidence_sha256": candidato.get("evidence_sha256")},
            "publication_authorized": False}
    if pendencias:
        return dict(base, status="AGUARDA_CONFIRMACAO_HUMANA",
                    pendencias=pendencias,
                    proxima_acao="Repetir com --confirm --reviewer NOME --reason '...'")
    if registrar is None:
        from mkt_flow_p0.fila_pautas import registrar as registrar_padrao
        registrar = registrar_padrao
    item = {
        "link": candidato["url"].strip(),
        "titulo": candidato["titulo"].strip(),
        "fonte": candidato.get("fonte") or "pesquisa",
        "published": candidato.get("published") or "",
        "resumo": (candidato.get("resumo") or "")[:500],
        "motivo": _motivo(candidato, reviewer, reason),
    }
    resultado = registrar(item, db_path=db_path)
    return dict(base, status=("REGISTRADA_NA_FILA" if resultado.get("novo")
                              else "JA_EXISTENTE_NA_FILA"),
                id=resultado.get("id"), novo=resultado.get("novo"),
                motivo_registro=resultado.get("motivo"),
                estado=resultado.get("estado", "DESCOBERTA"),
                queue_changed=bool(resultado.get("novo")))


def propor_de_arquivo(caminho, **kwargs):
    dados = json.loads(Path(caminho).read_text(encoding="utf-8-sig"))
    if isinstance(dados, dict) and "candidato" in dados:
        dados = dados["candidato"]
    return propor(dados, **kwargs)
