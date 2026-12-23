"""Liga o intake multi-IA ao caminho WordPress existente (rascunho privado).

Reaproveita `wp_draft_staging.stage_rss_draft` (mesma credencial por ambiente,
mesma rota `wp/v2`, mesmo preflight/readback e transporte editorial canonico).
Nao publica, nao agenda, nao aprova Gate e nao toca no plugin do Gate.

Midia: sobe capa/imagens do manifesto com alt e credito via `wp/v2/media`.
Direitos `own_work`/`verified` podem ir ao WordPress; o resto nao e enviado.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import sys
from pathlib import Path

import requests

from mkt_flow_p0.conexo_receipt import ReceiptError, assinar
from mkt_flow_p0.format import markdown_para_html
from mkt_flow_p0.intake_contract import IntakeError, validate_intake
from mkt_flow_p0.intake_generation import GenerationError, load_package
from mkt_flow_p0.intake_linter import lint_draft
from mkt_flow_p0.pacote_canonico_rss import diagnosticar_pacote, montar_pacote_canonico
from mkt_flow_p0.wp_draft_staging import ALLOWED_SITES, _slug, stage_rss_draft

SCHEMA = "conexo-intake-wordpress/1"
MEDIA_MIMES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg",
               ".png": "image/png", ".webp": "image/webp"}
DIREITOS_ENVIAVEIS = frozenset({"own_work", "verified"})


class IntakeWordPressError(RuntimeError):
    """Falha controlada da ligacao intake -> WordPress."""


def _auth_headers(wp_user: str, wp_password: str) -> dict:
    token = base64.b64encode(f"{wp_user}:{wp_password}".encode()).decode()
    return {"Authorization": f"Basic {token}", "User-Agent": "MKT-RSS/1.0"}


def _titulo(markdown: str) -> str:
    achado = re.search(r"^#\s+(.+)$", markdown, re.M)
    return achado.group(1).strip() if achado else ""


def _fonte(pkg: dict) -> str:
    for source in pkg.get("sources") or []:
        if isinstance(source, dict):
            url = str(source.get("url") or "")
            if url.startswith("https://"):
                return url
    return ""


def _handoff_intake(pkg: dict, markdown: str, html: str, titulo: str,
                    slug: str) -> dict:
    fontes = [s for s in pkg.get("sources") or [] if isinstance(s, dict)]
    url_por_id = {s.get("id"): s.get("url") for s in fontes}
    html_sha = hashlib.sha256(html.encode("utf-8")).hexdigest()
    return {
        "markdown": markdown,
        "version_sha256": html_sha,
        "metadata": {
            "article_id": str(pkg.get("idempotency_key") or ""),
            "title": titulo,
            "seo": {"title": titulo, "description": "", "slug": slug},
            "sources": [
                {"name": s.get("publisher") or s.get("url"), "url": s.get("url"),
                 "kind": s.get("kind") or "primary_article"}
                for s in fontes
            ],
            "claims": [
                {"id": c.get("id"), "text": c.get("text"),
                 "source_urls": [url_por_id[i] for i in (c.get("source_ids") or [])
                                 if url_por_id.get(i)],
                 "review_status": "UNKNOWN"}
                for c in pkg.get("claims") or [] if isinstance(c, dict)
            ],
            "origin": {"producer": "mkt_rss",
                       "kind": str(pkg.get("origin_kind") or "RSS_LIVE"),
                       "evidence": {"generation_status": "PASS",
                                    "content_sha256": html_sha}},
        },
    }


def _durabilidade(genre: str) -> str:
    return ("evergreen" if genre.startswith(("evergreen", "review", "comparativo"))
            else "news")


def pacote_canonico_intake(*, pkg: dict, markdown: str, html: str,
                           titulo: str, slug: str, core_root: str,
                           midias: dict | None = None,
                           review_report: dict | None = None) -> dict:
    """Pacote editorial-workflow/2 a partir da pauta intake (nada inventado)."""
    brief = pkg.get("brief") if isinstance(pkg.get("brief"), dict) else {}
    genre = str(pkg.get("genre") or "noticia")
    por_slot = {m.get("slot"): m for m in pkg.get("media") or [] if isinstance(m, dict)}
    imagens = []
    for slot, info in (midias or {}).items():
        m = por_slot.get(slot) or {}
        direitos = m.get("rights_status")
        imagens.append({
            "slot": slot, "media_id": info.get("media_id"),
            "alt": info.get("alt") or m.get("alt_text") or "",
            "credit": info.get("credito") or m.get("credit_line") or "",
            "origin": (m.get("source_url")
                       or ("arte propria ConexoTech"
                           if direitos == "own_work" else "não informado")),
            "license": m.get("license") or "não informado",
            "rights_status": direitos,
        })
    pacote = montar_pacote_canonico(
        _handoff_intake(pkg, markdown, html, titulo, slug),
        core_root=core_root,
        genre=genre,
        durability=_durabilidade(genre),
        audience=str(brief.get("audience") or "não informado"),
        question=str(brief.get("question") or pkg.get("topic") or "não informado"),
        contribution=str(brief.get("contribution") or "não informado"),
        brazil_context=str(brief.get("brazil_context") or "não informado"),
        disclosure=("Artigo documental gerado pelo motor MKT-RSS a partir do "
                    "pacote conexo-intake/1; nenhum aparelho foi testado em mãos; "
                    "fontes atribuídas no corpo; revisão humana pendente no Gate."),
        images=imagens,
        review_separada=review_report,
        wordpress={
            "post_id": 0, "title": titulo, "content": html, "slug": slug,
            "featured_media": (midias or {}).get("capa", {}).get("media_id") or 0,
            "categories": [10], "author": 0, "excerpt": "",
        },
        stage="draft",
        title=titulo,
    )
    # Bloqueadores declarados entram em gaps; o hash acompanha a mudanca.
    resumo = validate_intake(pkg)
    pacote["payload"]["gaps"] = list(dict.fromkeys(
        (pacote["payload"].get("gaps") or [])
        + list(resumo.get("gate_blockers") or [])))
    pacote["version_sha256"] = hashlib.sha256(json.dumps(
        pacote["payload"], ensure_ascii=False, sort_keys=True,
        separators=(",", ":")).encode()).hexdigest()
    return pacote


def _nome_arquivo(idempotency_key: str, slot: str, sufixo: str) -> str:
    seguro = re.sub(r"[^A-Za-z0-9._-]", "-", f"intake-{idempotency_key}-{slot}")
    return seguro[:80].strip("-") + sufixo.lower()


def plano_de_midia(pkg: dict, media_dir=None) -> list:
    """O que seria enviado: slot, arquivo presente, alt, credito e direitos."""
    plano = []
    base = Path(media_dir) if media_dir else None
    for item in pkg.get("media") or []:
        if not isinstance(item, dict):
            continue
        slot = str(item.get("slot") or "").strip()
        if not slot:
            continue
        arquivo = None
        if base is not None:
            for sufixo in MEDIA_MIMES:
                candidato = base / f"{slot}{sufixo}"
                if candidato.is_file():
                    arquivo = candidato
                    break
        plano.append({
            "slot": slot,
            "arquivo": str(arquivo) if arquivo else None,
            "mime": MEDIA_MIMES.get(arquivo.suffix.lower()) if arquivo else None,
            "alt": str(item.get("alt_text") or "").strip(),
            "credito": str(item.get("credit") or item.get("author") or "").strip(),
            "direitos": item.get("rights_status"),
            "enviavel": bool(arquivo) and item.get("rights_status") in DIREITOS_ENVIAVEIS,
        })
    return plano


def _achar_midia(http, base: str, auth: dict, nome: str, timeout: int):
    resposta = http.get(base + "/wp-json/wp/v2/media",
                        params={"search": Path(nome).stem, "per_page": 100},
                        headers=auth, timeout=timeout, allow_redirects=False)
    if resposta.status_code != 200:
        raise IntakeWordPressError("consulta de midia indisponivel no WordPress")
    for item in resposta.json() or []:
        if isinstance(item, dict) and item.get("slug") == Path(nome).stem:
            return item.get("id")
    return None


def _subir_midia(http, base: str, auth: dict, item: dict, nome: str,
                 timeout: int) -> dict:
    existente = _achar_midia(http, base, auth, nome, timeout)
    if existente:
        return {"media_id": existente, "novo": False}
    dados = Path(item["arquivo"]).read_bytes()
    resposta = http.post(
        base + "/wp-json/wp/v2/media",
        headers={**auth, "Content-Type": item["mime"],
                 "Content-Disposition": f'attachment; filename="{nome}"'},
        data=dados, timeout=timeout, allow_redirects=False)
    if resposta.status_code not in (200, 201):
        raise IntakeWordPressError(
            f"upload de midia falhou ({item['slot']}): HTTP {resposta.status_code}")
    corpo = resposta.json() if resposta.json() else {}
    media_id = corpo.get("id") if isinstance(corpo, dict) else None
    if type(media_id) is not int or media_id <= 0:
        raise IntakeWordPressError(f"upload sem id valido ({item['slot']})")
    alt = item["alt"] or item["slot"]
    ajuste = http.post(
        f"{base}/wp-json/wp/v2/media/{media_id}",
        headers={**auth, "Content-Type": "application/json"},
        json={"alt_text": alt, "caption": item["credito"]},
        timeout=timeout, allow_redirects=False)
    if ajuste.status_code not in (200, 201):
        raise IntakeWordPressError(
            f"alt/credito nao gravados ({item['slot']}): HTTP {ajuste.status_code}")
    return {"media_id": media_id, "novo": True, "alt": alt,
            "credito": item["credito"]}


def _rascunho_confere(post, titulo: str, html: str, slug: str,
                      capa_id) -> bool:
    if not isinstance(post, dict) or post.get("status") != "draft" \
            or post.get("slug") != slug:
        return False
    conteudo = post.get("content") or {}
    cabeca = post.get("title") or {}
    if conteudo.get("raw") != html or cabeca.get("raw") != titulo.strip():
        return False
    if capa_id and post.get("featured_media") != capa_id:
        return False
    return True


def _criar_rascunho_pendente(http, base: str, auth: dict, *, titulo: str,
                             html: str, slug: str, capa_id, actor_id: int,
                             timeout: int) -> dict:
    """Rascunho privado (status draft) quando só há pendências humanas.

    Nunca publica/agenda: o Gate continua sendo o único caminho de publicação.
    """
    endpoint = base + "/wp-json/wp/v2/posts"
    consulta = http.get(endpoint, params={"slug": slug, "context": "edit",
                                         "status": ["draft", "pending"]},
                        headers=auth, timeout=timeout, allow_redirects=False)
    if consulta.status_code != 200:
        raise IntakeWordPressError("consulta do rascunho indisponivel")
    encontrados = consulta.json() or []
    if encontrados:
        if not isinstance(encontrados, list) or len(encontrados) != 1:
            raise IntakeWordPressError("slug com mais de um rascunho")
        post_id = encontrados[0].get("id")
        conferido = http.get(f"{endpoint}/{post_id}", params={"context": "edit"},
                             headers=auth, timeout=timeout, allow_redirects=False)
        atual = conferido.json() if conferido.status_code == 200 else {}
        if not _rascunho_confere(atual, titulo, html, slug, capa_id):
            raise IntakeWordPressError("versao do rascunho divergente")
        return {"acao": "rascunho_reutilizado", "post_id": post_id,
                "status": atual.get("status"), "wp_link": atual.get("link"),
                "reutilizado": True, "escreveu": False}
    corpo = {"title": titulo, "content": html, "status": "draft", "slug": slug,
             "featured_media": capa_id or 0, "author": actor_id,
             "categories": [10], "excerpt": ""}
    criado = http.post(endpoint, json=corpo,
                       headers={**auth, "Content-Type": "application/json"},
                       timeout=timeout, allow_redirects=False)
    if criado.status_code not in (200, 201):
        raise IntakeWordPressError(
            f"criacao do rascunho falhou: HTTP {criado.status_code}")
    dados = criado.json() or {}
    post_id = dados.get("id") if isinstance(dados, dict) else None
    if type(post_id) is not int or post_id <= 0:
        raise IntakeWordPressError("criacao sem post_id valido")
    conferido = http.get(f"{endpoint}/{post_id}", params={"context": "edit"},
                         headers=auth, timeout=timeout, allow_redirects=False)
    atual = conferido.json() if conferido.status_code == 200 else {}
    if not _rascunho_confere(atual, titulo, html, slug, capa_id):
        raise IntakeWordPressError("readback do rascunho divergente")
    return {"acao": "rascunho_pendente_criado", "post_id": post_id,
            "status": "draft", "wp_link": atual.get("link"),
            "reutilizado": False, "escreveu": True}


def _montar_recibo_assinado(recibo: dict, pkg: dict, review_report,
                            gate_key) -> dict:
    if not gate_key:
        raise ReceiptError("chave do Gate ausente no ambiente")
    auditoria = ""
    if isinstance(review_report, dict):
        auditoria = hashlib.sha256(json.dumps(
            review_report, sort_keys=True, ensure_ascii=False)
            .encode("utf-8")).hexdigest()
    pendencias = list(recibo.get("pendencias_humanas") or [])
    if not pendencias and isinstance(review_report, dict):
        pendencias = [str(f.get("rule_id")) for f in review_report.get("findings") or []
                      if isinstance(f, dict) and f.get("severity") == "BLOCKER"]
    midias = sorted({int(v["media_id"]) for v in recibo["midias"].values()
                     if isinstance(v, dict) and type(v.get("media_id")) is int})
    return assinar({
        "idempotency_key": recibo["idempotency_key"],
        "version_sha256": recibo["fingerprint"],
        "package_sha256": hashlib.sha256(json.dumps(
            pkg, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest(),
        "auditoria_sha256": auditoria,
        "media_ids": midias,
        "pendencias": pendencias,
    }, gate_key)


def _gravar_recibo_meta(http, base: str, auth: dict, post_id: int,
                        assinado: dict, timeout: int) -> str:
    resposta = http.post(
        f"{base}/wp-json/wp/v2/posts/{post_id}",
        headers={**auth, "Content-Type": "application/json"},
        json={"meta": {"_cxeg_signed_receipt": json.dumps(
            assinado, ensure_ascii=False)}},
        timeout=timeout, allow_redirects=False)
    if resposta.status_code != 200:
        raise IntakeWordPressError(
            f"meta do recibo nao gravada: HTTP {resposta.status_code}")
    return "gravado"


def criar_rascunho_intake(*, pkg: dict, markdown: str, media_dir=None,
                         wp_url: str = "", wp_user: str = "",
                         wp_password: str = "", core_root: str = "",
                         actor_id=None, execute: bool = False,
                         timeout: int = 15, http=requests,
                         pacote_canonico: bool = True,
                         review_report: dict | None = None,
                         permitir_pendente: bool = False,
                         gate_key: str | None = None) -> dict:
    """Dry-run por padrão; escreve só com execute=True. Fail-closed."""
    resumo = validate_intake(pkg)
    titulo = _titulo(markdown)
    base = (wp_url or "").rstrip("/")
    plano = plano_de_midia(pkg, media_dir)
    relatorio = lint_draft(markdown, pkg)
    recibo = {
        "schema": SCHEMA,
        "idempotency_key": resumo["idempotency_key"],
        "fingerprint": relatorio["fingerprint"],
        "draft_sha256": hashlib.sha256(markdown.encode("utf-8")).hexdigest(),
        "publication_authorized": False,
        "human_review_required": True,
        "post_id": None,
        "wp_link": None,
        "status": None,
        "reutilizado": False,
        "escreveu": False,
        "midias": {},
    }

    if not execute:
        recibo.update({
            "acao": "dry-run",
            "criaria": {
                "slug": _slug(titulo, resumo["idempotency_key"]),
                "titulo": titulo,
                "status": "draft",
                "midias": plano,
            },
        })
        return recibo

    if base not in ALLOWED_SITES or not wp_user or not wp_password:
        recibo.update({"acao": "bloqueado", "motivo": "credenciais_wp_ausentes"})
        return recibo
    if not core_root or type(actor_id) is not int or actor_id <= 0:
        recibo.update({"acao": "bloqueado", "motivo": "core_ou_actor_ausente"})
        return recibo
    if not titulo or len(markdown.strip()) < 150:
        recibo.update({"acao": "bloqueado", "motivo": "rascunho_invalido"})
        return recibo
    fonte = _fonte(pkg)
    if not fonte:
        recibo.update({"acao": "bloqueado", "motivo": "pacote_sem_fonte_https"})
        return recibo

    capa = next((i for i in plano if i["slot"] == "capa"), None)
    if capa is not None:
        if not capa["arquivo"]:
            recibo.update({"acao": "bloqueado", "motivo": "capa_ausente_no_media_dir"})
            return recibo
        if capa["direitos"] not in DIREITOS_ENVIAVEIS:
            recibo.update({"acao": "bloqueado", "motivo": "capa_sem_direitos"})
            return recibo

    auth = _auth_headers(wp_user, wp_password)
    try:
        for item in plano:
            if not item["arquivo"] or not item["enviavel"]:
                continue
            nome = _nome_arquivo(resumo["idempotency_key"], item["slot"],
                                 Path(item["arquivo"]).suffix)
            recibo["midias"][item["slot"]] = _subir_midia(
                http, base, auth, item, nome, timeout)
    except IntakeWordPressError as exc:
        recibo.update({"acao": "falha", "motivo": str(exc)})
        return recibo

    capa_id = (recibo["midias"].get("capa") or {}).get("media_id")
    html = markdown_para_html(markdown)
    pacote = None
    if pacote_canonico:
        try:
            pacote = pacote_canonico_intake(
                pkg=pkg, markdown=markdown, html=html, titulo=titulo,
                slug=_slug(titulo, resumo["idempotency_key"]),
                core_root=core_root, midias=recibo["midias"],
                review_report=review_report)
        except ValueError as exc:
            recibo.update({"acao": "bloqueado",
                           "motivo": f"pacote_canonico_invalido: {exc}"})
            return recibo
    if pacote is not None and permitir_pendente:
        diagnostico = diagnosticar_pacote(pacote, core_root)
        if diagnostico.get("errors"):
            recibo.update({
                "acao": "bloqueado",
                "motivo": "schema_invalido: "
                          + "; ".join(diagnostico["errors"])[:800]})
            return recibo
        try:
            pendente = _criar_rascunho_pendente(
                http, base, auth, titulo=titulo, html=html,
                slug=_slug(titulo, resumo["idempotency_key"]),
                capa_id=capa_id, actor_id=actor_id, timeout=timeout)
        except IntakeWordPressError as exc:
            recibo.update({"acao": "falha", "motivo": str(exc)})
            return recibo
        recibo.update(pendente)
        recibo["via"] = "wp_rest_pendente"
        recibo["pendencias_humanas"] = list(diagnostico.get("blockers") or [])
        recibo["canonico_bloqueado"] = True
        try:
            assinado = _montar_recibo_assinado(recibo, pkg, review_report,
                                               gate_key)
            recibo["recibo_meta"] = _gravar_recibo_meta(
                http, base, auth, recibo["post_id"], assinado, timeout)
        except (ReceiptError, IntakeWordPressError) as exc:
            recibo["recibo_meta"] = f"falhou: {exc}"
        return recibo
    estagiado = stage_rss_draft(
        title=titulo, content=html, source_url=fonte,
        wp_url=base, wp_user=wp_user, wp_password=wp_password,
        featured_media_id=capa_id,
        media_rights_confirmed=capa_id is not None,
        core_root=core_root, actor_id=actor_id, timeout=timeout,
        slug_key=resumo["idempotency_key"],
        request_client=http, pacote_editorial=pacote,
    )
    recibo["stage"] = estagiado
    recibo["post_id"] = estagiado.get("post_id")
    recibo["wp_link"] = estagiado.get("wp_link")
    recibo["status"] = estagiado.get("status")
    recibo["reutilizado"] = bool(estagiado.get("reutilizado"))
    if estagiado.get("acao") == "publicado_rascunho":
        recibo["acao"] = "rascunho_reutilizado" if recibo["reutilizado"] else "rascunho_criado"
        recibo["escreveu"] = bool(estagiado.get("escreveu"))
    else:
        recibo["acao"] = estagiado.get("acao", "falha")
        recibo["motivo"] = estagiado.get("motivo")
    if recibo.get("post_id"):
        try:
            assinado = _montar_recibo_assinado(recibo, pkg, review_report,
                                               gate_key)
            recibo["recibo_meta"] = _gravar_recibo_meta(
                http, base, auth, recibo["post_id"], assinado, timeout)
        except (ReceiptError, IntakeWordPressError) as exc:
            recibo["recibo_meta"] = f"falhou: {exc}"
    return recibo


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass
    parser = argparse.ArgumentParser(
        description="Cria rascunho privado no WordPress a partir do intake "
                    "(somente leitura por padrao).")
    parser.add_argument("--intake", required=True)
    parser.add_argument("--draft", required=True)
    parser.add_argument("--media-dir")
    parser.add_argument("--execute", action="store_true",
                        help="escreve de verdade; sem esta flag e dry-run")
    parser.add_argument("--out")
    parser.add_argument("--review-report",
                        help="JSON do auditor para entrar em reviews[]")
    parser.add_argument("--permitir-pendente", action="store_true",
                        help="cria rascunho privado mesmo com pendências humanas "
                             "(nunca publica)")
    parser.add_argument("--timeout", type=int, default=15)
    parser.add_argument("--core-root", default=os.getenv("CONEXO_CORE", ""))
    parser.add_argument("--actor-id", type=int,
                        default=int(os.getenv("CONEXO_ACTOR_ID", "") or 0))
    args = parser.parse_args(argv)
    try:
        pkg = load_package(args.intake)
        markdown = Path(args.draft).read_text(encoding="utf-8")
        review = (json.loads(Path(args.review_report).read_text(encoding="utf-8"))
                  if args.review_report else None)
        recibo = criar_rascunho_intake(
            pkg=pkg, markdown=markdown, media_dir=args.media_dir,
            wp_url=os.getenv("WP_URL", ""), wp_user=os.getenv("WP_USER", ""),
            wp_password=os.getenv("WP_APP_PASSWORD", ""),
            core_root=args.core_root, actor_id=args.actor_id,
            execute=args.execute, timeout=args.timeout,
            review_report=review, permitir_pendente=args.permitir_pendente,
            gate_key=os.getenv("CONEXO_EDITORIAL_GATE_KEY"))
    except (IntakeError, GenerationError, OSError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        return 1
    payload = json.dumps(recibo, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if recibo["acao"] in ("dry-run", "rascunho_criado",
                                   "rascunho_reutilizado",
                                   "rascunho_pendente_criado") else 1


if __name__ == "__main__":
    sys.exit(main())
