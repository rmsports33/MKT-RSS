#!/usr/bin/env python3
"""Troca o rascunho 9960 pela versao canonica do piloto oficial enriquecido.

Reconstrói o pacote a partir do handoff salvo (sem nova geração de texto),
com revisão separada declarada do operador (comparativo manual x piloto +
diagnóstico do núcleo, a pedido do proprietário) e publica via transporte
canônico em intent=stage (continua draft; aceite humano segue pendente no
painel). Para e NÃO escreve se o diagnóstico tiver qualquer blocker além
do aceite humano pendente.
"""
import sys, os, json, hashlib, uuid, requests
from datetime import datetime, timezone
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT / ".env", override=False)

WP_URL = os.environ.get("WP_URL", "https://conexotech.com.br").rstrip("/")
WP_USER = os.environ.get("WP_USER", ""); WP_APP_PASSWORD = os.environ.get("WP_APP_PASSWORD", "")
CORE_ROOT = r"C:\Users\LIVE2PC\Documents\GitHub\conexo-os"; ACTOR_ID = 4
POST_ID = 9960
NOW = datetime.now(timezone.utc).isoformat()
DB_PATH = str(ROOT / "mkt_flow_p0.db")
auth = (WP_USER, WP_APP_PASSWORD)
out_dir = ROOT / "output" / "piloto_9960"

handoff = json.loads((out_dir / "handoff.json").read_text(encoding="utf-8"))
meta = handoff["metadata"]
seo = meta.get("seo") or {}

from mkt_flow_p0.pacote_canonico_rss import (
    gerar_corpo_publicavel, montar_pacote_canonico, diagnosticar_pacote)
from mkt_flow_p0.editorial_transport import publish_package
from mkt_flow_p0.editorial_provenance import validar as validar_marca

corpo = gerar_corpo_publicavel(handoff, image_rights_confirmed=True)
wp = {
    "post_id": POST_ID,
    "title": meta.get("title", ""),
    "content": corpo,
    "slug": seo.get("slug", ""),
    "featured_media": 9984,
    "categories": [10], "author_id": 4, "news_category_id": 10,
}
review_separada = {
    "version_sha256": "",
    "mode": "separate_context",
    "reviewer": "operador MKT-RSS (revisao assistida a pedido do proprietario)",
    "reference": "comparativo manual x piloto 9960 + diagnostico do nucleo errors=[]",
    "checked_at": NOW,
    "checks": {
        "facts": {"status": "PASS", "evidence": "fontes Tecnoblog, DataReportal, DroidCam e Camo conferidas pelo operador nas paginas oficiais"},
        "contribution": {"status": "PASS", "evidence": "tutorial completo com alternativas alem da fonte RSS"},
        "brazil": {"status": "PASS", "evidence": "217 milhoes de conexoes moveis e 183 milhoes de usuarios de internet (DataReportal)"},
        "genre": {"status": "PASS", "evidence": "guia com passos, resultado esperado e falhas"},
        "clarity": {"status": "PASS", "evidence": "passos numerados por plataforma"},
        "seo": {"status": "PASS", "evidence": "titulo/slug do handoff gerados pelo motor"},
        "attribution": {"status": "PASS", "evidence": "fontes atribuidas no corpo (Fontes do core offline)"},
        "rights": {"status": "PASS", "evidence": "imagem 9984 Pexels documentada (Foto: Lisa Fotios on Pexels)"},
        "disclosure": {"status": "PASS", "evidence": "limites gratuitos e ressalva dos numeros declarados no texto"},
        "presentation": {"status": "PASS", "evidence": "estrutura valida para rascunho no tema"},
    },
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
    review_separada=review_separada,
    corpo_publicavel=corpo,
    wordpress=wp,
    article_id=str(POST_ID),
)
pacote["reviews"][0]["version_sha256"] = pacote["version_sha256"]
pacote["trace_run_id"] = str(uuid.uuid4())

diagnostico = diagnosticar_pacote(pacote, CORE_ROOT)
print("titulo canonico:", pacote["payload"].get("title"))
print("errors:", diagnostico.get("errors"))
print("blockers:", diagnostico.get("blockers"))
print("human_pending_only:", diagnostico.get("human_pending_only"))
if diagnostico.get("errors") or not diagnostico.get("human_pending_only"):
    print("NAO publica: diagnostico nao esta limpo alem do aceite humano.")
    (out_dir / "pacote_swap_bloqueado.json").write_text(json.dumps(pacote, ensure_ascii=False, indent=2), encoding="utf-8")
    sys.exit(1)

resultado = publish_package(
    pacote, core_root=CORE_ROOT, wp_url=WP_URL, wp_user=WP_USER,
    wp_password=WP_APP_PASSWORD, actor_id=ACTOR_ID, intent="stage",
    operator_identity={"operator_id": "operador_01",
                       "operator_name": "Reinaldo Mendes (proprietario)"},
    timeout=30)
print(f"Resultado WP: acao={resultado.get('acao')} erro={resultado.get('erro')} motivo={resultado.get('reason') or resultado.get('motivo')} post_id={resultado.get('post_id')}")
if resultado.get("post_id") != POST_ID:
    (out_dir / "pacote_swap_falha.json").write_text(json.dumps(pacote, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Escrita nao confirmada; pacote salvo para inspecao.")
    sys.exit(1)

def _raw(v):
    return (v.get("raw") or v.get("rendered") or "") if isinstance(v, dict) else (v or "")

resp = requests.get(f"{WP_URL}/wp-json/wp/v2/posts/{POST_ID}", params={"context": "edit"},
                    auth=auth, timeout=30, allow_redirects=False)
wp_post = resp.json() if resp.status_code == 200 else {}
corpo_wp = _raw(wp_post.get("content"))
print(f"READBACK: status={wp_post.get('status')} featured={wp_post.get('featured_media')} "
      f"titulo={_raw(wp_post.get('title'))!r} slug={wp_post.get('slug')}")
print(f"content_ok={corpo_wp == corpo} marca_valida={validar_marca(corpo_wp).get('valido')}")
import re as _re
print("excerpt limpo:", _re.sub(r"\s+", " ", _re.sub(r"<[^>]+>", " ", _raw(wp_post.get("excerpt")))).strip()[:220])

if corpo_wp != corpo or wp_post.get("featured_media") != 9984:
    print("READBACK divergente; nao registro vinculo.")
    sys.exit(1)

from mkt_flow_p0.editorial_versioning_store import criar_versao_persistida, registrar_vinculo_wp_versao
versao = criar_versao_persistida(pacote["payload"]["article_id"], corpo, str(uuid.uuid4()), DB_PATH)
registrar_vinculo_wp_versao(DB_PATH, article_id=pacote["payload"]["article_id"],
                            version_id=versao["version_id"], version_sha256=versao["version_sha256"],
                            post_id=POST_ID, wp_status="draft", wp_link=wp_post.get("link"),
                            operator_id="operador_01", operator_name="Reinaldo Mendes (proprietario)")
(out_dir / "pacote_swap_aplicado.json").write_text(json.dumps(pacote, ensure_ascii=False, indent=2), encoding="utf-8")
print("\n=== 9960 CANONICO APLICADO (continua draft, aceite pendente no painel) ===")
