"""Pre-avaliacao substantiva: relatorio do auditor -> criterios do Gate.

Converte achados em um esqueleto de revisao para o humano. Nunca concede
PASS, nunca preenche nota: criterio sem evidencia fica PENDING e criterio
com bloqueador fica FAIL, com trecho e pergunta para a revisao humana.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

from mkt_flow_p0.pacote_canonico_rss import _CRITERIOS_SUBSTANTIVOS

CRITERIOS = tuple(_CRITERIOS_SUBSTANTIVOS)

# Familias de rule_id por criterio. Um achado pode afetar mais de um
# criterio de proposito: na duvida, o humano recebe mais pendencia, nunca
# um PASS indevido.
_FAMILIAS = {
    "reader_need": ("MET", "READER", "PROMISE", "FAQ", "INTRO"),
    "editorial_angle": ("COH", "ANGLE", "EDITORIAL", "FID"),
    "decision_support": ("DECISION", "PRACTICAL", "CHECKLIST", "RECOMMEND"),
    "voice": ("ATTRIB", "ATT", "VOICE", "INTERNAL", "CLAIM", "ESTRUTURA",
              "REFERENCIAS", "LT", "VALE"),
    "source_limits": ("FID", "FACT", "RISK", "SOURCE", "INTAKE", "NUMERO",
                      "LIMIAR"),
    "brazil_context": ("BRAZIL", "BRASIL", "CONTEXT"),
}

_PERGUNTAS = {
    "reader_need": "O artigo resolve a duvida real de quem procura este tema?",
    "editorial_angle": "O angulo e claro, honesto e sustenta a conclusao?",
    "decision_support": "O leitor consegue decidir algo pratico com o texto?",
    "voice": "A voz e a da ConexoTech, sem vocabulario interno nem atribuicao frouxa?",
    "source_limits": "Cada numero e cada afirmacao central tem fonte/claim que sustenta?",
    "brazil_context": "O contexto brasileiro aparece quando importa, sem inventar?",
}


def _achados(relatorio, origem: str) -> list:
    saida = []
    for achado in (relatorio or {}).get("findings") or []:
        if not isinstance(achado, dict):
            continue
        saida.append({
            "rule_id": str(achado.get("rule_id") or ""),
            "severity": str(achado.get("severity") or "WARN").upper(),
            "where": str(achado.get("where") or "")[:200],
            "evidence": str(achado.get("evidence") or "")[:300],
            "suggested_fix": str(achado.get("suggested_fix") or "")[:300],
            "origem": origem,
        })
    return saida


def _pertence(rule_id: str, criterio: str) -> bool:
    nome = re.sub(r"[^A-Z]", "", str(rule_id).upper())
    return any(chave in nome for chave in _FAMILIAS[criterio])


def pre_avaliar(markdown: str, pkg: dict, *, linter: dict | None = None,
                auditor: dict | None = None) -> dict:
    """Esqueleto PENDING/FAIL por criterio; nenhum PASS automatico."""
    achados = _achados(linter, "linter") + _achados(auditor, "auditor")
    fingerprint = ((auditor or {}).get("fingerprint")
                   or (linter or {}).get("fingerprint") or "")
    criterios = {}
    for criterio in CRITERIOS:
        relacionados = [a for a in achados if _pertence(a["rule_id"], criterio)]
        bloqueadores = [a for a in relacionados if a["severity"] == "BLOCKER"]
        if bloqueadores:
            primeiro = bloqueadores[0]
            status = "FAIL"
            motivo = (f"{primeiro['rule_id']}: "
                      + (primeiro["evidence"] or primeiro["where"] or "bloqueador"))
        elif relacionados:
            primeiro = relacionados[0]
            status = "PENDING"
            motivo = (f"aviso para conferir: {primeiro['rule_id']} "
                      + (primeiro["evidence"] or primeiro["where"]))
        else:
            status, motivo = "PENDING", "sem evidencia especifica no relatorio"
        criterios[criterio] = {
            "status": status,
            "score": None,  # so o humano preenche 1..5
            "reason": motivo[:500],
            "excerpt": (relacionados[0]["evidence"] if relacionados else ""),
            "pergunta_para_o_humano": _PERGUNTAS[criterio],
            "achados": [a["rule_id"] for a in relacionados],
        }
    contagem = {"FAIL": 0, "PENDING": 0, "PASS": 0}
    for item in criterios.values():
        contagem[item["status"]] += 1
    return {
        "schema": "conexo-substantive-pre/1",
        "idempotency_key": str(pkg.get("idempotency_key") or ""),
        "fingerprint": fingerprint,
        "criterios": criterios,
        "resumo": contagem,
        "ready_for_human": bool(str(markdown or "").strip()),
        "human_review_required": True,
        "publication_authorized": False,
    }


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(
        description="Pre-avaliacao substantiva a partir do auditor (nunca PASS).")
    ap.add_argument("--intake", required=True)
    ap.add_argument("--draft", required=True)
    ap.add_argument("--linter")
    ap.add_argument("--auditor")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    try:
        from mkt_flow_p0.intake_generation import load_package
        pkg = load_package(args.intake)
        markdown = Path(args.draft).read_text(encoding="utf-8")
        linter = (json.loads(Path(args.linter).read_text(encoding="utf-8"))
                  if args.linter else None)
        auditor = (json.loads(Path(args.auditor).read_text(encoding="utf-8"))
                   if args.auditor else None)
        relatorio = pre_avaliar(markdown, pkg, linter=linter, auditor=auditor)
    except (OSError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        return 1
    texto = json.dumps(relatorio, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(texto + "\n", encoding="utf-8")
    print(texto)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
