"""Segunda opiniao deterministica de gramatica/estilo (LanguageTool + Vale).

Opcional e fail-open: ferramenta ausente vira registro `unavailable`, nunca
PASS falso. Nao publica, nao aprova e nao substitui o auditor de fatos.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import urllib.parse
import urllib.request

from mkt_flow_p0.intake_text_hygiene import normalizar

LANGUAGETOOL_URL = os.getenv("LANGUAGETOOL_URL", "http://127.0.0.1:8010/v2/check")
VALE_BIN = os.getenv("VALE_BIN", "vale")


def checar_languagetool(texto: str, idioma: str = "pt-BR",
                        timeout: int = 30, url: str | None = None) -> dict:
    destino = url or LANGUAGETOOL_URL
    dados = urllib.parse.urlencode({"text": texto, "language": idioma}).encode()
    req = urllib.request.Request(
        destino, data=dados,
        headers={"Content-Type": "application/x-www-form-urlencoded",
                 "User-Agent": "MKT-RSS/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            corpo = json.load(resp)
    except Exception as exc:  # noqa: BLE001 - indisponivel nao e PASS
        return {"ferramenta": "languagetool", "status": "unavailable",
                "motivo": type(exc).__name__, "achados": []}
    achados = []
    for m in corpo.get("matches", []) if isinstance(corpo, dict) else []:
        if not isinstance(m, dict):
            continue
        regra = m.get("rule") if isinstance(m.get("rule"), dict) else {}
        achados.append({
            "regra": "LT_" + str(regra.get("id") or "?"),
            "mensagem": str(m.get("message") or "")[:300],
            "offset": m.get("offset"),
            "length": m.get("length"),
            "severidade": "WARN",
            "sugestoes": [str(r.get("value")) for r in (m.get("replacements") or [])
                          if isinstance(r, dict)][:3],
        })
    return {"ferramenta": "languagetool", "status": "ok", "achados": achados}


def checar_vale(caminho_md: str, timeout: int = 60,
                binario: str | None = None) -> dict:
    exe = shutil.which(binario or VALE_BIN)
    if not exe:
        return {"ferramenta": "vale", "status": "unavailable",
                "motivo": "binario ausente", "achados": []}
    try:
        proc = subprocess.run([exe, "--output=JSON", str(caminho_md)],
                              capture_output=True, text=True,
                              timeout=timeout, encoding="utf-8",
                              errors="replace")
    except Exception as exc:  # noqa: BLE001
        return {"ferramenta": "vale", "status": "unavailable",
                "motivo": type(exc).__name__, "achados": []}
    if proc.returncode not in (0, 1):
        return {"ferramenta": "vale", "status": "unavailable",
                "motivo": (proc.stderr or "erro")[-200:], "achados": []}
    try:
        dados = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError:
        return {"ferramenta": "vale", "status": "unavailable",
                "motivo": "saida nao-JSON", "achados": []}
    achados = []
    for arquivo, alertas in (dados or {}).items():
        for a in alertas if isinstance(alertas, list) else []:
            if not isinstance(a, dict):
                continue
            achados.append({
                "regra": "VALE_" + str(a.get("Check") or "?"),
                "mensagem": str(a.get("Message") or "")[:300],
                "linha": a.get("Line"),
                "arquivo": str(arquivo),
                "severidade": "WARN",
            })
    return {"ferramenta": "vale", "status": "ok", "achados": achados}


def checar_estilo(markdown: str, caminho_md: str | None = None) -> dict:
    """Consolida higiene, LanguageTool e Vale; indisponivel nunca aprova."""
    texto, higiene = normalizar(markdown)
    lt = checar_languagetool(texto)
    vale = (checar_vale(caminho_md) if caminho_md
            else {"ferramenta": "vale", "status": "skipped",
                  "motivo": "sem arquivo local", "achados": []})
    return {
        "schema": "conexo-style/1",
        "ferramentas": {"languagetool": lt, "vale": vale},
        "higiene": higiene,
        "total": (len(lt["achados"]) + len(vale["achados"])
                  + len(higiene["achados"])),
        "publication_authorized": False,
    }
