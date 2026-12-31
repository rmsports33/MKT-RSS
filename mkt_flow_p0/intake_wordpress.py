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

from mkt_flow_p0.conexo_receipt import ReceiptError, assinar, verificar
from mkt_flow_p0.format import markdown_para_html
from mkt_flow_p0.intake_contract import IntakeError, validate_intake
from mkt_flow_p0.intake_generation import GenerationError, load_package
from mkt_flow_p0.intake_linter import lint_draft
from mkt_flow_p0.pacote_canonico_rss import (
    converter_revisao_substantiva, diagnosticar_pacote, montar_pacote_canonico)
from mkt_flow_p0.wp_draft_staging import ALLOWED_SITES, _slug, stage_rss_draft

SCHEMA = "conexo-intake-wordpress/1"
AUDIT_SCHEMA = "conexo-draft-review/1"
MEDIA_MIMES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg",
               ".png": "image/png", ".webp": "image/webp"}
DIREITOS_ENVIAVEIS = frozenset({"own_work", "verified"})


class IntakeWordPressError(RuntimeError):
    """Falha controlada da ligacao intake -> WordPress.

    post_id e preenchido quando a falha acontece DEPOIS de um post ja ter
    sido criado no WordPress (ex.: readback divergente), para que o ledger
    registre o orfao em vez de perder o rastro.
    """
    def __init__(self, message: str, *, post_id=None, escreveu=None):
        super().__init__(message)
        self.post_id = post_id
        self.escreveu = escreveu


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
                           keyword_research: dict | None = None,
                           correcoes: dict | None = None,
                           maintenance: dict | None = None,
                           claims_conferidas: bool = False,
                           visual_checks: dict | None = None,
                           substantive_review_raw: dict | None = None,
                           related_articles: list | None = None) -> dict:
    """Pacote editorial-workflow/2 a partir da pauta intake (nada inventado).

    O relatorio de auditoria pre-Gate NAO entra em reviews[]: ele nao e a
    revisao separada de 10 criterios que o nucleo exige, e anexa-lo ali
    virava um PASS generico disfarçado. A auditoria vive no recibo assinado
    (auditoria_sha256 + audit_status) e no ledger do fluxo.
    """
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
            **({"visual_check": visual_checks[slot]}
               if visual_checks and slot in visual_checks else {}),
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
        review_separada=None,
        keyword_research=keyword_research,
        correcoes=correcoes,
        maintenance=maintenance,
        substantive_review_ready=(
            converter_revisao_substantiva(substantive_review_raw, html, "guia",
                                          related=related_articles)
            if substantive_review_raw else None),
        corpo_publicavel=html,
        claims_conferidas=claims_conferidas,
        related_articles=related_articles,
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


def _achar_midias(http, base: str, auth: dict, nome: str, timeout: int) -> list:
    """Todos os ids com o slug esperado (uploads repetidos criam copias
    -1, -2...; o reuso certo e o de bytes iguais, nao o primeiro da lista)."""
    resposta = http.get(base + "/wp-json/wp/v2/media",
                        params={"search": Path(nome).stem, "per_page": 100},
                        headers=auth, timeout=timeout, allow_redirects=False)
    if resposta.status_code != 200:
        raise IntakeWordPressError("consulta de midia indisponivel no WordPress")
    stem = Path(nome).stem
    return [item.get("id") for item in resposta.json() or []
            if isinstance(item, dict)
            and isinstance(item.get("slug"), str)
            and (item["slug"] == stem or item["slug"].startswith(stem + "-"))
            and type(item.get("id")) is int]


def _midia_existente_confere(http, base: str, auth: dict, media_id,
                             dados: bytes, timeout: int) -> bool:
    """Reuso por slug so vale com bytes iguais: slug igual com arquivo
    corrigido (ex.: diagrama refeito) nao pode reaproveitar a copia antiga.
    Sem source_url acessivel, mantem o comportamento anterior (reuso)."""
    try:
        resp = http.get(f"{base}/wp-json/wp/v2/media/{media_id}",
                        headers=auth, timeout=timeout, allow_redirects=False)
        if resp.status_code != 200:
            return False
        fonte = (resp.json() or {}).get("source_url")
        if not fonte:
            return True
        baixou = http.get(fonte, timeout=timeout, allow_redirects=False)
        if baixou.status_code != 200:
            return False
        conteudo = getattr(baixou, "content", None)
        if conteudo is None:
            return True
        return hashlib.sha256(conteudo).hexdigest() == \
            hashlib.sha256(dados).hexdigest()
    except Exception:
        return False


