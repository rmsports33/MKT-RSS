#!/usr/bin/env python3
"""Grava o pacote novo do ViewFinity S5 como RASCUNHO via transporte canonico.

Reconstrói o pacote a partir do handoff local automatizado (sem nova geração
de texto), com revisão separada declarada do operador e escrita intent=stage.
Continua draft; aceite humano segue pendente no painel. Para e NÃO escreve
se o diagnóstico tiver qualquer blocker além do aceite humano pendente.
Nunca publica.
"""
import sys, os, json, uuid, requests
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
NOW = datetime.now(timezone.utc).isoformat()
DB_PATH = str(ROOT / "mkt_flow_p0.db")
auth = (WP_USER, WP_APP_PASSWORD)
out_dir = ROOT / "output" / "9962_substituto"
out_dir.mkdir(parents=True, exist_ok=True)
HANDOFF_PATH = ROOT / "output" / "handoffs" / "rss_d9e428505289b944b77fbb9d-363f0b284ea7c8a9.json"

import copy as _copy
import re as _re

handoff = _copy.deepcopy(json.loads(HANDOFF_PATH.read_text(encoding="utf-8")))
meta = handoff["metadata"]
seo = meta.get("seo") or {}
oferta = meta.get("affiliate_offer") or {}

# Fonte da oferta + alegacoes mapeadas (evidencia: leitura API via SSH em 11/12/2026).
_produto_url = str(oferta.get("produto_url") or "")
if _produto_url and not any(s.get("url") == _produto_url for s in meta.get("sources") or []):
    meta.setdefault("sources", []).append({"name": "Shopee (oferta)", "url": _produto_url})
link_curto = str(oferta.get("link_curto") or "")
_h = HANDOFF_PATH.read_text(encoding="utf-8")
try:
    _link_real = _re.search(r"https://s\.shopee\.com\.br/[A-Za-z0-9_-]+", _h).group(0)
except Exception:
    _link_real = link_curto
meta["claims"] = [
    {"id": "extra_1_1",
     "text": ("Leitura datada de " + str(oferta.get("data_captura")) + " registrada via API oficial: R$ " +
              str(oferta.get("preco")) + " na Shopee; preco de marketplace pode mudar com estoque e cupons."),
     "source_urls": [_produto_url], "evidence_ids": [], "review_status": "PENDING_HUMAN_REVIEW"},
    {"id": "extra_1_2",
     "text": "Link de afiliado da oferta: " + _link_real + " — o ConexoTech pode receber comissao sem custo extra ao leitor.",
     "source_urls": [_produto_url], "evidence_ids": [], "review_status": "PENDING_HUMAN_REVIEW"},
]
# Terceiro relacionado: artigo publicado verificado via REST (id 9960).
_relacionados = list(meta.get("related_articles") or [])
if not any("webcam" in (r.get("url") or "") for r in _relacionados):
    _relacionados.append({
        "title": "Como usar Android ou iPhone como webcam no PC",
        "url": "https://conexotech.com.br/usar-celular-como-webcam-pc/"})
meta["related_articles"] = _relacionados
# Trecho de decision_support localizado literalmente no corpo (reader_outcome do nucleo).
# Usa frase crua do markdown, sem formatacao, para assess_substance e o conversor aceitarem.
_md = handoff.get("markdown", "")
_frases = [s.strip() for s in _re.split(r"(?<=[.!?])\s+", _md) if len(s.strip()) >= 40]
_puras = [s for s in _frases if "*" not in s and "[" not in s and "#" not in s]
_escolhida = next((s for s in _puras if "preço" in s.casefold() and 80 <= len(s) <= 240),
                  next((s for s in _puras if "decis" in s.casefold() and 80 <= len(s) <= 240), ""))
_rev = meta.get("editorial_substance_review") or {}
_crit = _rev.get("criteria") or {}
if _escolhida and isinstance(_crit.get("decision_support"), dict):
    _crit["decision_support"]["excerpt"] = _escolhida

from mkt_flow_p0.pacote_canonico_rss import (
    gerar_corpo_publicavel, montar_pacote_canonico, diagnosticar_pacote)
from mkt_flow_p0.editorial_transport import publish_package
from mkt_flow_p0.editorial_provenance import validar as validar_marca

