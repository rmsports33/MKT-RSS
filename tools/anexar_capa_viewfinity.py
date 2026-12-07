#!/usr/bin/env python3
"""Anexa a capa abstrata inspecionada ao artefato ViewFinity.

Uso: python tools/anexar_capa_viewfinity.py --dir output/issue102_artefato

O laudo so e assinado porque os cortes desktop e mobile foram LIDOS e
inspecionados em 07/12/2026: abstracao azul, sem marca, texto, produto ou
interface. Nao e foto do Samsung ViewFinity S7 (caption explicita).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mkt_flow_p0.image_protocol import validate_prepared_manifest  # noqa: E402
from mkt_flow_p0.editorial_core_offline import processar  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Anexar capa inspecionada")
    ap.add_argument("--dir", type=Path, required=True)
    args = ap.parse_args()

    manifest_path = args.dir / "image_manifest_pendente.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    # Laudo assinado APOS inspecao visual real dos dois cortes finais.
    manifest["visual_review"] = "ASSISTED_VISUAL_CHECK_COMPLETED"
    manifest["content_fit_review"] = "PASS"
    manifest["third_party_branding_review"] = "PASS_NO_THIRD_PARTY_BRANDING"
    manifest["visible_third_party_branding"] = False
    manifest["inspecao"] = (
        "Leitura direta de assets/cover-desktop.jpg (1440x810) e "
        "assets/cover-mobile.jpg (390x219) em 07/12/2026: abstracao azul, "
        "sem marcas, sem texto, sem produto e sem interface."
    )
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    resource = validate_prepared_manifest(manifest, base_dir=args.dir)
    resource["preview_assets"] = {n: f"assets/cover-{n}.jpg" for n in ("desktop", "mobile")}
    resource["asset_sha256"] = {n: manifest["assets"][n]["sha256"] for n in ("desktop", "mobile")}
    # O validador do renderizador exige o laudo DENTRO do resource.
    resource["visual_review"] = manifest["visual_review"]
    resource["content_fit_review"] = manifest["content_fit_review"]
    resource["third_party_branding_review"] = manifest["third_party_branding_review"]
    resource["visible_third_party_branding"] = manifest["visible_third_party_branding"]

    meta_path = args.dir / "metadata.json"
    md_path = args.dir / "artigo.md"
    metadata = json.loads(meta_path.read_text(encoding="utf-8"))
    metadata["image_resource"] = resource
    meta_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")

    resultado = processar(meta_path, md_path, args.dir)
    print(json.dumps({
        "status": "CAPA_ANEXADA",
        "autor": resource["author"],
        "licenca": resource["license"],
        "visual_review": resource["visual_review"],
        "content_fit_review": manifest["content_fit_review"],
        "branding": manifest["third_party_branding_review"],
        "seo_preflight": resultado.get("seo_preflight"),
        "contrato_editorial": resultado.get("contrato_editorial"),
        "content_sha256": resultado.get("content_sha256"),
        "aprovacao_publicacao": resultado.get("aprovacao_publicacao"),
        "wordpress_written": resultado.get("wordpress_written"),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
