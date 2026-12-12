#!/usr/bin/env python3
"""Automatiza ate o pacote revisavel: Shopee -> motor -> handoff pendente.

Uso:
  python tools/automatizar_pacote_afiliado.py --pauta-id ID \
      --item-id 123 --shop-id 456
  python tools/automatizar_pacote_afiliado.py --pauta-id ID \
      --modelo LS34C500GALMZD --termo "ViewFinity S5 34"

1) busca a oferta na API oficial Shopee (somente leitura);
2) gera o artigo pelo motor MKT-RSS com bloco e link curto real;
3) anexa somente imagem oficial do fabricante com proveniencia validada
   (nunca foto da Shopee/vendedor; sem ela, marca PENDENTE_IMAGEM_FABRICANTE);
4) salva o handoff pendente de revisao humana.

NAO publica, NAO aprova, NAO escreve no WordPress e NAO usa Actions.
Sem credenciais/oferta unica/link valido, bloqueia antes de gerar.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mkt_flow_p0 import fila_pautas  # noqa: E402
import pipeline_rss as P  # noqa: E402
from mkt_flow_p0.affiliate_automation import preparar_oferta_afiliada  # noqa: E402
from mkt_flow_p0.editorial_identity import salvar_handoff_chatgpt  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Pacote afiliado automatizado (sem publicar)")
    ap.add_argument("--pauta-id", required=True)
    ap.add_argument("--output-dir", type=Path, default=ROOT / "output" / "handoffs")
    ap.add_argument("--item-id", default="")
    ap.add_argument("--shop-id", default="")
    ap.add_argument("--termo", default="", help="termo de busca na API Shopee")
    ap.add_argument("--modelo", default="", help="codigo/modelo esperado (match exato)")
    ap.add_argument("--nome-produto", default="")
    ap.add_argument("--imagem-fabricante-url", default="",
                    help="URL HTTPS da imagem oficial do fabricante (nunca foto da Shopee)")
    ap.add_argument("--fabricante", default="", help="nome do fabricante para a legenda padrao")
    ap.add_argument("--imagem-fabricante-media-id", default="")
    ap.add_argument("--imagem-fabricante-origin-url", default="",
                    help="pagina oficial do produto; sem isto, usa a URL da pauta")
    ap.add_argument("--dry-run", action="store_true",
                    help="prepara e gera em memoria, sem salvar nem mudar a pauta")
    args = ap.parse_args()

    rows, _ = fila_pautas._exec(
        "SELECT id,url,titulo,estado,fonte FROM rss_pautas WHERE id=?",
        (args.pauta_id,))
    if not rows:
        print("ERRO: pauta inexistente", file=sys.stderr)
        return 2
    _id, url, titulo, estado, fonte = rows[0]

    oferta = preparar_oferta_afiliada(
        item_id=args.item_id, shop_id=args.shop_id, termo=args.termo,
        nome_esperado=args.nome_produto, modelo=args.modelo,
        imagem_fabricante_url=args.imagem_fabricante_url,
        fabricante=args.fabricante,
        imagem_fabricante_media_id=args.imagem_fabricante_media_id,
        imagem_fabricante_origin_url=args.imagem_fabricante_origin_url or url)
    if oferta.get("status") != "PASS":
        print(json.dumps({"status": "BLOQUEADO", "pauta_id": _id,
                          "motivo": oferta.get("motivo") or oferta.get("erro"),
                          "wordpress_written": False,
                          "publication_authorized": False},
                         ensure_ascii=False, indent=2))
        return 3

    if not args.dry_run:
        if estado == "BLOQUEADA":
            fila_pautas.mudar_estado(_id, "DESCOBERTA", "nova tentativa de automacao afiliado")
            estado = "DESCOBERTA"
        if estado == "DESCOBERTA":
            fila_pautas.mudar_estado(_id, "SELECIONADA", "automacao afiliado")
            estado = "SELECIONADA"
        if estado != "EM_PRODUCAO":
            fila_pautas.mudar_estado(_id, "EM_PRODUCAO", "automacao afiliado")

    item = {"link": url, "titulo": titulo, "fonte": fonte or "fila", "resumo": ""}
    resultado = P.processar_item(
        item, dry_run=args.dry_run, handoff_only=True, origin_kind="QUEUED_RSS",
        incluir_bloco_afiliado=True, link_afiliado_curto=oferta["link_curto"],
        affiliate_product_image=oferta.get("imagem_recurso"),
        affiliate_offer=oferta.get("evidencia"),
        manufacturer_product_image=oferta.get("imagem_fabricante"))

    destino = "BLOQUEADA" if resultado.get("acao") == "falha" or resultado.get("erro") else "EM_REVISAO"
    if not args.dry_run:
        try:
            fila_pautas.mudar_estado(_id, destino, "automacao afiliado")
        except (ValueError, RuntimeError, KeyError):
            destino = "TRANSICAO_PENDENTE"

    saida = {
        "pauta_id": _id,
        "estado": destino,
        "acao": resultado.get("acao"),
        "motivo": resultado.get("motivo") or resultado.get("erro"),
        "oferta": {
            "produto": oferta["evidencia"].get("produto"),
            "vendedor": oferta["evidencia"].get("vendedor"),
            "preco": oferta["evidencia"].get("preco"),
            "data_captura": oferta["evidencia"].get("data_captura"),
            "item_id": oferta["evidencia"].get("item_id"),
            "shop_id": oferta["evidencia"].get("shop_id"),
            "link_host": oferta["evidencia"].get("link_host"),
            "link_curto_presente": bool(oferta.get("link_curto")),
        },
        "imagem": {
            "status": oferta.get("imagem_status"),
            "fonte": "fabricante" if oferta.get("imagem_fabricante") else None,
            "legenda": (oferta["imagem_fabricante"] or {}).get("caption"),
            "licenca": (oferta["imagem_fabricante"] or {}).get("license"),
            "foto_shopee_anexada": False,
        },
        "wordpress_written": False,
        "publication_authorized": False,
    }
    handoff = resultado.get("editorial_handoff")
    if isinstance(handoff, dict) and not args.dry_run:
        try:
            saida["handoff_path"] = salvar_handoff_chatgpt(handoff, args.output_dir)
            saida["status"] = "AUTOMATIZADO"
        except (ValueError, OSError) as exc:
            saida["status"] = "BLOQUEADO"
            saida["handoff_erro"] = str(exc)
    elif args.dry_run and isinstance(handoff, dict):
        saida["status"] = "DRY_RUN_OK"
    else:
        saida["status"] = "BLOQUEADO"

    print(json.dumps(saida, ensure_ascii=False, indent=2))
    return 0 if saida.get("status") in ("AUTOMATIZADO", "DRY_RUN_OK") else 1


if __name__ == "__main__":
    sys.exit(main())
