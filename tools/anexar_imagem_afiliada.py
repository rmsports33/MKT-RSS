#!/usr/bin/env python3
"""Anexa a foto do produto da Shopee como FIGURA interna do review.

Uso:
  python tools/anexar_imagem_afiliada.py \
      --dir output/issue102_prototipo_afiliado \
      --imagem-url URL_PUBLICA_DA_API \
      --url-produto URL_PUBLICA_DO_PRODUTO \
      --produto "nome exato" --vendedor "loja" \
      --item-id 123 --shop-id 456 --data-captura 2026-12-08

NaO e capa: o validador recusa source_type affiliate_program_image em
validate_resource. Sem prova de API homologada, nao grava nada.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mkt_flow_p0.editorial_core_offline import processar  # noqa: E402
from mkt_flow_p0.image_protocol import (  # noqa: E402
    affiliate_image_figure, validate_affiliate_image, load_registry,
)

LICENCA = "Programa de Afiliados Shopee"
PROGRAMA = "shopee"
DISCLOSURE = "A ConexoTech pode receber comissão se você comprar por este link."


def main() -> int:
    ap = argparse.ArgumentParser(description="Figura de afiliado nao-capa")
    ap.add_argument("--dir", type=Path, required=True)
    ap.add_argument("--imagem-url", required=True)
    ap.add_argument("--url-produto", required=True)
    ap.add_argument("--produto", required=True)
    ap.add_argument("--vendedor", required=True)
    ap.add_argument("--item-id", required=True)
    ap.add_argument("--shop-id", required=True)
    ap.add_argument("--data-captura", default=date.today().isoformat())
    args = ap.parse_args()

    if not args.item_id.isdigit() or not args.shop_id.isdigit():
        print("ERRO: item-id e shop-id devem ser numericos")
        return 2

    licenca = load_registry()["licenses"][LICENCA]
    recurso = {
        "id": "afiliado-shopee-" + args.item_id,
        "source_type": "affiliate_program_image",
        "program": PROGRAMA,
        "provider_item_id": args.item_id,
        "source_page": args.url_produto,
        "image_url": args.imagem_url,
        "author": args.vendedor,
        "license": LICENCA,
        "license_url": licenca["url"],
        "checked_at": args.data_captura,
        "alt": "Foto do produto " + args.produto + " obtida pela API oficial Shopee",
        "caption": "Produto analisado: " + args.produto + ".",
        "credit": "Imagem: " + args.vendedor + " / Shopee Afiliados",
        "rights_review": "DOCUMENTED_SOURCE_CHECK",
        "disclosure": DISCLOSURE,
        "shop_id": args.shop_id,
        "data_captura": args.data_captura,
    }
    try:
        recurso = validate_affiliate_image(recurso)
    except (ValueError, KeyError) as exc:
        print("BLOQUEADO:", exc)
        return 3

    meta_path = args.dir / "metadata.json"
    metadata = json.loads(meta_path.read_text(encoding="utf-8"))
    metadata["affiliate_product_image"] = recurso
    meta_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")

    manifest = processar(meta_path, args.dir / "artigo.md", args.dir)
    print(json.dumps({
        "status": "FIGURA_AFILIADA_ANEXADA",
        "uso": "figura_interna",
        "programa": PROGRAMA,
        "item_id": args.item_id,
        "licenca": LICENCA,
        "rights_review": recurso["rights_review"],
        "disclosure_presente": DISCLOSURE in affiliate_image_figure(recurso),
        "contrato_editorial": manifest.get("contrato_editorial"),
        "seo_preflight": manifest.get("seo_preflight"),
        "aprovacao_publicacao": manifest.get("aprovacao_publicacao"),
        "wordpress_written": manifest.get("wordpress_written"),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
