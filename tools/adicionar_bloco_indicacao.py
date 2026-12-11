#!/usr/bin/env python3
"""Cria um PROTOTIPO separado do artefato ViewFinity com bloco gerado pelo motor.

Uso:
  python tools/adicionar_bloco_indicacao.py \
      --dir output/issue102_artefato \
      --out output/issue102_prototipo_afiliado

O texto do bloco vem de mkt_flow_p0.affiliate_block (Groq pela pilha do
motor), NAO da escrita manual do agente. Falha de provedor ou validacao
bloqueia a operacao sem apagar o prototipo existente.

Nao publica, nao inventa URL de afiliado e NAO altera o artefato canonico.
O processar() le o metadata.json do disco e preserva campos enriquecidos
(contrato, capa, links relacionados). Por isso NAO usamos o handoff aqui.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mkt_flow_p0.affiliate_block import gerar_bloco  # noqa: E402
from mkt_flow_p0.editorial_core_offline import processar  # noqa: E402
from mkt_flow_p0.editorial_versioning import calcular_content_sha256  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Prototipo de bloco gerado pelo motor")
    ap.add_argument("--dir", type=Path, required=True, help="artefato canonico (somente leitura)")
    ap.add_argument("--out", type=Path, required=True, help="diretorio do prototipo")
    ap.add_argument("--link-afiliado-curto", default="",
                    help="link curto real de programa oficial/API; sem ele, placeholder pendente")
    args = ap.parse_args()

    origem, destino = args.dir, args.out
    metadata = json.loads((origem / "metadata.json").read_text(encoding="utf-8"))
    markdown = (origem / "artigo.md").read_text(encoding="utf-8")

    if "## Onde comprar" in markdown:
        print("BLOCO_JA_PRESENTE_NO_CANONICO")
        return 1

    # 1) Geracao pelo motor ANTES de tocar no destino — falha nao destri nada.
    gerado = gerar_bloco(
        titulo=metadata["title"],
        briefing=metadata.get("editorial_brief", {}),
        limits=metadata.get("editorial_brief", {}).get("limits", ""),
        fonte_nome=(metadata.get("sources") or [{}])[0].get("name", ""),
        url_fonte=(metadata.get("sources") or [{}])[0].get("url", ""),
        link_afiliado_curto=args.link_afiliado_curto,
    )
    if gerado.get("status") != "PASS":
        print(json.dumps({"status": "BLOQUEADO", "motivo": gerado},
                         ensure_ascii=False, indent=2))
        return 2

    bloco = "\n\n---\n\n" + gerado["texto_markdown"].strip() + "\n"
    hash_antigo = metadata["content_sha256"]
    novo_markdown = markdown + bloco
    novo_hash = calcular_content_sha256(novo_markdown)

    # 2) So agora copia e grava.
    if destino.exists():
        shutil.rmtree(destino)
    shutil.copytree(origem, destino)
    # copytree apaga um .gitignore local; recria para nao versionar pesquisas.
    (destino / ".gitignore").write_text(
        "# Imagens candidatas da pesquisa de capa — material local, nao versionar.\n"
        "candidatos/\n", encoding="utf-8")

    dest_meta = destino / "metadata.json"
    dest_md = destino / "artigo.md"
    dest_md.write_text(novo_markdown, encoding="utf-8")

    prototipo = metadata
    # Hash top-level must match the Markdown actually on disk (processar checks it).
    prototipo["content_sha256"] = novo_hash
    # origin.evidence KEEP o hash do texto realmente gerado pelo Groq no corpo;
    # o bloco tem proveniencia propria, registrada abaixo.
    prototipo["prototipo_afiliado"] = {
        "status": "PROTOTIPO_FORMATO_AGUARDANDO_AVALIACAO",
        "parent_content_sha256": hash_antigo,
        "content_sha256": novo_hash,
        "alteracao": "acrescimo do bloco 'Onde comprar' ao final; corpo analitico inalterado",
        "bloco_gerado_pelo_motor": True,
        "bloco_proveniencia": {
            "generation_status": gerado.get("generation_status"),
            "modelo": gerado.get("modelo"),
            "prompt_sha256": gerado.get("prompt_sha256"),
            "content_sha256": gerado.get("content_sha256"),
            "link_modo": gerado.get("link_modo"),
            "link_host": gerado.get("link_host"),
            "validacao": gerado.get("validacao"),
            "provider_budget": gerado.get("provider_budget"),
        },
        "corpo_gerado_por": "mkt_rss via Groq, modelo openai/gpt-oss-120b (conforme origin.evidence)",
        "revisao_substantiva_reexecutada": False,
        "revisao_substantiva_hash": (
            metadata.get("editorial_substance_review", {}).get("content_sha256") or hash_antigo
        ),
        "publicacao_autorizada": False,
        "wordpress_escrito": False,
        "link": ("link curto real fornecido por programa oficial/API"
                 if args.link_afiliado_curto else
                 "placeholder pendente; nao publicar sem link curto real verificado"),
        "disclosure": "visível, junto do link",
        "foto_produto": "PENDENTE_API — nao incluida neste prototipo",
        "aprovacao_humana_pendente": True,
    }
    dest_meta.write_text(json.dumps(prototipo, ensure_ascii=False, indent=2), encoding="utf-8")

    manifest = processar(dest_meta, dest_md, destino)
    print(json.dumps({
        "status": "PROTOTIPO_CRIADO",
        "destino": str(destino),
        "bloco_gerado_por": gerado.get("modelo"),
        "bloco_prompt_sha256": gerado.get("prompt_sha256"),
        "bloco_content_sha256": gerado.get("content_sha256"),
        "hash_canonico_preservado": hash_antigo,
        "content_sha256": manifest.get("content_sha256"),
        "contrato_editorial": manifest.get("contrato_editorial"),
        "seo_preflight": manifest.get("seo_preflight"),
        "review_status": prototipo.get("review"),
        "aprovacao_publicacao": manifest.get("aprovacao_publicacao"),
        "wordpress_written": manifest.get("wordpress_written"),
        "campos_preservados": {
            "contrato_editorial": "contrato_editorial" in prototipo,
            "image_resource": bool(prototipo.get("image_resource")),
            "related_articles": len(prototipo.get("related_articles", [])),
            "editorial_substance_review": bool(prototipo.get("editorial_substance_review")),
            "sources": len(prototipo.get("sources", [])),
        },
        "disclosure_presente": "comiss" in novo_markdown.casefold(),
        "link_placeholder": "[LINK AFILIADO:" in novo_markdown,
        "link_curto_real_presente": bool(args.link_afiliado_curto and args.link_afiliado_curto in bloco),
        "sem_url_indevida_no_bloco": (not args.link_afiliado_curto and "http" not in bloco),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
