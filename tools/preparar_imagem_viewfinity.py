#!/usr/bin/env python3
"""Prepara capa licenciada (Unsplash) para o artigo ViewFinity.

Uso: python tools/preparar_imagem_viewfinity.py --output-dir output/issue102_artefato

NAO marca visual_review nem content_fit como PASS: isso exige inspecao real
dos recortes; o script apenas baixa, valida direitos documentados e gera os
assets com a marca d'agua ConexoTech.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mkt_flow_p0.image_protocol import prepare_assets  # noqa: E402

URL = ("https://images.unsplash.com/photo-1666771410140-0573b232426e"
       "?fm=jpg&q=80&w=3000")
PAGINA = ("https://unsplash.com/photos/"
          "a-white-monitor-with-a-black-stand-9ixBVUCo6NU")
AUTOR = "Mediamodifier"


def main() -> int:
    ap = argparse.ArgumentParser(description="Preparar capa ViewFinity")
    ap.add_argument("--output-dir", type=Path, required=True)
    args = ap.parse_args()

    resposta = requests.get(URL, timeout=30)
    resposta.raise_for_status()
    image_bytes = resposta.content

    resource = {
        "id": "unsplash-viewfinity-mockup-mediamodifier",
        "source_page": PAGINA,
        "image_url": URL,
        "author": AUTOR,
        "license": "Unsplash License",
        "license_url": "https://unsplash.com/license",
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "alt": "Monitor de computador generico com tela branca e suporte preto, sem marcas",
        "caption": "Mockup ilustrativo generico; nao representa o produto Samsung ViewFinity S7.",
        "credit": f"Foto: {AUTOR} / Unsplash",
        "rights_review": "DOCUMENTED_SOURCE_CHECK",
    }

    preparado = prepare_assets(resource, image_bytes)
    base = args.output_dir
    (base / "assets").mkdir(parents=True, exist_ok=True)
    manifest = {
        "resource": preparado["resource"],
        "original_sha256": preparado["original_sha256"],
        "watermark": preparado["watermark"],
        # Laudo so pode ser assinado DEPOIS de inspecionar os cortes finais.
        "visual_review": "PENDENTE_INSPECAO_REAL",
        "content_fit_review": "PENDENTE_INSPECAO_REAL",
        "third_party_branding_review": "PENDENTE_INSPECAO_REAL",
        "visible_third_party_branding": None,
        "inspecao": "Aguardando leitura dos cortes desktop e mobile",
        "assets": {},
    }
    for nome, item in preparado["assets"].items():
        caminho = base / "assets" / f"cover-{nome}.jpg"
        caminho.write_bytes(item["bytes"])
        manifest["assets"][nome] = {
            "path": f"assets/cover-{nome}.jpg",
            "sha256": item["sha256"],
            "width": item["width"],
            "height": item["height"],
            "mime_type": item["mime_type"],
        }
    (base / "image_manifest_pendente.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({
        "status": "CAPA_PREPARADA_AGUARDANDO_INSPECAO",
        "autor": AUTOR,
        "licenca": "Unsplash License",
        "pagina": PAGINA,
        "original_sha256": preparado["original_sha256"],
        "assets": manifest["assets"],
        "aviso": "visual_review/content_fit/branding permanecem PENDENTE: inspecionar os arquivos antes de aprovar",
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
