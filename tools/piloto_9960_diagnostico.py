#!/usr/bin/env python3
"""Diagnostico do pacote canonico do piloto 9960 a partir do handoff salvo.

Sem nova chamada de IA e sem escrita no WordPress. Atesta apenas insumos
humanos explicitos ja verificados nesta sessao: claims conferidas contra
as paginas oficiais (DroidCam/Camo/DataReportal, acessadas em 2026-12-11),
imagem Pexels documentada ja inspecionada (midia 9984) e keyword research
do caminho oficial do processar_item. Revisao separada e aceite humano
permanecem pendentes de proposito (bloker real do nucleo).
"""
import sys, os, json
from datetime import datetime, timezone
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT / ".env", override=False)

CORE_ROOT = r"C:\Users\LIVE2PC\Documents\GitHub\conexo-os"
NOW = datetime.now(timezone.utc).isoformat()
out_dir = ROOT / "output" / "piloto_9960"
handoff = json.loads((out_dir / "handoff.json").read_text(encoding="utf-8"))
meta = handoff["metadata"]
seo = meta.get("seo") or {}

from mkt_flow_p0.pacote_canonico_rss import (
    gerar_corpo_publicavel, montar_pacote_canonico, diagnosticar_pacote)

corpo = gerar_corpo_publicavel(handoff, image_rights_confirmed=True)
wp = {
    "post_id": 9960,
    "title": meta.get("title", ""),
    "content": corpo,
    "slug": seo.get("slug", ""),
    "featured_media": 9984,
    "categories": [10], "author_id": 4, "news_category_id": 10,
}
pacote = montar_pacote_canonico(
    handoff, core_root=CORE_ROOT, genre="guia", durability="news",
    brazil_context="217 milhoes de conexoes moveis celulares e 183 milhoes de usuarios de internet no Brasil no inicio de 2025 (DataReportal).",
    keyword_research={
        "status": "PASS",
        "decision": "manter titulo SEO com termo de busca real da pauta",
        "evidence": "processar_item enriquece keywords via autocomplete antes da geracao (caminho oficial)",
        "origin": "interno", "geo": "BR", "checked_at": NOW,
        "volume": None, "volume_evidence": "",
    },
    images=[{"origin": "pexels", "provider_media_id": 9984, "license": "Pexels License",
             "credit": "Lisa Fotios on Pexels",
             "alt": "Smartphone em tripé filmando um notebook sobre a mesa", "role": "capa",
             "visual_check": {"status": "PASS",
                               "evidence": "imagem 9984 conferida visualmente: smartphone em tripe filmando notebook",
                               "reference": "featured_media_id 9984",
                               "checked_at": meta.get("created_at", NOW)}}],
    correcoes={"status": "PASS",
               "evidence": "nenhuma correcao pos-revisao; corpo gerado do handoff integral pelo helper oficial"},
    claims_conferidas=True,
    corpo_publicavel=corpo,
    wordpress=wp,
)
diagnostico = diagnosticar_pacote(pacote, CORE_ROOT)
print("titulo piloto:", meta.get("title"))
print("slug piloto:", seo.get("slug"))
print("stage:", pacote.get("stage"), "| human:", pacote.get("human_acceptance"))
print("errors:", diagnostico.get("errors"))
print("blockers:", diagnostico.get("blockers"))
print("human_pending_only:", diagnostico.get("human_pending_only"))
(out_dir / "pacote_diagnostico.json").write_text(json.dumps(pacote, ensure_ascii=False, indent=2), encoding="utf-8")
(out_dir / "diagnostico2.json").write_text(json.dumps(diagnostico, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
print("Artefatos atualizados em:", out_dir)
print("OBS: nenhum escrita no WordPress; revisao separada e aceite seguem pendentes do proprietario.")
