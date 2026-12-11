#!/usr/bin/env python3
"""Piloto do oficial enriquecido na pauta 9960 (webcam).

Roda o fluxo oficial `processar_item` (handoff-only, sem escrita no WP) com:
- briefing guia + feedback inicial de tutorial (registrados);
- fontes complementares verificadas (DataReportal, DroidCam, Camo) via
  `contexto_complementar` oficial (claims PENDING_HUMAN_REVIEW);
- rodadas_extras=1 (orçamento explícito, auditável nas tentativas);
- imagem documentada já existente no WP (mídia 9984, Pexels).

Depois monta o pacote canônico com corpo publicável gerado pelo helper
oficial e só diagnostica (não publica). Salva artefatos em
output/piloto_9960/ e imprime o comparativo manual x piloto.
"""
import sys, os, re, json, requests
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT / ".env", override=False)
os.environ.setdefault("CONEXO_OPENCODE_FALLBACK", "1")

CORE_ROOT = r"C:\Users\LIVE2PC\Documents\GitHub\conexo-os"
PAUTA_ID = "94b7652a43cf8f32bf89cd323b5a8b02"
POST_ID = 9960
BR_URL = "https://datareportal.com/reports/digital-2025-brazil"

from mkt_flow_p0.fila_pautas import _exec
from mkt_flow_p0.format import sanitizar_url
from mkt_flow_p0.editorial_substance import normalize_brief
import pipeline_rss

rows, _ = _exec("SELECT fonte, url, titulo FROM rss_pautas WHERE id=?", (PAUTA_ID,))
fonte_db, url_fonte, titulo_pauta = rows[0]
url_fonte = sanitizar_url(url_fonte)
print(f"Pauta: {titulo_pauta} | fonte={fonte_db} | {url_fonte}")

BRIEF_GUIA = normalize_brief({
    "genre": "guia",
    "reader": "leitores interessados em tecnologia e inovacao",
    "need": "conseguir usar o celular Android ou iPhone como webcam no PC, passo a passo, sem comprar camera nova",
    "angle": "tutorial completo e acionavel: requisitos, passos por plataforma e app, limites gratuitos, escolha por cenario e problemas comuns",
    "contribution": "ensinar o passo a passo completo a partir das fontes, acrescentando o que a fonte principal nao cobre (alternativas e limites)",
    "limits": "basear-se apenas nas fontes verificadas; sem inventar recursos, precos ou numeros nao confirmados",
})

CONTEXTO = {"sources": [
    {"name": "DataReportal", "url": BR_URL, "facts": [
        "No inicio de 2025 havia 217 milhoes de conexoes moveis celulares ativas no Brasil, equivalentes a 102% da populacao.",
        "Havia 183 milhoes de pessoas usando internet no Brasil em janeiro de 2025, 86,2% da populacao.",
        "Parte das conexoes pode incluir apenas voz e SMS, sem acesso a internet (ressalva da propria fonte).",
    ]},
    {"name": "DroidCam", "url": "https://droidcam.app/", "facts": [
        "DroidCam transforma o celular em webcam para Zoom, Discord, MS Teams e OBS, por Wi-Fi local ou USB, com baixa latencia e captura de audio.",
        "Passos oficiais: instalar o app no celular, instalar o cliente no computador (Windows 10/11) e vincular app e cliente.",
        "Versao gratuita ilimitada em definicao padrao com recursos principais; versao paga ate 1080p como webcam e ate 4K com OBS.",
    ]},
    {"name": "Camo", "url": "https://reincubate.com/camo/pricing/", "facts": [
        "Camo conecta celular iOS ou Android ao computador com fio ou sem fio para video de alta qualidade.",
        "Camo gratuito: sem marca d'agua, sem anuncios, resolucao ate 720p (HD) e abaixo.",
        "Camo Pro libera recursos profissionais, resolucao ate 4K e ativacao em ate 2 computadores.",
    ]},
]}

FEEDBACK_INICIAL = (
    "Tutorial completo passo a passo: requisitos; Android com Vincular ao Windows em passos numerados completos com resultado esperado; "
    "iPhone com Iriun Webcam em passos numerados completos; alternativas DroidCam e Camo com passos resumidos e limites gratuitos "
    "(DroidCam gratis em definicao padrao; Camo gratis sem marca d'agua ate 720p); escolha por cenario; problemas comuns (mesma rede Wi-Fi, "
    "permissoes, atraso, cabo USB); paragrafo de limites das fontes. Objetivo, cerca de 900 a 1100 palavras. Nao afirme nada sobre apps "
    "alem das fontes complementares fornecidas. Cite o DataReportal ao usar os numeros do Brasil (conexoes, nao aparelhos)."
)

item = {
    "link": url_fonte, "titulo": titulo_pauta, "resumo": "", "fonte": fonte_db,
    "genero": "guia", "editorial_brief": BRIEF_GUIA,
}

resultado = pipeline_rss.processar_item(
    item, dry_run=False, handoff_only=True,
    contexto_complementar=CONTEXTO,
    editorial_feedback_inicial=FEEDBACK_INICIAL,
    rodadas_extras=1,
    max_tokens_reescrita=4000,
    featured_media_id=9984, media_rights_confirmed=True,
    origin_kind="QUEUED_RSS", core_root=CORE_ROOT, actor_id=4,
)
qualidade = resultado.get("qualidade_editorial") or {}
desenvolvimento = qualidade.get("desenvolvimento") or {}
print(f"\nacao={resultado.get('acao')} planning={desenvolvimento.get('planning')} "
      f"genero_sugerido={desenvolvimento.get('genero_sugerido')} "
      f"rodadas_extras={desenvolvimento.get('rodadas_extras')} "
      f"fontes_complementares={desenvolvimento.get('fontes_complementares')}")