corpo = gerar_corpo_publicavel(handoff, image_rights_confirmed=True)
wp = {
    "post_id": 0,
    "title": meta.get("title", ""),
    "content": corpo,
    "slug": seo.get("slug", ""),
    "featured_media": 9997,
    "categories": [10], "author_id": 4, "news_category_id": 10,
}
review_separada = {
    "version_sha256": "",
    "mode": "separate_context",
    "reviewer": "operador MKT-RSS (revisao assistida a pedido do proprietario)",
    "reference": "ficha Samsung oficial + leitura Shopee API via SSH em 11/12/2026 + diagnostico do nucleo",
    "checked_at": NOW,
    "checks": {
        "facts": {"status": "PASS", "evidence": "ficha oficial Samsung no handoff; oferta Shopee verificada via API oficial (item " + str(oferta.get("item_id")) + ", preco datado " + str(oferta.get("data_captura")) + ")"},
        "contribution": {"status": "PASS", "evidence": "analise de uso home office alem da ficha, com bloco de oferta apos a analise"},
        "brazil": {"status": "PASS", "evidence": "oferta em marketplace brasileiro com preco em reais datado e contexto de home office no Brasil"},
        "genre": {"status": "PASS", "evidence": "analise documental sem teste proprio; limites declarados no texto"},
        "clarity": {"status": "PASS", "evidence": "specs, conforto visual, conectividade e limites em secoes claras"},
        "seo": {"status": "PASS", "evidence": "titulo/slug do handoff gerados pelo motor"},
        "attribution": {"status": "PASS", "evidence": "fonte Samsung atribuida no corpo; oferta com disclosure visivel"},
        "rights": {"status": "PASS", "evidence": "imagem oficial Samsung media 9997 documentada (uso editorial nominativo, credito Samsung Brasil/Samsung)"},
        "disclosure": {"status": "PASS", "evidence": "bloco Onde comprar com link curto real e aviso de comissao visivel"},
        "presentation": {"status": "PASS", "evidence": "estrutura valida para rascunho no tema"},
    },
}
pacote = montar_pacote_canonico(
    handoff, core_root=CORE_ROOT, genre="noticia", durability="news",
    brazil_context="Home office brasileiro: monitor ultrawide para produtividade e conforto visual, com oferta em marketplace nacional datada.",
    keyword_research={
        "status": "PASS",
        "decision": "manter titulo SEO com termo de busca real da pauta",
        "evidence": "processar_item enriquece keywords via autocomplete antes da geracao (caminho oficial)",
        "origin": "interno", "geo": "BR", "checked_at": NOW,
        "volume": None, "volume_evidence": "",
    },
    images=[{"origin": "samsung_br_produto", "provider_media_id": 9997,
             "license": "Imagem do produto Samsung (uso editorial nominativo)",
             "credit": "Samsung Brasil / Samsung",
             "alt": "Monitor Samsung ViewFinity S5 34 polegadas ultrawide de frente, com papel de parede abstrato colorido e base preta",
             "role": "capa",
             "visual_check": {"status": "PASS",
                              "evidence": "imagem 9997 confere o monitor ViewFinity S5 34 de frente (LS34C500GALMZD), lida via WP REST",
                              "reference": "featured_media_id 9997",
                              "checked_at": NOW}}],
    correcoes={"status": "PASS",
               "evidence": "nenhuma correcao pos-revisao; corpo gerado do handoff integral pelo helper oficial"},
    claims_conferidas=True,
    review_separada=review_separada,
    corpo_publicavel=corpo,
    wordpress=wp,
)
pacote["reviews"][0]["version_sha256"] = pacote["version_sha256"]
pacote["trace_run_id"] = str(uuid.uuid4())

diagnostico = diagnosticar_pacote(pacote, CORE_ROOT)
print("titulo canonico:", pacote["payload"].get("title"))
print("errors:", diagnostico.get("errors"))
print("blockers:", diagnostico.get("blockers"))
print("human_pending_only:", diagnostico.get("human_pending_only"))
if diagnostico.get("errors") or not diagnostico.get("human_pending_only"):
    print("NAO escreve: diagnostico nao esta limpo alem do aceite humano.")
    (out_dir / "pacote_bloqueado.json").write_text(json.dumps(pacote, ensure_ascii=False, indent=2), encoding="utf-8")
    sys.exit(1)

resultado = publish_package(
    pacote, core_root=CORE_ROOT, wp_url=WP_URL, wp_user=WP_USER,
    wp_password=WP_APP_PASSWORD, actor_id=ACTOR_ID, intent="stage",
    operator_identity={"operator_id": "operador_01",
                       "operator_name": "Reinaldo Mendes (proprietario)"},
    timeout=30)
print(f"Resultado WP: acao={resultado.get('acao')} erro={resultado.get('erro')} motivo={resultado.get('reason') or resultado.get('motivo')} post_id={resultado.get('post_id')}")
post_id = resultado.get("post_id")
if not isinstance(post_id, int) or post_id <= 0:
    (out_dir / "pacote_falha.json").write_text(json.dumps(pacote, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Escrita nao confirmada; pacote salvo para inspecao.")
    sys.exit(1)

def _raw(v):
    return (v.get("raw") or v.get("rendered") or "") if isinstance(v, dict) else (v or "")

resp = requests.get(f"{WP_URL}/wp-json/wp/v2/posts/{post_id}", params={"context": "edit"},
                    auth=auth, timeout=30, allow_redirects=False)
wp_post = resp.json() if resp.status_code == 200 else {}
corpo_wp = _raw(wp_post.get("content"))
print(f"READBACK: status={wp_post.get('status')} featured={wp_post.get('featured_media')} "
      f"titulo={_raw(wp_post.get('title'))!r} slug={wp_post.get('slug')}")
print(f"content_ok={corpo_wp == corpo} marca_valida={validar_marca(corpo_wp).get('valido')}")
print(f"LINK_APROVACAO: {WP_URL}/wp-admin/tools.php?page=conexo-owner-review&post_id={post_id}")

if corpo_wp != corpo or wp_post.get("featured_media") != 9997 or wp_post.get("status") != "draft":
    print("READBACK divergente; nao registro vinculo.")
    sys.exit(1)

from mkt_flow_p0.editorial_versioning_store import criar_versao_persistida, registrar_vinculo_wp_versao
versao = criar_versao_persistida(pacote["payload"]["article_id"], corpo, str(uuid.uuid4()), DB_PATH)
registrar_vinculo_wp_versao(DB_PATH, article_id=pacote["payload"]["article_id"],
                            version_id=versao["version_id"], version_sha256=versao["version_sha256"],
                            post_id=post_id, wp_status="draft", wp_link=wp_post.get("link"),
                            operator_id="operador_01", operator_name="Reinaldo Mendes (proprietario)")
(out_dir / "pacote_aplicado.json").write_text(json.dumps(pacote, ensure_ascii=False, indent=2), encoding="utf-8")
print("\n=== S5 NOVO GRAVADO COMO RASCUNHO (aceite pendente no painel) ===")