def _subir_midia(http, base: str, auth: dict, item: dict, nome: str,
                 timeout: int) -> dict:
    dados = Path(item["arquivo"]).read_bytes()
    for existente in _achar_midias(http, base, auth, nome, timeout):
        if _midia_existente_confere(http, base, auth, existente,
                                    dados, timeout):
            return {"media_id": existente, "novo": False}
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


def _recibo_do_post(post, gate_key, idempotency_key) -> bool:
    """Confere se o rascunho existente foi criado por este fluxo/versao.

    Um rascunho divergente so pode ser atualizado quando o post tem recibo
    assinado valido com a MESMA idempotency_key -- prova de posse do mesmo
    artigo/versao. Sem isso, nunca sobrescrever.
    """
    meta = post.get("meta") if isinstance(post, dict) else None
    bruto = meta.get("_cxeg_signed_receipt") if isinstance(meta, dict) else None
    if isinstance(bruto, str):
        try:
            recibo = json.loads(bruto)
        except (TypeError, ValueError):
            return False
    elif isinstance(bruto, dict):
        recibo = bruto
    else:
        return False
    if not isinstance(recibo, dict):
        return False
    if recibo.get("idempotency_key") != idempotency_key:
        return False
    return verificar(recibo, gate_key)


def _criar_rascunho_pendente(http, base: str, auth: dict, *, titulo: str,
                             html: str, slug: str, capa_id, actor_id: int,
                             timeout: int, gate_key=None,
                             idempotency_key=None) -> dict:
    """Rascunho privado (status draft) quando só há pendências humanas.

    Nunca publica/agenda: o Gate continua sendo o único caminho de publicação.
    Reutiliza o rascunho identico; se o conteudo mudou (reprocessamento da
    mesma idempotency_key) atualiza o MESMO post somente quando o rascunho
    atual e draft e tem recibo assinado valido da mesma chave. Caso contrario
    falha fechado com o post_id para rastreio.
    """
    endpoint = base + "/wp-json/wp/v2/posts"
    consulta = http.get(endpoint, params={"slug": slug, "context": "edit",
                                         "status": "draft,pending"},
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
        if _rascunho_confere(atual, titulo, html, slug, capa_id):
            return {"acao": "rascunho_reutilizado", "post_id": post_id,
                    "status": atual.get("status"), "wp_link": atual.get("link"),
                    "reutilizado": True, "escreveu": False}
        if (atual.get("status") != "draft" or not gate_key
                or not idempotency_key
                or not _recibo_do_post(atual, gate_key, idempotency_key)):
            raise IntakeWordPressError(
                "versao do rascunho divergente", post_id=post_id,
                escreveu=False)
        resposta = http.post(
            f"{endpoint}/{post_id}",
            json={"title": titulo, "content": html, "status": "draft",
                  "featured_media": capa_id or 0},
            headers={**auth, "Content-Type": "application/json"},
            timeout=timeout, allow_redirects=False)
        if resposta.status_code not in (200, 201):
            raise IntakeWordPressError(
                f"atualizacao do rascunho falhou: HTTP {resposta.status_code}",
                post_id=post_id)
        conferido = http.get(f"{endpoint}/{post_id}", params={"context": "edit"},
                             headers=auth, timeout=timeout, allow_redirects=False)
        depois = conferido.json() if conferido.status_code == 200 else {}
        if not _rascunho_confere(depois, titulo, html, slug, capa_id):
            raise IntakeWordPressError(
                "readback do rascunho atualizado divergente", post_id=post_id)
        return {"acao": "rascunho_pendente_atualizado", "post_id": post_id,
                "status": "draft", "wp_link": depois.get("link"),
                "atualizado": True, "reutilizado": False, "escreveu": True}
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
    try:
        conferido = http.get(f"{endpoint}/{post_id}", params={"context": "edit"},
                             headers=auth, timeout=timeout,
                             allow_redirects=False)
        atual = conferido.json() if conferido.status_code == 200 else {}
    except Exception as exc:
        raise IntakeWordPressError(
            f"readback do rascunho indisponivel: {exc}", post_id=post_id) from exc
    if not _rascunho_confere(atual, titulo, html, slug, capa_id):
        raise IntakeWordPressError("readback do rascunho divergente",
                                   post_id=post_id)
    return {"acao": "rascunho_pendente_criado", "post_id": post_id,
            "status": "draft", "wp_link": atual.get("link"),
            "reutilizado": False, "escreveu": True}


_HUMAN_PENDING = "aceite humano da versão pendente"


def auditoria_sha256(review_report: dict) -> str:
    """Hash canonico do relatorio de auditoria.

    Mesmo valor no recibo assinado e no ledger, para ligar os dois rastreios
    a mesma auditoria (política de fluxo unico, auditoria 24/12/2026).
    """
    return hashlib.sha256(json.dumps(
        review_report, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()


def _gate_key_valida(gate_key) -> bool:
    """Mesmo criterio de conexo_receipt._chave: >= 32 bytes em UTF-8."""
    return isinstance(gate_key, str) and len(gate_key.encode("utf-8")) >= 32


def _validar_review_report(review_report,
                           expected_fingerprint=None) -> tuple[bool, str]:
    """Auditoria pre-Gate valida, real e ligada a versao exata do rascunho.

    Nao julga o RESULTADO: relatorio reprovado tambem e aceito -- o artigo
    vira candidato auditado com audit_status=failed e segue para o Gate
    humano, como manda a politica de desburocratizacao de 22/12/2026
    ("no maximo duas rodadas de correcao; depois disso vai ao Gate como
    esta"). O que bloqueia a escrita e a AUSENCIA ou a INVALIDADE do
    relatorio (schema, provedor, contagens/findings coerentes, fingerprint
    da versao atual e provedor diferente do redator): o incidente de
    22-23/12/2026 gravou rascunhos sem auditoria anexada e um dict trivial
    nao pode servir de passe.
    """
    if not isinstance(review_report, dict):
        return False, "auditoria_ausente"
    if review_report.get("schema") != AUDIT_SCHEMA:
        return False, "auditoria_schema_invalido"
    provedor = review_report.get("auditor_provider")
    if not isinstance(provedor, str) or not provedor.strip():
        return False, "auditoria_invalida_sem_provedor"
    if review_report.get("auditor_equals_writer") is True:
        return False, "auditoria_mesmo_provedor"
    writer = review_report.get("writer_provider")
    if (isinstance(writer, str) and writer.strip()
            and writer.strip() == provedor.strip()):
        return False, "auditoria_mesmo_provedor"
    counts = review_report.get("counts")
    if not isinstance(counts, dict):
        return False, "auditoria_counts_invalido"
    for severidade in ("BLOCKER", "WARN", "INFO"):
        if severidade in counts:
            valor = counts[severidade]
            if type(valor) is not int or valor < 0:
                return False, "auditoria_counts_invalido"
    if type(counts.get("BLOCKER")) is not int \
            or type(counts.get("WARN")) is not int:
        return False, "auditoria_counts_invalido"
    findings = review_report.get("findings")
    if not isinstance(findings, list):
        return False, "auditoria_findings_invalido"
    por_severidade = {"BLOCKER": 0, "WARN": 0, "INFO": 0}
    for achado in findings:
        if (not isinstance(achado, dict)
                or achado.get("severity") not in por_severidade):
            return False, "auditoria_findings_invalido"
        por_severidade[achado["severity"]] += 1
    for severidade in ("BLOCKER", "WARN"):
        if counts.get(severidade) != por_severidade[severidade]:
            return False, "auditoria_counts_divergentes"
    if "INFO" in counts and counts["INFO"] != por_severidade["INFO"]:
        return False, "auditoria_counts_divergentes"
    if type(review_report.get("gate_eligible")) is not bool:
        return False, "auditoria_gate_eligible_invalido"
    fingerprint = review_report.get("fingerprint")
    if not isinstance(fingerprint, str) \
            or not re.fullmatch(r"[0-9a-f]{64}", fingerprint):
        return False, "auditoria_fingerprint_invalido"
    if expected_fingerprint is not None \
            and fingerprint != expected_fingerprint:
        return False, "auditoria_fingerprint_divergente"
    return True, "ok"


def _audit_aprovada(review_report: dict) -> bool:
    counts = (review_report.get("counts")
              if isinstance(review_report.get("counts"), dict) else {})
    try:
        blockers = int(counts.get("BLOCKER") or 0)
    except (TypeError, ValueError):
        blockers = 1
    return review_report.get("gate_eligible") is True and blockers == 0


def _audit_status(review_report: dict) -> str:
    return "passed" if _audit_aprovada(review_report) else "failed"


def _registrar_evento(ledger_path, record: dict):
    """Rastreio append-only no ledger; nunca derruba uma escrita ja concluida."""
    if not ledger_path:
        return None
    try:
        from .intake_generation import registrar_evento
        registrar_evento(ledger_path, record)
        return None
    except OSError as exc:
        return str(exc)


def _package_sha256(pkg: dict) -> str:
    return hashlib.sha256(json.dumps(
        pkg, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _montar_recibo_assinado(recibo: dict, pkg: dict, review_report,
                            gate_key) -> dict:
    if not _gate_key_valida(gate_key):
        raise ReceiptError("chave do Gate ausente ou curta")
    ok, motivo = _validar_review_report(
        review_report, expected_fingerprint=recibo.get("fingerprint"))
    if not ok:
        raise ReceiptError(motivo)
    pendencias = list(recibo.get("pendencias_humanas") or [])
    if not _audit_aprovada(review_report):
        # O contrato conexo-receipt/1 e fixo (o plugin do Gate o verifica):
        # audit_status nao entra no corpo assinado. Auditoria reprovada vira
        # pendencia DECLARADA no recibo, no INICIO da lista para nao sumir
        # no truncamento do painel; o Gate humano ve o reprovado sem quebrar
        # a verificacao.
        pendencias.insert(
            0,
            "auditoria pre-Gate reprovada (audit_status=failed); conferir o "
            "relatorio completo (auditor.json/ledger) antes do Gate humano")
    midias = sorted({int(v["media_id"]) for v in recibo["midias"].values()
                     if isinstance(v, dict) and type(v.get("media_id")) is int})
    return assinar({
        "idempotency_key": recibo["idempotency_key"],
        "version_sha256": recibo["fingerprint"],
        "package_sha256": hashlib.sha256(json.dumps(
            pkg, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest(),
        "auditoria_sha256": auditoria_sha256(review_report),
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
                         gate_key: str | None = None,
                         ledger_path=None,
                         evidence: dict | None = None) -> dict:
    """Dry-run por padrão; escreve só com execute=True. Fail-closed.

    Fluxo unico com auditoria obrigatoria (incidente 22-23/12/2026):
    - sem relatorio de auditoria anexado, nada e escrito;
    - pacote estruturalmente invalido (errors do nucleo) nunca e escrito;
    - pacote honesto com pendencias de processo/conteudo so vira rascunho
      privado CANDIDATO auditado (via wp_rest_pendente, recibo assinado com
      auditoria_sha256 + audit_status, evento no ledger) quando
      permitir_pendente=True; sem a flag, o bloqueio e reportado com a
      lista de pendencias;
    - pacote limpo exceto pelo aceite humano (pendente por desenho no
      stage) segue pelo transporte canonico assinado.
    Nenhuma rota publica, agenda ou aprova Gate.
    """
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

    ok_auditoria, motivo_auditoria = _validar_review_report(
        review_report, expected_fingerprint=recibo["fingerprint"])
    if not ok_auditoria:
        recibo.update({"acao": "bloqueado", "motivo": motivo_auditoria,
                       "publication_authorized": False})
        return recibo
    if not gate_key:
        # O recibo assinado e parte do fluxo: sem chave do Gate, checar antes
        # de qualquer side effect (o incidente #10034 gravou rascunho no WP e
        # so depois falhou a assinatura, deixando post sem recibo).
        recibo.update({"acao": "bloqueado", "motivo": "gate_key_ausente",
                       "publication_authorized": False})
        return recibo
    if not _gate_key_valida(gate_key):
        # Chave curta passava daqui e so falhava em conexo_receipt._chave
        # (>=32 bytes) depois de o post ja existir no WordPress -- mesmo
        # padrao do #10034. Bloquear antes de qualquer HTTP.
        recibo.update({"acao": "bloqueado", "motivo": "gate_key_curta",
                       "publication_authorized": False})
        return recibo
    recibo["audit_status"] = _audit_status(review_report)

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
    # Marcadores [cN]/[sN] sao rastreabilidade interna do pacote (exigidos
    # pelo linter/auditoria no Markdown); no corpo publicado viram ruido.
    # A limpeza acontece so na conversao para HTML: o Markdown auditado
    # preserva os marcadores, o WordPress recebe texto limpo.
    html = re.sub(r"\s*\[(?:c|s)\d+\]", "", markdown_para_html(markdown))
    if re.search(r"\[(?:c|s)\d+\]", html):
        recibo.update({"acao": "bloqueado",
                       "motivo": "marcador_interno_no_html",
                       "escreveu": False})
        return recibo
    pacote = None
    if pacote_canonico:
        try:
            _ev = evidence if isinstance(evidence, dict) else {}
            pacote = pacote_canonico_intake(
                pkg=pkg, markdown=markdown, html=html, titulo=titulo,
                slug=_slug(titulo, resumo["idempotency_key"]),
                core_root=core_root, midias=recibo["midias"],
                keyword_research=_ev.get("keyword_research"),
                correcoes=_ev.get("correcoes"),
                maintenance=_ev.get("maintenance"),
                claims_conferidas=bool(_ev.get("claims_conferidas")),
                visual_checks=_ev.get("visual_checks"),
                substantive_review_raw=_ev.get("substantive_review_raw"),
                related_articles=_ev.get("related_articles"))
        except ValueError as exc:
            recibo.update({"acao": "bloqueado",
                           "motivo": f"pacote_canonico_invalido: {exc}"})
            return recibo
    if pacote is not None:
        diagnostico = diagnosticar_pacote(pacote, core_root)
        erros = list(diagnostico.get("errors") or [])
        bloqueios_canonicos = list(
            diagnostico["stage_blockers"] if "stage_blockers" in diagnostico
            else [b for b in (diagnostico.get("blockers") or [])
                  if b != _HUMAN_PENDING])
        pendencias = list(diagnostico.get("blockers") or [])
        if erros:
            recibo.update({
                "acao": "bloqueado",
                "motivo": "schema_invalido: " + "; ".join(erros)[:800],
                "erros_canonicos": erros,
                "pendencias_humanas": pendencias,
                "escreveu": False,
            })
            return recibo
        if bloqueios_canonicos:
            # Pacote honesto com pendencias de processo/conteudo: o nucleo
            # bloqueia o staging ate o processo humano completar (por
            # desenho -- nunca fabricar registro). A rota de candidato e o
            # caminho previsto para isso: rascunho privado, recibo assinado
            # com auditoria anexada, evento no ledger. Nunca publica.
            if not permitir_pendente:
                recibo.update({
                    "acao": "bloqueado",
                    "motivo": "gate_editorial_bloqueou",
                    "pendencias_humanas": pendencias,
                    "dica": ("rascunho candidato auditado exige "
                             "--permitir-pendente (nunca publica)"),
                    "escreveu": False,
                })
                return recibo
            recibo["via"] = "wp_rest_pendente"
            recibo["candidato"] = True
            recibo["pendencias_humanas"] = pendencias
            recibo["canonico_bloqueado"] = True
            # Recibo assinado ANTES de criar o post: os campos assinados nao
            # dependem de post_id. Assim qualquer erro de assinatura/contrato
            # bloqueia sem deixar rascunho orfao no WordPress.
            try:
                assinado = _montar_recibo_assinado(recibo, pkg, review_report,
                                                   gate_key)
            except ReceiptError as exc:
                recibo.update({"acao": "bloqueado",
                               "motivo": f"recibo_invalido: {exc}",
                               "escreveu": False})
                return recibo
            try:
                pendente = _criar_rascunho_pendente(
                    http, base, auth, titulo=titulo, html=html,
                    slug=_slug(titulo, resumo["idempotency_key"]),
                    capa_id=capa_id, actor_id=actor_id, timeout=timeout,
                    gate_key=gate_key,
                    idempotency_key=resumo["idempotency_key"])
            except IntakeWordPressError as exc:
                recibo.update({"acao": "falha", "motivo": str(exc)})
                post_falha = getattr(exc, "post_id", None)
                if post_falha:
                    escreveu = getattr(exc, "escreveu", None)
                    recibo.update({
                        "post_id": post_falha,
                        "escreveu": True if escreveu is None else bool(escreveu),
                    })
                erro_ledger = _registrar_evento(ledger_path, {
                    "idempotency_key": recibo["idempotency_key"],
                    "package_sha256": _package_sha256(pkg),
                    "status": "CANDIDATO_FALHA",
                    "post_id": recibo.get("post_id"),
                    "via": "wp_rest_pendente",
                    "motivo": str(exc),
                    "auditoria_sha256": auditoria_sha256(review_report),
                    "audit_status": recibo.get("audit_status"),
                })
                if erro_ledger:
                    recibo["ledger_event"] = f"falhou: {erro_ledger}"
                return recibo
            recibo.update(pendente)
            recibo["via"] = "wp_rest_pendente"
            recibo["candidato"] = True
            recibo["pendencias_humanas"] = pendencias
            recibo["canonico_bloqueado"] = True
            try:
                recibo["recibo_meta"] = _gravar_recibo_meta(
                    http, base, auth, recibo["post_id"], assinado, timeout)
            except IntakeWordPressError as exc:
                recibo["recibo_meta"] = f"falhou: {exc}"
                recibo["acao_rascunho"] = pendente["acao"]
                recibo["acao"] = "falha_recibo"
            if recibo.get("atualizado"):
                status = "CANDIDATO_ATUALIZADO"
            elif recibo.get("reutilizado"):
                status = "CANDIDATO_REUTILIZADO"
            else:
                status = "CANDIDATO_PENDENTE"
            if recibo.get("recibo_meta") != "gravado":
                status = "CANDIDATO_RECIBO_FALHOU"
            erro_ledger = _registrar_evento(ledger_path, {
                "idempotency_key": recibo["idempotency_key"],
                "package_sha256": _package_sha256(pkg),
                "status": status,
                "post_id": recibo["post_id"],
                "via": "wp_rest_pendente",
                "auditoria_sha256": auditoria_sha256(review_report),
                "audit_status": recibo.get("audit_status"),
                "recibo_meta": recibo.get("recibo_meta"),
            })
            if erro_ledger:
                recibo["ledger_event"] = f"falhou: {erro_ledger}"
            return recibo
        # Sem bloqueios de stage: apenas o aceite humano, pendente por
        # desenho no stage -- caminho canonico assinado la abaixo.

    # Assinar ANTES do stage: o recibo nao depende de post_id e uma falha de
    # contrato/chave nunca pode ocorrer com o post ja criado no WordPress.
    try:
        assinado = _montar_recibo_assinado(recibo, pkg, review_report,
                                           gate_key)
    except ReceiptError as exc:
        recibo.update({"acao": "bloqueado",
                       "motivo": f"recibo_invalido: {exc}",
                       "escreveu": False})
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
    recibo["escreveu"] = bool(estagiado.get("escreveu"))
    if estagiado.get("acao") == "publicado_rascunho":
        recibo["acao"] = "rascunho_reutilizado" if recibo["reutilizado"] else "rascunho_criado"
    else:
        recibo["acao"] = estagiado.get("acao", "falha")
        recibo["motivo"] = estagiado.get("motivo")
    if recibo.get("post_id") and recibo.get("acao") in (
            "rascunho_criado", "rascunho_reutilizado", "publicado_rascunho"):
        try:
            recibo["recibo_meta"] = _gravar_recibo_meta(
                http, base, auth, recibo["post_id"], assinado, timeout)
        except IntakeWordPressError as exc:
            recibo["recibo_meta"] = f"falhou: {exc}"
            recibo["acao_rascunho"] = recibo["acao"]
            recibo["acao"] = "falha_recibo"
        status = "CANONICO_RASCUNHO"
        if recibo.get("recibo_meta") != "gravado":
            status = "CANONICO_RECIBO_FALHOU"
        erro_ledger = _registrar_evento(ledger_path, {
            "idempotency_key": recibo["idempotency_key"],
            "package_sha256": _package_sha256(pkg),
            "status": status,
            "post_id": recibo["post_id"],
            "reutilizado": bool(recibo.get("reutilizado")),
            "auditoria_sha256": auditoria_sha256(review_report),
            "audit_status": recibo.get("audit_status"),
            "recibo_meta": recibo.get("recibo_meta"),
        })
        if erro_ledger:
            recibo["ledger_event"] = f"falhou: {erro_ledger}"
    elif recibo.get("post_id"):
        erro_ledger = _registrar_evento(ledger_path, {
            "idempotency_key": recibo["idempotency_key"],
            "package_sha256": _package_sha256(pkg),
            "status": "CANONICO_FALHA",
            "post_id": recibo["post_id"],
            "motivo": recibo.get("motivo"),
            "auditoria_sha256": auditoria_sha256(review_report),
            "audit_status": recibo.get("audit_status"),
        })
        if erro_ledger:
            recibo["ledger_event"] = f"falhou: {erro_ledger}"
    return recibo


def _carregar_ambiente_local() -> None:
    """Carrega .env (cofre central + raiz do repo) sem sobrescrever o ambiente.

    A CLI lia so os.getenv; com credenciais apenas no .env o preflight/execucao
    falhava mesmo com o arquivo presente. override=False preserva o ambiente
    exportado por quem executa.
    """
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    try:
        central = Path.home() / ".conexotech.env"
        if central.is_file():
            load_dotenv(central, override=False)
        raiz = Path(__file__).resolve().parents[1]
        for candidato in (raiz / ".env", raiz / "MKTFLOW" / ".env"):
            if candidato.is_file():
                load_dotenv(candidato, override=False)
    except Exception:
        pass


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass
    _carregar_ambiente_local()
    parser = argparse.ArgumentParser(
        description="Cria rascunho privado no WordPress a partir do intake "
                    "(somente leitura por padrao).")
    parser.add_argument("--intake", required=True)
    parser.add_argument("--draft", required=True)
    parser.add_argument("--media-dir")
    parser.add_argument("--execute", action="store_true",
                        help="escreve de verdade; sem esta flag e dry-run")
    parser.add_argument("--out")
    parser.add_argument("--review-report", required=False,
                        help="JSON do auditor pre-Gate; OBRIGATORIO com "
                             "--execute (sem auditoria anexada nada escreve)")
    parser.add_argument("--ledger",
                        help="ledger.jsonl do fluxo para rastreio append-only "
                             "(eventos CANDIDATO_*/CANONICO_RASCUNHO)")
    parser.add_argument("--evidence",
                        help="JSON de evidencias do pipeline (keyword_research, "
                             "correcoes, maintenance, claims_conferidas, "
                             "visual_checks); ausente = defaults PENDING honestos")
    parser.add_argument("--permitir-pendente", action="store_true",
                        help="habilita a rota de rascunho CANDIDATO auditado "
                             "quando o gate canonico bloquear por pendencias "
                             "humanas de processo (nunca publica)")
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
        evidence = (json.loads(Path(args.evidence).read_text(encoding="utf-8"))
                    if args.evidence else None)
        recibo = criar_rascunho_intake(
            pkg=pkg, markdown=markdown, media_dir=args.media_dir,
            wp_url=os.getenv("WP_URL", ""), wp_user=os.getenv("WP_USER", ""),
            wp_password=os.getenv("WP_APP_PASSWORD", ""),
            core_root=args.core_root, actor_id=args.actor_id,
            execute=args.execute, timeout=args.timeout,
            review_report=review, permitir_pendente=args.permitir_pendente,
            gate_key=os.getenv("CONEXO_EDITORIAL_GATE_KEY"),
            ledger_path=args.ledger, evidence=evidence)
    except (IntakeError, GenerationError, OSError,
            json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        return 1
    payload = json.dumps(recibo, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if recibo["acao"] in ("dry-run", "rascunho_criado",
                                   "rascunho_reutilizado",
                                   "rascunho_pendente_criado",
                                   "rascunho_pendente_atualizado") else 1


if __name__ == "__main__":
    sys.exit(main())