for att in desenvolvimento.get("attempts") or []:
    a = att.get("assessment") or {}
    print(f" tentativa {att.get('attempt')}: status={a.get('status')} scores={a.get('scores')} pend={a.get('pendencias')} diag={att.get('review_diagnostic')}")

out_dir = ROOT / "output" / "piloto_9960"
out_dir.mkdir(parents=True, exist_ok=True)
handoff = resultado.get("editorial_handoff")
if not isinstance(handoff, dict):
    (out_dir / "resultado.json").write_text(json.dumps(
        {k: v for k, v in resultado.items() if k != "editorial_handoff"}, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("Sem handoff; diagnostico salvo em", out_dir / "resultado.json")
    sys.exit(1)

md_piloto = handoff.get("markdown", "")
print(f"\nPiloto: {len(md_piloto)} chars, ~{len(md_piloto.split())} palavras, fontes={len(handoff['metadata'].get('sources', []))} claims={len(handoff['metadata'].get('claims', []))}")

from mkt_flow_p0.pacote_canonico_rss import (
    gerar_corpo_publicavel, montar_pacote_canonico, diagnosticar_pacote)

pacote = None
diagnostico = None
corpo = None
try:
    corpo = gerar_corpo_publicavel(handoff, image_rights_confirmed=True)
    pacote = montar_pacote_canonico(
        handoff, core_root=CORE_ROOT, genre="guia", durability="evergreen",
        brazil_context="217 milhoes de conexoes moveis celulares e 183 milhoes de usuarios de internet no Brasil no inicio de 2025 (DataReportal).",
        images=[{"origin": "pexels", "provider_media_id": 9984, "license": "Pexels License",
                 "credit": "Lisa Fotios on Pexels",
                 "alt": "Smartphone em tripé filmando um notebook sobre a mesa", "role": "capa",
                 "visual_check": {"status": "PASS",
                                   "evidence": "imagem 9984 conferida visualmente: smartphone em tripe filmando notebook",
                                   "reference": "featured_media_id 9984",
                                   "checked_at": handoff["metadata"].get("created_at", "")}}],
        corpo_publicavel=corpo)
    pacote["payload"]["wordpress"] = {
        "post_id": POST_ID,
        "title": pacote["payload"].get("title", ""),
        "content": corpo,
        "slug": (handoff["metadata"].get("seo") or {}).get("slug", ""),
        "featured_media": 9984,
        "categories": [10], "author_id": 4, "news_category_id": 10,
    }
    diagnostico = diagnosticar_pacote(pacote, CORE_ROOT)
    print(f"Pacote canonico: stage={pacote.get('stage')} human={pacote.get('human_acceptance')}")
    print(f"Diagnostico nucleo: errors={diagnostico.get('errors')} blockers={diagnostico.get('blockers')} human_pending_only={diagnostico.get('human_pending_only')}")
except Exception as e:
    print(f"Pacote canonico nao montado: {type(e).__name__}: {str(e)[:300]}")

(out_dir / "handoff.json").write_text(json.dumps(handoff, ensure_ascii=False, indent=2), encoding="utf-8")
if pacote is not None:
    (out_dir / "pacote.json").write_text(json.dumps(pacote, ensure_ascii=False, indent=2), encoding="utf-8")
if diagnostico is not None:
    (out_dir / "diagnostico.json").write_text(json.dumps(diagnostico, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

# Comparativo manual (WP atual) x piloto (markdown), checklist simples
wp_url = os.environ.get("WP_URL", "https://conexotech.com.br").rstrip("/")
auth = (os.environ.get("WP_USER", ""), os.environ.get("WP_APP_PASSWORD", ""))
resp = requests.get(f"{wp_url}/wp-json/wp/v2/posts/{POST_ID}", params={"context": "edit"},
                    auth=auth, timeout=30, allow_redirects=False)
wp = resp.json() if resp.status_code == 200 else {}
def _raw(v):
    return (v.get("raw") or v.get("rendered") or "") if isinstance(v, dict) else (v or "")
manual = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<!--.*?-->", " ", _raw(wp.get("content")), flags=re.S))).strip()
piloto_txt = re.sub(r"\s+", " ", re.sub(r"[#>*`]", " ", md_piloto)).strip()
checagens = {
    "Vincular ao Windows (Android)": "Vincular ao Windows",
    "QR code Android": "QR",
    "Iriun (iPhone)": "Iriun",
    "DroidCam": "DroidCam",
    "Camo": "Camo",
    "Brasil 217 milhoes": "217",
    "Permissoes/problema comum": "Permissões",
    "Limite gratuito Camo 720p": "720p",
}
linhas = ["# Piloto oficial enriquecido 9960 x manual atual", "",
          f"- Manual (WP): ~{len(manual.split())} palavras | Piloto: ~{len(piloto_txt.split())} palavras",
          f"- Tentativas piloto: {len(desenvolvimento.get('attempts') or [])} | Status final: {(desenvolvimento.get('attempts') or [{}])[-1].get('assessment', {}).get('status')}",
          "", "| Checagem | Manual | Piloto |", "|---|---|---|"]
for nome, termo in checagens.items():
    linhas.append(f"| {nome} | {'sim' if termo.casefold() in manual.casefold() else 'nao'} | {'sim' if termo.casefold() in piloto_txt.casefold() else 'nao'} |")
if diagnostico is not None:
    linhas += ["", f"Diagnostico do nucleo: blockers={diagnostico.get('blockers')} human_pending_only={diagnostico.get('human_pending_only')}"]
(out_dir / "comparativo.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")
print("\n" + "\n".join(linhas))
print("\nArtefatos em:", out_dir)
print("OBS: piloto NAO escreveu no WordPress (diagnostico apenas).")
