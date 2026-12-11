#!/usr/bin/env python3
"""Gera e persiste o handoff de UMA pauta da fila, pelo motor MKT-RSS.

Uso:
  python tools/gerar_handoff_pauta.py --pauta-id ID --output-dir output/handoffs

O fluxo --pauta-id do CLI imprime o resumo mas NAO salva o handoff em disco.
Este script chama exatamente o mesmo processar_item e persiste o pacote com
salvar_handoff_chatgpt. Nao escreve no WordPress, nao publica e nao aprova.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mkt_flow_p0 import fila_pautas  # noqa: E402
import pipeline_rss as P  # noqa: E402
from mkt_flow_p0.editorial_identity import salvar_handoff_chatgpt  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Handoff de pauta da fila pelo motor")
    ap.add_argument("--pauta-id", required=True)
    ap.add_argument("--output-dir", type=Path, default=ROOT / "output" / "handoffs")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--afiliado", action="store_true",
                    help="gera tambem o bloco 'Onde comprar' pelo motor MKT-RSS")
    ap.add_argument("--link-afiliado-curto", default="",
                    help="link curto real de programa oficial/API (ex.: s.shopee.com.br/...); implica --afiliado")
    args = ap.parse_args()

    rows, _ = fila_pautas._exec(
        "SELECT id,url,titulo,estado,fonte FROM rss_pautas WHERE id=?",
        (args.pauta_id,))
    if not rows:
        print("ERRO: pauta inexistente", file=sys.stderr)
        return 2
    _id, url, titulo, estado, fonte = rows[0]
    if estado not in ("DESCOBERTA", "SELECIONADA"):
        print("ERRO: pauta em estado " + estado, file=sys.stderr)
        return 2

    if estado == "DESCOBERTA":
        fila_pautas.mudar_estado(_id, "SELECIONADA", "geracao de handoff")
    fila_pautas.mudar_estado(_id, "EM_PRODUCAO", "geracao de handoff")

    item = {"link": url, "titulo": titulo, "fonte": fonte or "fila", "resumo": ""}
    resultado = P.processar_item(item, dry_run=args.dry_run,
                                 handoff_only=True, origin_kind="QUEUED_RSS",
                                 incluir_bloco_afiliado=bool(args.afiliado or args.link_afiliado_curto),
                                 link_afiliado_curto=args.link_afiliado_curto)

    destino = "BLOQUEADA" if resultado.get("acao") == "falha" or resultado.get("erro") else "EM_REVISAO"
    try:
        fila_pautas.mudar_estado(_id, destino, "geracao de handoff")
    except (ValueError, RuntimeError, KeyError):
        destino = "TRANSICAO_PENDENTE"

    saida = {
        "pauta_id": _id,
        "estado": destino,
        "acao": resultado.get("acao"),
        "motivo": resultado.get("motivo"),
        "escreveu": resultado.get("escreveu", False),
    }
    handoff = resultado.get("editorial_handoff")
    if isinstance(handoff, dict) and not args.dry_run:
        try:
            caminho = salvar_handoff_chatgpt(handoff, args.output_dir)
            saida["handoff_path"] = caminho
        except (ValueError, OSError) as exc:
            saida["handoff_erro"] = str(exc)

    print(json.dumps(saida, ensure_ascii=False, indent=2))
    return 0 if saida.get("acao") == "pacote_editorial_criado" else 1


if __name__ == "__main__":
    sys.exit(main())
