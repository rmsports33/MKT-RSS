#!/usr/bin/env python3
"""Adiciona links internos publicados ao artefato, sem alterar o texto.

Uso:
  python tools/adicionar_links_internos.py --dir output/issue102_artefato

So tocamos o campo related_articles do metadata. O markdown permanece o mesmo,
portanto o content_sha256 e o contrato editorial continuam validos.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mkt_flow_p0.editorial_core_offline import processar  # noqa: E402

# Verificados via REST publico em 07/12/2026: status "publish" no ConexoTech.
RELACIONADOS = [
    {
        "title": "Soundbar sem som? Confira a conexão HDMI ARC da sua TV",
        "url": "https://conexotech.com.br/hdmi-arc-soundbar-tv-como-conectar/",
    },
    {
        "title": "SSD SATA ou NVMe: o que conferir antes de comprar",
        "url": "https://conexotech.com.br/ssd-sata-ou-nvme-como-escolher/",
    },
]


def main() -> int:
    ap = argparse.ArgumentParser(description="Links internos publicados no artefato")
    ap.add_argument("--dir", type=Path, required=True)
    args = ap.parse_args()

    meta_path = args.dir / "metadata.json"
    md_path = args.dir / "artigo.md"
    metadata = json.loads(meta_path.read_text(encoding="utf-8"))
    markdown = md_path.read_text(encoding="utf-8")

    atual = metadata.get("related_articles") or []
    urls = {x.get("url") for x in atual if isinstance(x, dict)}
    for item in RELACIONADOS:
        if item["url"] not in urls:
            atual.append(dict(item))
    metadata["related_articles"] = atual[:3]

    manifest_antes = None
    for p in args.dir.glob("*.report.json"):
        manifest_antes = json.loads(p.read_text(encoding="utf-8"))
        break
    sha_antes = manifest_antes.get("content_sha256") if manifest_antes else None

    meta_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest = processar(meta_path, md_path, args.dir)

    print(json.dumps({
        "status": "LINKS_ADICIONADOS",
        "relacionados": [x["url"] for x in metadata["related_articles"]],
        "content_sha256_antes": sha_antes,
        "content_sha256_depois": manifest.get("content_sha256"),
        "texto_inalterado": sha_antes == manifest.get("content_sha256"),
        "seo_preflight": manifest.get("seo_preflight"),
        "contrato_editorial": manifest.get("contrato_editorial"),
        "publication_authorized": manifest.get("aprovacao_publicacao"),
        "wordpress_written": manifest.get("wordpress_written"),
    }, ensure_ascii=False, indent=2))
    return 0 if manifest.get("content_sha256") == sha_antes else 1


if __name__ == "__main__":
    sys.exit(main())
