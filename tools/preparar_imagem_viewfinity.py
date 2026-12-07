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

URL = ("https://images.unsplash.com/photo-1639413665566-2f75adf7b7ca"
       "?fm=jpg&q=80&w=3000")
PAGINA = ("https://unsplash.com/photos/"
          "a-computer-monitor-sitting-on-top-of-a-white-desk-gVpXbCGG6jI")
AUTOR = "Teddy GR"


def main() -> int:
    ap = argparse.ArgumentParser(description="Preparar capa ViewFinity")
    ap.add_argument("--output-dir", type=Path, required=True)
    args = ap.parse_args()

    resposta = requests.get(URL, timeout=30)
    resposta.raise_for_status()
    image_bytes = resposta.content

    resource = {
        "id": "unsplash-viewfinity-monitor-desk-teddy-gr",
        "source_page": PAGINA,
        "image_url": URL,
        "author": AUTOR,
        "license": "Unsplash License",
        "license_url": "https://unsplash.com/license",
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "alt": "Monitor de computador sem marca sobre mesa clara, com teclado e planta",
        "caption": "Imagem ilustrativa generica; nao representa o produto Samsung ViewFinity S7.",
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
        # Inspecao visual REAL executada em 07/12/2026 nos ampliadores
        # teddy-monitor-zoom.png e teddy-garrafa-zoom.png.
        "visual_review": "PENDENTE_MARCAS_TERCEIROS",
        "content_fit_review": "PENDENTE_MARCAS_TERCEIROS",
        "third_party_branding_review": "PENDENTE_MARCAS_TERCEIROS",
        "visible_third_party_branding": True,
        "marcas_observadas": [
            "BenQ na moldura inferior esquerda do monitor",
            "SAINT LAURENT PARIS na garrafa",
            "barra de navegador com abas na tela (interface de terceiros)",
        ],
        "inspecao": "Leitura direta dos cortes desktop e mobile em 07/12/2026",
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
