#!/usr/bin/env python3
"""Gera artefato HTML offline para a issue #16, sem WordPress e sem API paga.

Reutiliza exclusivamente modulos existentes:
  - mkt_flow_p0.editorial_core_offline (renderizador offline, noindex)
  - mkt_flow_p0.format (renderizador Markdown escapado)

Fonte: outputs/artigo_proprietario/ (pacote real ja versionado).
Nao publica, nao aprova, nao chama WordPress e nao inventa evidencia.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mkt_flow_p0.editorial_core_offline import processar  # noqa: E402

SOURCE = ROOT / "outputs" / "artigo_proprietario"


def ler_json(nome: str) -> object:
    return json.loads((SOURCE / nome).read_text(encoding="utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser(description="Artefato HTML offline - issue #16")
    ap.add_argument("--output-dir", type=Path,
                    default=ROOT / "outputs" / "issue16_artefato")
    args = ap.parse_args()

    markdown = (SOURCE / "artigo.md").read_text(encoding="utf-8")
    briefing = ler_json("briefing.json")
    fontes = ler_json("fontes.json")
    resultado = ler_json("resultado_editorial.json")

    first = next((ln for ln in markdown.splitlines() if ln.strip()), "")
    title = first[2:].strip() if first.startswith("# ") else ""

    article = {
        "schema_version": "1.0",
        "article_id": "issue16-hughes-fleetlink",
        "status": "aguardando_revisao",
        "title": title,
        "seo": {
            "title": "Hughes FleetLink: internet via satélite em movimento no Brasil",
            "description": (
                "O que a Hughes anunciou, como o FleetLink se compara a Starlink e "
                "Vivo Satélite e quais lacunas ainda exigem apuração."
            ),
            "slug": "hughes-fleetlink-starlink-vivo-satelite",
        },
        "sources": [
            {"id": f.get("id", f"src-{i}"), "name": f.get("publisher") or f.get("titulo"),
             "url": f["url"], "kind": f.get("kind"), "checked_at": f.get("checked_at")}
            for i, f in enumerate(fontes, 1)
            if isinstance(f, dict) and isinstance(f.get("url"), str)
        ],
        # Nao ha claims estruturadas neste pacote: nao inventar.
        "claims": [],
        "review": {"approved": False, "status": "PENDING_HUMAN_REVIEW"},
        "briefing": briefing,
        "proveniencia": {
            "producer": "mkt_rss",
            "origem": "outputs/artigo_proprietario/artigo.md",
            "pipeline": "mkt_flow_p0.editorial_core_offline",
            "resultado_editorial_status": resultado.get("status"),
            "gate_v1_ready": resultado.get("gate_v1_ready"),
            "publication_authorized": resultado.get("publication_authorized"),
            "blockers_originais": resultado.get("blockers", []),
        },
    }

    # processar exige arquivos; gravamos metadata/markdown em disco para rastreabilidade.
    args.output_dir.mkdir(parents=True, exist_ok=True)
    meta_path = args.output_dir / "metadata.json"
    md_path = args.output_dir / "artigo.md"
    meta_path.write_text(json.dumps(article, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(markdown, encoding="utf-8")
    manifest = processar(meta_path, md_path, args.output_dir)

    saida = {
        "issue": 16,
        "schema": "issue16-artefato/1",
        "status": "ARTEFATO_GERADO_PARA_REVISAO",
        "publication_authorized": False,
        "wordpress_written": False,
        "factual_review": "NAO_VERIFICADO",
        "manifest": manifest,
        "arquivos": sorted(p.name for p in args.output_dir.iterdir() if p.is_file()),
    }
    (args.output_dir / "issue16_summary.json").write_text(
        json.dumps(saida, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(saida, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
