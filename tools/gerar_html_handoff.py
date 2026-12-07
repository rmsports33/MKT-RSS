#!/usr/bin/env python3
"""Gera HTML offline de revisao a partir de um handoff do motor MKT-RSS.

Uso:
  python tools/gerar_html_handoff.py --handoff output/handoffs/ARQUIVO.json \
      --output-dir output/issue102_artefato

Nao escreve no WordPress, nao publica, nao aprova. Apenas renderiza o
conteudo ja gerado pelo motor, com noindex e manifesto de pendencias.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mkt_flow_p0.editorial_core_offline import processar  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="HTML offline de handoff MKT-RSS")
    ap.add_argument("--handoff", type=Path, required=True)
    ap.add_argument("--output-dir", type=Path, required=True)
    args = ap.parse_args()

    handoff = json.loads(args.handoff.read_text(encoding="utf-8"))
    metadata = handoff.get("metadata")
    markdown = handoff.get("markdown")
    if not isinstance(metadata, dict) or not isinstance(markdown, str):
        print("ERRO: handoff invalido", file=sys.stderr)
        return 2

    args.output_dir.mkdir(parents=True, exist_ok=True)
    meta_path = args.output_dir / "metadata.json"
    md_path = args.output_dir / "artigo.md"
    meta_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(markdown, encoding="utf-8")

    manifest = processar(meta_path, md_path, args.output_dir)
    manifest["proveniencia"] = metadata.get("origin")
    manifest["review_status"] = handoff.get("review_status")
    manifest["handoff_version_sha256"] = handoff.get("version_sha256")
    (args.output_dir / "proveniencia.json").write_text(
        json.dumps({"proveniencia": metadata.get("origin"),
                    "review_status": handoff.get("review_status"),
                    "handoff_version_sha256": handoff.get("version_sha256")},
                   ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({
        "status": "ARTEFATO_GERADO_PARA_REVISAO",
        "publication_authorized": False,
        "wordpress_written": False,
        "html": manifest.get("html"),
        "content_sha256": manifest.get("content_sha256"),
        "proveniencia": metadata.get("origin"),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
