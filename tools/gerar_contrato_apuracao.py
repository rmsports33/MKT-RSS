#!/usr/bin/env python3
"""Gera o EditorialContract v1.0 a partir de uma captura completa real.

Uso:
  python tools/gerar_contrato_apuracao.py \
      --captura output/issue102_artefato/captura_samsung.json \
      --metadata output/issue102_artefato/metadata.json \
      --markdown output/issue102_artefato/artigo.md \
      --output-dir output/issue102_artefato

Regras aplicadas (pesquisadas no projeto):
  - captura completa: >=100 palavras, SHA-256, data, status_revisao PENDENTE
  - fonte: 11 campos obrigatorios (primary_source_registry.SOURCE_FIELDS)
  - claim: id, status PASS, evidence_idsValidos, trecho LITERAL da captura
  - PASS aqui e apenas estrutura/rastreabilidade; nao e veracidade nem aprovacao
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mkt_flow_p0.adaptador_contrato_editorial import avaliar_snapshot_editorial  # noqa: E402
from mkt_flow_p0.primary_source_registry import (  # noqa: E402
    SOURCE_FIELDS, validate_source_record, validate_claim_record,
)
from mkt_flow_p0.captura_completa import verificar_captura_completa  # noqa: E402
from mkt_flow_p0.editorial_core_offline import processar  # noqa: E402

SOURCE_ID = "samsung-viewfinity-s7"

# Trechos LITERAIS que DEVEM existir na captura. Se algum faltar, aborta.
TRECHOS = {
    "resolucao": "O 4K UHD do ViewFinity S7 entrega a nitidez e o espaço de tela",
    "cores": "Color Gamut (sRGB Coverage) 99 %",
    "hdr": "O HDR10 do ViewFinity S7 reproduz mais de 1 bilhão de cores",
    "conectividade": "Com portas HDMI e DP, o ViewFinity S7 conecta seus periféricos com facilidade",
    "conforto": "O Eye Saver Mode reduz a exposição à luz azul",
    "consumo": "Consumo de Energia (Máximo) 59 W",
    "angulo": "um ângulo amplo de visão de 178º",
    "vesa": "Suporte de parede – VESA (mm) 100.0 x 100.0 mm",
}


def main() -> int:
    ap = argparse.ArgumentParser(description="Apuracao → contrato editorial")
    ap.add_argument("--captura", type=Path, required=True)
    ap.add_argument("--metadata", type=Path, required=True)
    ap.add_argument("--markdown", type=Path, required=True)
    ap.add_argument("--output-dir", type=Path, required=True)
    args = ap.parse_args()

    captura = json.loads(args.captura.read_text(encoding="utf-8"))
    if not verificar_captura_completa(captura):
        print("ERRO: captura incompleta", file=sys.stderr)
        return 2
    texto = captura["texto"]

    trechos = {}
    for nome, trecho in TRECHOS.items():
        if trecho not in texto:
            print(f"ERRO: trecho literal ausente na captura: {nome}", file=sys.stderr)
            return 2
        trechos[nome] = trecho

    fonte = {
        "source_id": SOURCE_ID,
        "id": SOURCE_ID,
        "url": captura["url"],
        "publisher": "Samsung Brasil",
        "source_type": "pagina_oficial_fabricante",
        "source_role": "primary_origin",
        "published_at": "2026-11-16",
        "reference_period": "2026-11",
        "locator": "Características Gerais / Especificações",
        "methodology": "Leitura direta da pagina oficial do produto; corpo integral capturado",
        "limitations": "Especificacoes declaradas pelo fabricante; sem medicao independente, Delta E ou input lag",
        "retrieved_at": captura["capturado_em"],
        "status": "PASS",
        "pending": False,
        "sha256_texto": captura["sha256_texto"],
        "palavras": captura["palavras"],
    }
    faltando = [f for f in SOURCE_FIELDS if not fonte.get(f)]
    if faltando:
        print("ERRO: campos de fonte ausentes: " + ",".join(faltando), file=sys.stderr)
        return 2
    erros_fonte = validate_source_record(fonte)
    if erros_fonte:
        print("ERRO: fonte invalida: " + ",".join(erros_fonte), file=sys.stderr)
        return 2

    claims = []
    for nome, trecho in trechos.items():
        claim = {
            "id": f"claim-{nome}",
            "claim_id": f"claim-{nome}",
            "claim_text": trecho,
            "source_ids": [SOURCE_ID],
            "source_role": "primary_origin",
            "verification_status": "ATRIBUIDA",
            "evidence_ids": [SOURCE_ID],
            "evidence": trecho,
            "locator": fonte["locator"],
            "retrieved_at": fonte["retrieved_at"],
            "status": "PASS",
            "pending": False,
            "heuristic": False,
        }
        resultado = validate_claim_record(claim, [fonte])
        if resultado["status"] != "STRUCTURED_ONLY":
            print(f"ERRO: claim {nome} invalida: {resultado['errors']}", file=sys.stderr)
            return 2
        claims.append(claim)

    contrato = {
        "contract_version": "1.0",
        "content_type": "noticia",
        "status": "PASS",
        "sources": [fonte],
        "claims": claims,
    }
    avaliacao = avaliar_snapshot_editorial(contrato)
    if avaliacao.get("veredito") != "EVIDENCIAS_ESTRUTURADAS":
        print("ERRO: contrato rejeitado: " + json.dumps(avaliacao, ensure_ascii=False), file=sys.stderr)
        return 2

    metadata = json.loads(args.metadata.read_text(encoding="utf-8"))
    metadata["contrato_editorial"] = contrato
    args.output_dir.mkdir(parents=True, exist_ok=True)
    meta_path = args.output_dir / "metadata.json"
    md_path = args.output_dir / "artigo.md"
    meta_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(args.markdown.read_text(encoding="utf-8"), encoding="utf-8")

    manifest = processar(meta_path, md_path, args.output_dir)
    print(json.dumps({
        "status": "CONTRATO_APURADO",
        "avaliacao": avaliacao,
        "contrato_editorial": manifest.get("contrato_editorial"),
        "content_sha256": manifest.get("content_sha256"),
        "observacao": "PASS atesta apenas estrutura/rastreabilidade; nao e veracidade nem autorizacao de publicacao",
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
